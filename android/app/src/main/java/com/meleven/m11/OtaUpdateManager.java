package com.meleven.m11;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.AssetManager;
import android.net.Uri;
import android.os.Handler;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * Zero-Install Automatic Over-The-Air (OTA) UI Updater for Meleven driver (M11).
 * - Keeps a local writable copy of mobile.html & static assets in filesDir/ota/ so the app starts
 *   instantly offline with zero network delay and preserves all localStorage data seamlessly.
 * - Silently checks GitHub ota.json in the background on launch & resume. Whenever a newer mobile UI
 *   version is published, downloads mobile.html safely, validates it, atomically swaps it, and
 *   reloads WebView — ZERO APK download or reinstall required!
 */
public class OtaUpdateManager {

    public interface Callback {
        void onOtaApplied(String newVersion, String notes);
        void onOtaStatus(String state, String msg, String currentVersion);
    }

    private static final String PREFS = "meleven_ota_prefs";
    private static final String KEY_SEEDED_APK = "seeded_apk_code";
    private static final String KEY_UI_VER = "ota_ui_version";
    private static final String KEY_LAST_CHECK = "ota_last_check_ms";

    private static final String OTA_MANIFEST_URL =
            "https://raw.githubusercontent.com/tmelih356-star/Meleven-driver-M11/main/desktop/web/ota.json";
    private static final String FALLBACK_MOBILE_URL =
            "https://raw.githubusercontent.com/tmelih356-star/Meleven-driver-M11/main/desktop/web/mobile.html";

    private static final String[] STATIC_ASSETS = new String[]{
            "icon-192.png", "icon-512.png", "monster-logo.svg", "manifest.json"
    };

    private static volatile boolean checking = false;

    public static File getOtaDir(Context ctx) {
        File dir = new File(ctx.getFilesDir(), "ota");
        if (!dir.exists()) dir.mkdirs();
        return dir;
    }

    public static String getCurrentUiVersion(Context ctx, String fallbackVer) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String v = sp.getString(KEY_UI_VER, "");
        return (v != null && !v.isEmpty()) ? v : (fallbackVer != null ? fallbackVer : "9.3.0");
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
                        .putString(KEY_UI_VER, (apkVersionName != null ? apkVersionName : "9.3") + ".0")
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
                String notes = manifest.optString("notes", "").trim();

                if (remoteVer.isEmpty()) {
                    if (manual && cb != null) {
                        mainHandler.post(() -> cb.onOtaStatus("uptodate", "✅ Uygulaman güncel (v" + curVer + ")", curVer));
                    }
                    return;
                }

                // If a rare native Java/Android system update requires a newer APK, inform politely
                if (minApk > currentApkCode) {
                    if (cb != null) {
                        String msg = "📦 Yeni sistem motoru mevcut (v" + remoteVer + ") — Sistem APK Kontrol'den indirebilirsin.";
                        mainHandler.post(() -> cb.onOtaStatus("apk_needed", msg, curVer));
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
            c.setRequestProperty("User-Agent", "MelevenM11-OTA/9.3");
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
