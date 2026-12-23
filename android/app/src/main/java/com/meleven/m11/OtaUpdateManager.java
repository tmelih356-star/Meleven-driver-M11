package com.meleven.m11;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.AssetManager;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.provider.Settings;
import android.widget.Toast;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Zero-Install Automatic Over-The-Air (OTA) UI Updater + 1-Click In-App APK Installer for Meleven driver (M11).
 * - Keeps a local writable copy of mobile.html & static assets in filesDir/ota/ so the app starts
 *   instantly offline with zero network delay and preserves all localStorage data seamlessly.
 * - Silently checks GitHub ota.json in the background on launch & resume. Whenever a newer mobile UI
 *   version is published, downloads mobile.html safely, validates it, atomically swaps it, and
 *   reloads WebView — ZERO APK download or reinstall required!
 * - When a newer native APK is required (minApkCode > currentApkCode), surfaces a 1-click corner
 *   "Yeni Sürümü Yükle" pill that downloads the APK inside the app with live % progress and launches
 *   Android's native PackageInstaller directly.
 */
public class OtaUpdateManager {

    public interface Callback {
        void onOtaApplied(String newVersion, String notes);
        void onOtaStatus(String state, String msg, String currentVersion);
        void onUpdateAvailable(String kind, String remoteVersion, String apkUrl, String notes);
        void onApkDownloadProgress(int percent, String msg);
    }

    private static final String PREFS = "meleven_ota_prefs";
    private static final String KEY_SEEDED_APK = "seeded_apk_code";
    private static final String KEY_UI_VER = "ota_ui_version";
    private static final String KEY_LAST_CHECK = "ota_last_check_ms";

    private static final String OTA_MANIFEST_URL =
            "https://raw.githubusercontent.com/tmelih356-star/Meleven-driver-M11/main/desktop/web/ota.json";
    private static final String FALLBACK_MOBILE_URL =
            "https://raw.githubusercontent.com/tmelih356-star/Meleven-driver-M11/main/desktop/web/mobile.html";
    public static final String DEFAULT_APK_URL =
            "https://github.com/tmelih356-star/Meleven-driver-M11/releases/latest/download/Meleven-M11.apk";

    private static final String[] STATIC_ASSETS = new String[]{
            "icon-192.png", "icon-512.png", "monster-logo.svg", "manifest.json"
    };

    private static volatile boolean checking = false;
    private static volatile boolean downloadingApk = false;

    public static File getOtaDir(Context ctx) {
        File dir = new File(ctx.getFilesDir(), "ota");
        if (!dir.exists()) dir.mkdirs();
        return dir;
    }

    public static String getCurrentUiVersion(Context ctx, String fallbackVer) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String v = sp.getString(KEY_UI_VER, "");
        return (v != null && !v.isEmpty()) ? v : (fallbackVer != null ? fallbackVer : "10.0.0");
    }

    /**
     * Ensures filesDir/ota/mobile.html & icons exist and are synced when a newer APK is installed.
     * Returns the file:// URL ready for WebView.loadUrl().
     */
    public static String ensureSeeded(Context ctx, int apkVersionCode, String apkVersionName) {
        try {
            File dir = getOtaDir(ctx);
            File htmlFile = new File(dir, "mobile.html");
            SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
            int seededApk = sp.getInt(KEY_SEEDED_APK, 0);
            boolean needSeed = !htmlFile.exists() || htmlFile.length() < 20000 || apkVersionCode > seededApk;

            AssetManager am = ctx.getAssets();
            for (String asset : STATIC_ASSETS) {
                File dst = new File(dir, asset);
                if (needSeed || !dst.exists()) {
                    copyAssetQuietly(am, asset, dst);
                }
            }
            if (needSeed) {
                copyAssetQuietly(am, "mobile.html", htmlFile);
                sp.edit()
                        .putInt(KEY_SEEDED_APK, apkVersionCode)
                        .putString(KEY_UI_VER, (apkVersionName != null ? apkVersionName : "10.0") + ".0")
                        .apply();
            }
            if (htmlFile.exists() && htmlFile.length() > 20000) {
                return Uri.fromFile(htmlFile).toString();
            }
        } catch (Exception ignored) {
        }
        return "file:///android_asset/mobile.html";
    }

    public static boolean shouldAutoCheck(Context ctx) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        long last = sp.getLong(KEY_LAST_CHECK, 0L);
        return (System.currentTimeMillis() - last) > 600_000L; // 10 min throttle on resume
    }

    public static void checkAndApplyAsync(
            Context ctx,
            Handler mainHandler,
            int currentApkCode,
            String currentApkName,
            boolean manual,
            Callback cb
    ) {
        if (checking) return;
        checking = true;
        final String curVer = getCurrentUiVersion(ctx, currentApkName + ".0");
        if (manual && cb != null) {
            mainHandler.post(() -> cb.onOtaStatus("checking", "🔄 Yeni özellikler kontrol ediliyor...", curVer));
        }

        new Thread(() -> {
            try {
                SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
                sp.edit().putLong(KEY_LAST_CHECK, System.currentTimeMillis()).apply();

                String manifestStr = httpGetString(OTA_MANIFEST_URL + "?t=" + System.currentTimeMillis(), 8000);
                JSONObject manifest = new JSONObject(manifestStr);
                String remoteVer = manifest.optString("uiVersion", "").trim();
                int minApk = manifest.optInt("minApkCode", 0);
                String mobileUrl = manifest.optString("mobileUrl", FALLBACK_MOBILE_URL).trim();
                if (mobileUrl.isEmpty()) mobileUrl = FALLBACK_MOBILE_URL;
                String apkUrl = manifest.optString("apkUrl", DEFAULT_APK_URL).trim();
                if (apkUrl.isEmpty()) apkUrl = DEFAULT_APK_URL;
                String notes = manifest.optString("notes", "").trim();

                if (remoteVer.isEmpty()) {
                    if (manual && cb != null) {
                        mainHandler.post(() -> cb.onOtaStatus("uptodate", "✅ Uygulaman güncel (v" + curVer + ")", curVer));
                    }
                    return;
                }

                // If a native Java/Android system update requires a newer APK, show the 1-click corner pill!
                if (minApk > currentApkCode) {
                    if (cb != null) {
                        String finalApkUrl = apkUrl;
                        String msg = "⬆ Yeni sürüm hazır (v" + remoteVer + ") — köşedeki butona dokunup tek tıkla yükle!";
                        mainHandler.post(() -> {
                            cb.onUpdateAvailable("apk", remoteVer, finalApkUrl, notes);
                            cb.onOtaStatus("apk_needed", msg, curVer);
                        });
                    }
                    return;
                }

                if (remoteVer.equals(curVer)) {
                    if (manual && cb != null) {
                        mainHandler.post(() -> cb.onOtaStatus("uptodate", "✅ Uygulaman en güncel sürümde (v" + curVer + ") — kurulum gerekmez!", curVer));
                    }
                    return;
                }

                // Newer UI version available! Download silently & validate before swapping
                if (manual && cb != null) {
                    mainHandler.post(() -> cb.onOtaStatus("downloading", "⚡ v" + remoteVer + " arka planda indiriliyor...", curVer));
                }
                String html = httpGetString(mobileUrl + "?t=" + System.currentTimeMillis(), 15000);
                if (!isValidMobileHtml(html)) {
                    if (manual && cb != null) {
                        mainHandler.post(() -> cb.onOtaStatus("error", "Güncelleme doğrulaması geçemedi, mevcut sürüm korundu.", curVer));
                    }
                    return;
                }

                File dir = getOtaDir(ctx);
                File tmp = new File(dir, "mobile.html.tmp");
                File target = new File(dir, "mobile.html");
                try (FileOutputStream fos = new FileOutputStream(tmp)) {
                    fos.write(html.getBytes(StandardCharsets.UTF_8));
                    fos.flush();
                }
                if (target.exists()) target.delete();
                if (!tmp.renameTo(target)) {
                    try (FileOutputStream fos = new FileOutputStream(target)) {
                        fos.write(html.getBytes(StandardCharsets.UTF_8));
                        fos.flush();
                    }
                    tmp.delete();
                }

                sp.edit().putString(KEY_UI_VER, remoteVer).apply();
                if (cb != null) {
                    mainHandler.post(() -> cb.onOtaApplied(remoteVer, notes));
                }
            } catch (Exception e) {
                if (manual && cb != null) {
                    mainHandler.post(() -> cb.onOtaStatus("error", "İnternet bağlantısı yok — çevrimdışı sürüm (v" + curVer + ") aktif.", curVer));
                }
            } finally {
                checking = false;
            }
        }).start();
    }

    public static void downloadAndInstallApkAsync(
            Context ctx,
            Handler mainHandler,
            String rawApkUrl,
            Callback cb
    ) {
        if (downloadingApk) return;
        downloadingApk = true;
        final String startUrl = (rawApkUrl != null && !rawApkUrl.trim().isEmpty()) ? rawApkUrl.trim() : DEFAULT_APK_URL;

        new Thread(() -> {
            HttpURLConnection conn = null;
            File tmp = null;
            try {
                File updDir = new File(ctx.getCacheDir(), "updates");
                if (!updDir.exists()) updDir.mkdirs();
                tmp = new File(updDir, "Meleven-M11.apk.tmp");
                File apk = new File(updDir, "Meleven-M11.apk");
                if (tmp.exists()) tmp.delete();

                String curUrl = startUrl;
                for (int hop = 0; hop < 5; hop++) {
                    conn = (HttpURLConnection) new URL(curUrl).openConnection();
                    conn.setInstanceFollowRedirects(true);
                    conn.setConnectTimeout(15000);
                    conn.setReadTimeout(90000);
                    conn.setRequestProperty("User-Agent", "MelevenM11-Updater/10.0");
                    int code = conn.getResponseCode();
                    if (code >= 300 && code < 400) {
                        String loc = conn.getHeaderField("Location");
                        conn.disconnect();
                        conn = null;
                        if (loc == null || loc.isEmpty()) throw new RuntimeException("Yönlendirme adresi boş.");
                        curUrl = loc;
                        continue;
                    }
                    if (code >= 400) throw new RuntimeException("HTTP " + code);
                    break;
                }
                if (conn == null) throw new RuntimeException("APK sunucusuna bağlanılamadı.");

                long total = conn.getContentLengthLong();
                long written = 0L;
                long lastUi = 0L;
                try (InputStream in = conn.getInputStream(); FileOutputStream out = new FileOutputStream(tmp)) {
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                        written += n;
                        long now = System.currentTimeMillis();
                        if (cb != null && (now - lastUi > 350)) {
                            lastUi = now;
                            int pct = total > 0 ? (int) Math.min(99, (written * 100L) / total) : 50;
                            String msg = total > 0 ? ("⬇️ %" + pct) : ("⬇️ " + (written / 1024) + " KB");
                            mainHandler.post(() -> cb.onApkDownloadProgress(pct, msg));
                        }
                    }
                    out.flush();
                }

                // Validate APK size & ZIP/PK magic header
                if (tmp.length() <= 50000) {
                    throw new RuntimeException("İndirilen APK eksik veya bozuk.");
                }
                byte[] magic = new byte[2];
                try (FileInputStream fis = new FileInputStream(tmp)) {
                    if (fis.read(magic) != 2 || magic[0] != 0x50 || magic[1] != 0x4B) {
                        throw new RuntimeException("Geçersiz APK dosyası.");
                    }
                }

                if (apk.exists()) apk.delete();
                if (!tmp.renameTo(apk)) {
                    try (FileInputStream in = new FileInputStream(tmp); FileOutputStream out = new FileOutputStream(apk)) {
                        byte[] buf = new byte[65536];
                        int n;
                        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                        out.flush();
                    }
                    tmp.delete();
                }

                if (cb != null) {
                    mainHandler.post(() -> cb.onApkDownloadProgress(100, "✅ Kurulum açılıyor..."));
                }

                mainHandler.post(() -> {
                    try {
                        if (Build.VERSION.SDK_INT >= 26 && !ctx.getPackageManager().canRequestPackageInstalls()) {
                            Toast.makeText(ctx, "Bir kerelik 'Bu kaynaktan izin ver'i aç, sonra tekrar dokun!", Toast.LENGTH_LONG).show();
                            Intent perm = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + ctx.getPackageName()));
                            perm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            ctx.startActivity(perm);
                            return;
                        }
                        Uri contentUri = Uri.parse("content://" + ctx.getPackageName() + ".apkprovider/Meleven-M11.apk");
                        Intent install = new Intent(Intent.ACTION_VIEW);
                        install.setDataAndType(contentUri, "application/vnd.android.package-archive");
                        install.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                        ctx.startActivity(install);
                    } catch (Exception ex) {
                        String em = "Kurulum açılamadı: " + (ex.getMessage() != null ? ex.getMessage() : "Hata");
                        Toast.makeText(ctx, em, Toast.LENGTH_LONG).show();
                        if (cb != null) cb.onApkDownloadProgress(-1, em);
                    }
                });
            } catch (Exception e) {
                if (tmp != null && tmp.exists()) tmp.delete();
                String em = "APK indirilemedi: " + (e.getMessage() != null ? e.getMessage() : "Hata");
                mainHandler.post(() -> {
                    Toast.makeText(ctx, em, Toast.LENGTH_LONG).show();
                    if (cb != null) cb.onApkDownloadProgress(-1, em);
                });
            } finally {
                if (conn != null) conn.disconnect();
                downloadingApk = false;
            }
        }).start();
    }

    private static boolean isValidMobileHtml(String html) {
        if (html == null || html.length() < 30000) return false;
        String lowHead = html.substring(0, Math.min(200, html.length())).toLowerCase();
        return lowHead.contains("<!doctype html")
                && html.contains("</html>")
                && html.contains("switchMobTab")
                && html.contains("toggleCepRail");
    }

    private static void copyAssetQuietly(AssetManager am, String assetName, File dst) {
        try (InputStream in = am.open(assetName); FileOutputStream out = new FileOutputStream(dst)) {
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
            }
            out.flush();
        } catch (Exception ignored) {
        }
    }

    private static String httpGetString(String urlStr, int readTimeoutMs) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(urlStr).openConnection();
        try {
            c.setInstanceFollowRedirects(true);
            c.setConnectTimeout(7000);
            c.setReadTimeout(readTimeoutMs);
            c.setRequestProperty("Cache-Control", "no-cache");
            c.setRequestProperty("User-Agent", "MelevenM11-OTA/10.0");
            int code = c.getResponseCode();
            if (code != 200) throw new RuntimeException("HTTP " + code);
            StringBuilder sb = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(c.getInputStream(), StandardCharsets.UTF_8))) {
                char[] buf = new char[8192];
                int n;
                while ((n = br.read(buf)) > 0) {
                    sb.append(buf, 0, n);
                }
            }
            return sb.toString();
        } finally {
            c.disconnect();
        }
    }
}
