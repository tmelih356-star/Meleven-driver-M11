package com.meleven.m11;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlarmManager;
import android.app.DownloadManager;
import android.app.PendingIntent;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.projection.MediaProjectionConfig;
import android.media.projection.MediaProjectionManager;
import android.os.BatteryManager;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.view.KeyEvent;
import android.util.Base64;
import java.io.ByteArrayOutputStream;
import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import org.json.JSONObject;
import android.net.Uri;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.provider.Settings;
import java.io.InputStream;
import java.io.OutputStream;
import org.json.JSONArray;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.Calendar;
import java.util.Collections;
import java.util.Enumeration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Meleven driver (M11) v7.0 — Offline-First Native Android Companion App
 * - Launches IMMEDIATELY into the standalone offline mobile UI (Cep + Baglan) with ZERO blocking connection screen!
 * - Native Android OS Heads-Up Notifications (NotificationChannel + 1-time POST_NOTIFICATIONS prompt + AlarmManager)
 * - Native WebChromeClient File Chooser (so Mobile Background Image & photo uploads work directly from Android Gallery!)
 * - Supports both Local Wi-Fi LAN discovery AND Remote Internet HTTPS Tunnels (trycloudflare.com / custom)
 * - Supports Android intent:// URIs & native DownloadManager saves
 */
public class MainActivity extends Activity {

    private static final String PREFS = "meleven_m11_prefs";
    private static final String KEY_HOST = "pc_host";
    private static final String KEY_AUTO_CONN = "auto_connect";
    private static final String KEY_ASKED_NOTIF = "asked_notif_perm_v7";
    private static final int DEFAULT_PORT = 47110;
    private static final int REQ_FILE_CHOOSER = 2001;
    private static final int REQ_NOTIF_PERM = 1001;
    private static final int REQ_SCREEN_CAST = 3001;
    private static final String KEY_BG_ENABLED = "bg_service_enabled";
    private static final String OFFLINE_URL = "file:///android_asset/mobile.html";

    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private String activeHost = "";
    private String activeRemoteHost = "";
    private String pendingApkUrl = OtaUpdateManager.DEFAULT_APK_URL;
    private long lastBackPressMs = 0L;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicBoolean scanning = new AtomicBoolean(false);
    private volatile String cachedInstalledAppsJson = null;
    private final ConcurrentHashMap<String, String> cachedAppIcons = new ConcurrentHashMap<>();
    private volatile boolean isTorchOn = false;
    private static volatile MainActivity foregroundActivity = null;

    public static MainActivity getForegroundActivity() {
        return foregroundActivity;
    }

    public void notifyCapturedNotificationsChanged() {
        mainHandler.post(() -> {
            if (webView != null) {
                webView.evaluateJavascript("if(window.onNativeNotifsUpdated){window.onNativeNotifsUpdated();}", null);
            }
        });
    }

    public void triggerScreenCastFromPc() {
        startScreenCastPermissionPrompt();
    }

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // Create system notification channel immediately so it shows up in Android Settings -> Apps -> Meleven M11 -> Notifications
        PlanAlarmReceiver.ensureChannel(this);

        // Ask Android 13+ notification permission ONCE on first launch (never asks again!)
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        if (Build.VERSION.SDK_INT >= 33 && !sp.getBoolean(KEY_ASKED_NOTIF, false)) {
            sp.edit().putBoolean(KEY_ASKED_NOTIF, true).apply();
            if (checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, REQ_NOTIF_PERM);
            }
        }

        FrameLayout rootLayout = new FrameLayout(this);
        rootLayout.setBackgroundColor(Color.parseColor("#070606"));
        setContentView(rootLayout);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#070606"));
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setAllowFileAccess(true);
        ws.setAllowFileAccessFromFileURLs(true);
        ws.setAllowUniversalAccessFromFileURLs(true);
        ws.setCacheMode(WebSettings.LOAD_NO_CACHE);
        ws.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setTextZoom(100);
        ws.setSupportZoom(false);
        ws.setBuiltInZoomControls(false);
        ws.setDisplayZoomControls(false);
        ws.setUserAgentString(ws.getUserAgentString() + " MelevenM11APK/14.0");

        webView.addJavascriptInterface(new AndroidBridge(), "M11Android");

        // Enable Android Gallery / File Picker for <input type="file"> (fixes mobile background image selection!)
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (filePathCallback != null) {
                    filePathCallback.onReceiveValue(null);
                    filePathCallback = null;
                }
                filePathCallback = cb;
                try {
                    Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                    intent.addCategory(Intent.CATEGORY_OPENABLE);
                    String[] types = params != null ? params.getAcceptTypes() : null;
                    if (types != null && types.length > 0 && types[0] != null && !types[0].isEmpty()) {
                        intent.setType(types[0]);
                    } else {
                        intent.setType("*/*");
                    }
                    startActivityForResult(Intent.createChooser(intent, "Dosya / Resim Seç"), REQ_FILE_CHOOSER);
                    return true;
                } catch (Exception e) {
                    filePathCallback = null;
                    return false;
                }
            }
        });

        // Native MediaStore Gallery hook so videos/images appear directly in Android Gallery!
        webView.setDownloadListener((url, userAgent, contentDisposition, mimetype, contentLength) -> {
            String fileName = URLUtil.guessFileName(url, contentDisposition, mimetype);
            saveToGalleryAsync(url, fileName, mimetype != null ? mimetype : "");
        });

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String urlStr = uri.toString();
                String scheme = uri.getScheme();
                if ("file".equalsIgnoreCase(scheme)) {
                    return false;
                }
                if ("intent".equalsIgnoreCase(scheme)) {
                    try {
                        Intent intent = Intent.parseUri(urlStr, Intent.URI_INTENT_SCHEME);
                        if (intent.resolveActivity(getPackageManager()) != null) {
                            startActivity(intent);
                        } else {
                            String fb = intent.getStringExtra("browser_fallback_url");
                            if (fb != null && !fb.isEmpty()) {
                                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(fb)));
                            }
                        }
                    } catch (Exception ignored) {
                    }
                    return true;
                }
                String host = uri.getHost();
                if (host != null) {
                    if (!activeHost.isEmpty() && activeHost.contains(host)) return false;
                    if (!activeRemoteHost.isEmpty() && activeRemoteHost.equalsIgnoreCase(host)) return false;
                    if (host.endsWith(".trycloudflare.com") && urlStr.contains("/mobile")) return false;
                }
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (Exception ignored) {
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request.isForMainFrame()) {
                    String failingUrl = request.getUrl() != null ? request.getUrl().toString() : "";
                    if (!failingUrl.startsWith("file://")) {
                        mainHandler.post(() -> loadOfflineStandalone());
                    }
                }
            }
        });

        rootLayout.addView(webView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Always start immediately in the clean standalone offline mobile planner UI (no PC auto-connect!)
        loadOfflineStandalone();

        // Silently pull latest mobile UI updates Over-The-Air (ZERO APK reinstall needed!)
        triggerOtaCheck(false);
    }

    @Override
    protected void onResume() {
        super.onResume();
        foregroundActivity = this;
        if (OtaUpdateManager.shouldAutoCheck(this)) {
            triggerOtaCheck(false);
        }
    }

    private int getApkVersionCode() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionCode;
        } catch (Exception ignored) {
            return 110;
        }
    }

    private String getApkVersionName() {
        try {
            String vn = getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            return vn != null ? vn : "11.0";
        } catch (Exception ignored) {
            return "11.0";
        }
    }

    private OtaUpdateManager.Callback makeOtaCallback() {
        return new OtaUpdateManager.Callback() {
            @Override
            public void onOtaApplied(String newVersion, String notes) {
                String toastMsg = "✨ Meleven otomatik güncellendi (v" + newVersion + ")!";
                Toast.makeText(MainActivity.this, toastMsg, Toast.LENGTH_LONG).show();
                String curUrl = webView != null ? webView.getUrl() : "";
                // If currently viewing local standalone mobile UI, reload seamlessly to apply immediately!
                if (curUrl == null || curUrl.startsWith("file://")) {
                    loadOfflineStandalone();
                } else {
                    String js = "if(window.onAndroidOtaStatus){window.onAndroidOtaStatus('applied','"
                            + jsEscape(toastMsg) + "','" + jsEscape(newVersion) + "');}";
                    webView.evaluateJavascript(js, null);
                }
            }

            @Override
            public void onOtaStatus(String state, String msg, String currentVersion) {
                if (webView != null) {
                    String js = "if(window.onAndroidOtaStatus){window.onAndroidOtaStatus('"
                            + jsEscape(state) + "','" + jsEscape(msg) + "','" + jsEscape(currentVersion) + "');}";
                    webView.evaluateJavascript(js, null);
                }
            }

            @Override
            public void onUpdateAvailable(String kind, String remoteVersion, String apkUrl, String notes) {
                if (apkUrl != null && !apkUrl.isEmpty()) pendingApkUrl = apkUrl;
                if (webView != null) {
                    String js = "if(window.onAndroidUpdateBadge){window.onAndroidUpdateBadge('"
                            + jsEscape(kind) + "','" + jsEscape(remoteVersion) + "','" + jsEscape(notes) + "');}";
                    webView.evaluateJavascript(js, null);
                }
            }

            @Override
            public void onApkDownloadProgress(int percent, String msg) {
                if (webView != null) {
                    String js = "if(window.onAndroidApkProgress){window.onAndroidApkProgress("
                            + percent + ",'" + jsEscape(msg) + "');}";
                    webView.evaluateJavascript(js, null);
                }
            }
        };
    }

    private void triggerOtaCheck(boolean manual) {
        OtaUpdateManager.checkAndApplyAsync(
                this,
                mainHandler,
                getApkVersionCode(),
                getApkVersionName(),
                manual,
                makeOtaCallback()
        );
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_FILE_CHOOSER) {
            if (filePathCallback == null) return;
            Uri[] results = null;
            if (resultCode == Activity.RESULT_OK && data != null) {
                Uri uri = data.getData();
                if (uri != null) {
                    results = new Uri[]{uri};
                }
            }
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
            return;
        }
        if (requestCode == REQ_SCREEN_CAST) {
            if (resultCode == Activity.RESULT_OK && data != null) {
                Intent svc = new Intent(this, PhoneControlService.class);
                svc.setAction(PhoneControlService.ACTION_START_SCREEN);
                svc.putExtra(PhoneControlService.EXTRA_RESULT_CODE, resultCode);
                svc.putExtra(PhoneControlService.EXTRA_RESULT_DATA, data);
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    startForegroundService(svc);
                } else {
                    startService(svc);
                }
            } else {
                Toast.makeText(this, "Canlı ekran paylaşımı iptal edildi.", Toast.LENGTH_SHORT).show();
            }
        }
    }

    @Override
    protected void onPause() {
        if (foregroundActivity == this) foregroundActivity = null;
        super.onPause();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (intent != null && intent.getBooleanExtra("trigger_screen_cast", false)) {
            startScreenCastPermissionPrompt();
        }
    }

    private void ensureBackgroundServiceRunning() {
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        if (!sp.getBoolean(KEY_BG_ENABLED, true)) return;
        String h = sp.getString(KEY_HOST, "").trim();
        if (h.isEmpty()) return;
        try {
            Intent svc = new Intent(this, PhoneControlService.class);
            svc.setAction(PhoneControlService.ACTION_START_BG);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(svc);
            } else {
                startService(svc);
            }
        } catch (Exception ignored) {}
    }

    private void startScreenCastPermissionPrompt() {
        mainHandler.post(() -> {
            try {
                MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
                if (mpm != null) {
                    Intent captureIntent;
                    if (Build.VERSION.SDK_INT >= 34) {
                        // Android 14/15: Force ENTIRE DEVICE SCREEN (all apps, Home, WhatsApp, etc. — NOT single app!)
                        captureIntent = mpm.createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay());
                    } else {
                        captureIntent = mpm.createScreenCaptureIntent();
                    }
                    startActivityForResult(captureIntent, REQ_SCREEN_CAST);
                }
            } catch (Exception e) {
                Toast.makeText(this, "Canlı ekran başlatılamadı: " + e.getMessage(), Toast.LENGTH_SHORT).show();
            }
        });
    }

    private void loadOfflineStandalone() {
        String otaUrl = OtaUpdateManager.ensureSeeded(this, getApkVersionCode(), getApkVersionName());
        webView.loadUrl(otaUrl);
    }

    private String normalizeHostOnly(String raw) {
        String s = raw == null ? "" : raw.trim();
        s = s.replace("http://", "").replace("https://", "");
        int slash = s.indexOf('/');
        if (slash >= 0) s = s.substring(0, slash);
        return s.trim();
    }

    private String normalizeMobileUrl(String raw) {
        String host = normalizeHostOnly(raw);
        if (host.contains(":")) {
            return "http://" + host + "/mobile";
        }
        return "http://" + host + ":" + DEFAULT_PORT + "/mobile";
    }

    private String normalizeVersionUrl(String raw) {
        String host = normalizeHostOnly(raw);
        if (host.contains(":")) {
            return "http://" + host + "/api/version";
        }
        return "http://" + host + ":" + DEFAULT_PORT + "/api/version";
    }

    private void notifyJsStatus(boolean ok, String msg) {
        String safe = msg.replace("\\", "\\\\").replace("'", "\\'");
        mainHandler.post(() -> webView.evaluateJavascript(
                "if(window.onAndroidPcStatus){window.onAndroidPcStatus(" + ok + ",'" + safe + "');}", null));
    }

    private boolean isUrlReachable(String checkUrl, int timeoutMs) {
        HttpURLConnection conn = null;
        try {
            URL u = new URL(checkUrl);
            conn = (HttpURLConnection) u.openConnection();
            conn.setConnectTimeout(timeoutMs);
            conn.setReadTimeout(timeoutMs);
            conn.setRequestMethod("GET");
            return conn.getResponseCode() == 200;
        } catch (Exception ignored) {
            return false;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void probeAndSwitchToPc(String rawHost, boolean silent) {
        String clean = normalizeHostOnly(rawHost);
        if (clean.isEmpty()) {
            if (!silent) notifyJsStatus(false, "PC IP adresini yaz veya Wi-Fi Bul'a bas!");
            return;
        }
        new Thread(() -> {
            boolean ok = isUrlReachable(normalizeVersionUrl(clean), 1100);
            if (ok) {
                activeHost = clean;
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, clean).apply();
                ensureBackgroundServiceRunning();
                String targetUrl = normalizeMobileUrl(clean);
                mainHandler.post(() -> {
                    webView.clearCache(true);
                    webView.loadUrl(targetUrl);
                });
            } else if (!silent) {
                notifyJsStatus(false, "PC bulunamadı (" + clean + ") — PC açık ve aynı Wi-Fi'da mı?");
            }
        }).start();
    }

    private void connectRemoteSmart(String remoteUrl, String lanIp) {
        new Thread(() -> {
            // 1) Fast check LAN IP first if at home
            if (lanIp != null && !lanIp.trim().isEmpty()) {
                String cleanLan = normalizeHostOnly(lanIp);
                if (isUrlReachable(normalizeVersionUrl(cleanLan), 850)) {
                    activeHost = cleanLan;
                    getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, cleanLan).apply();
                    ensureBackgroundServiceRunning();
                    String lanTarget = normalizeMobileUrl(cleanLan);
                    mainHandler.post(() -> {
                        Toast.makeText(MainActivity.this, "Ev Wi-Fi üzerinden bağlanıldı!", Toast.LENGTH_SHORT).show();
                        webView.clearCache(true);
                        webView.loadUrl(lanTarget);
                    });
                    return;
                }
            }
            // 2) Connect over Internet HTTPS tunnel!
            try {
                Uri u = Uri.parse(remoteUrl);
                if (u.getHost() != null) activeRemoteHost = u.getHost();
            } catch (Exception ignored) {
            }
            mainHandler.post(() -> {
                Toast.makeText(MainActivity.this, "🌐 İnternet üzerinden PC'ye bağlanılıyor...", Toast.LENGTH_SHORT).show();
                webView.clearCache(true);
                webView.loadUrl(remoteUrl);
            });
        }).start();
    }

    private String detectLocalSubnetPrefix() {
        try {
            WifiManager wm = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
            if (wm != null) {
                WifiInfo wi = wm.getConnectionInfo();
                int ip = wi != null ? wi.getIpAddress() : 0;
                if (ip != 0) {
                    return (ip & 0xff) + "." + ((ip >> 8) & 0xff) + "." + ((ip >> 16) & 0xff) + ".";
                }
            }
        } catch (Exception ignored) {
        }
        try {
            Enumeration<NetworkInterface> nis = NetworkInterface.getNetworkInterfaces();
            for (NetworkInterface ni : Collections.list(nis)) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress addr : Collections.list(ni.getInetAddresses())) {
                    if (addr instanceof Inet4Address && !addr.isLoopbackAddress()) {
                        String host = addr.getHostAddress();
                        if (host != null && host.contains(".")) {
                            return host.substring(0, host.lastIndexOf('.') + 1);
                        }
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return "192.168.1.";
    }

    private void startLanScanInBackground() {
        if (!scanning.compareAndSet(false, true)) return;
        String prefix = detectLocalSubnetPrefix();
        ExecutorService pool = Executors.newFixedThreadPool(32);
        AtomicBoolean found = new AtomicBoolean(false);

        for (int i = 1; i <= 254; i++) {
            final String ip = prefix + i;
            pool.execute(() -> {
                if (found.get()) return;
                if (isUrlReachable("http://" + ip + ":" + DEFAULT_PORT + "/api/version", 420)) {
                    if (found.compareAndSet(false, true)) {
                        activeHost = ip;
                        getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, ip).apply();
                        ensureBackgroundServiceRunning();
                        mainHandler.post(() -> {
                            scanning.set(false);
                            Toast.makeText(MainActivity.this, "Meleven PC bulundu: " + ip, Toast.LENGTH_SHORT).show();
                            webView.clearCache(true);
                            webView.loadUrl(normalizeMobileUrl(ip));
                        });
                    }
                }
            });
        }

        pool.shutdown();
        new Thread(() -> {
            try {
                pool.awaitTermination(5, TimeUnit.SECONDS);
            } catch (InterruptedException ignored) {
            }
            if (!found.get()) {
                scanning.set(false);
                notifyJsStatus(false, "Wi-Fi'da açık PC bulunamadı — Bağımsız Mobil Modda devam ediliyor.");
            }
        }).start();
    }

    private void scheduleSingleSlotAlarm(String slotKey, String title, Calendar cal, String timeHm, String alertStyle, String soundTone, int repeatDays) {
        try {
            String basePlanId = slotKey != null ? slotKey.replaceFirst("_s\\d+$", "") : "";
            Intent intent = new Intent(this, PlanAlarmReceiver.class);
            intent.putExtra(PlanAlarmReceiver.EXTRA_PLAN_ID, basePlanId);
            intent.putExtra(PlanAlarmReceiver.EXTRA_SLOT_KEY, slotKey);
            intent.putExtra(PlanAlarmReceiver.EXTRA_TITLE, title);
            intent.putExtra(PlanAlarmReceiver.EXTRA_TIME, timeHm);
            intent.putExtra(PlanAlarmReceiver.EXTRA_ALERT_STYLE, alertStyle != null ? alertStyle : "sound_vibrate");
            intent.putExtra(PlanAlarmReceiver.EXTRA_SOUND_TONE, (soundTone != null && !soundTone.isEmpty()) ? soundTone : "meleven");
            intent.putExtra(PlanAlarmReceiver.EXTRA_REPEAT_DAYS, repeatDays);
            intent.putExtra(PlanAlarmReceiver.EXTRA_EPOCH, System.currentTimeMillis());

            int flags = PendingIntent.FLAG_UPDATE_CURRENT;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) flags |= PendingIntent.FLAG_IMMUTABLE;
            PendingIntent pi = PendingIntent.getBroadcast(this, Math.abs(slotKey.hashCode()), intent, flags);

            AlarmManager am = (AlarmManager) getSystemService(ALARM_SERVICE);
            if (am != null) {
                PlanAlarmReceiver.scheduleExactClock(this, am, cal.getTimeInMillis(), pi);
            }
        } catch (Exception ignored) {
        }
    }

    private void scheduleNativeAlarmV2(String planId, String title, String datesJson, String weekdaysJson, String timesJson, String alertStyle) {
        scheduleNativeAlarmV3(planId, title, datesJson, weekdaysJson, timesJson, alertStyle, "meleven");
    }

    private void scheduleNativeAlarmV3(String planId, String title, String datesJson, String weekdaysJson, String timesJson, String alertStyle, String soundTone) {
        if (planId == null || planId.isEmpty()) return;
        cancelNativeAlarm(planId);
        PlanAlarmReceiver.markPlanActive(this, planId);
        try {
            JSONArray timesArr = new JSONArray(timesJson != null ? timesJson : "[]");
            JSONArray datesArr = new JSONArray(datesJson != null ? datesJson : "[]");
            JSONArray wdsArr = new JSONArray(weekdaysJson != null ? weekdaysJson : "[]");
            int slotIdx = 0;

            for (int ti = 0; ti < timesArr.length() && slotIdx < 24; ti++) {
                String timeHm = timesArr.optString(ti, "");
                if (!timeHm.contains(":")) continue;
                String[] hm = timeHm.split(":");
                int hour = Integer.parseInt(hm[0].trim());
                int minute = Integer.parseInt(hm[1].trim());

                if (datesArr.length() > 0) {
                    for (int di = 0; di < datesArr.length() && slotIdx < 24; di++) {
                        String dIso = datesArr.optString(di, "").trim();
                        if (dIso.length() != 10) continue;
                        String[] ymd = dIso.split("-");
                        Calendar cal = Calendar.getInstance();
                        cal.set(Calendar.YEAR, Integer.parseInt(ymd[0]));
                        cal.set(Calendar.MONTH, Integer.parseInt(ymd[1]) - 1);
                        cal.set(Calendar.DAY_OF_MONTH, Integer.parseInt(ymd[2]));
                        cal.set(Calendar.HOUR_OF_DAY, hour);
                        cal.set(Calendar.MINUTE, minute);
                        cal.set(Calendar.SECOND, 0);
                        cal.set(Calendar.MILLISECOND, 0);
                        if (cal.getTimeInMillis() > System.currentTimeMillis()) {
                            scheduleSingleSlotAlarm(planId + "_s" + (slotIdx++), title, cal, timeHm, alertStyle, soundTone, 0);
                        }
                    }
                } else if (wdsArr.length() > 0) {
                    for (int wi = 0; wi < wdsArr.length() && slotIdx < 24; wi++) {
                        int pyWd = wdsArr.optInt(wi, -1); // 0=Mon..6=Sun
                        if (pyWd < 0 || pyWd > 6) continue;
                        int calDow = (pyWd == 6) ? Calendar.SUNDAY : (pyWd + 2); // Calendar.MONDAY=2
                        Calendar cal = Calendar.getInstance();
                        cal.set(Calendar.HOUR_OF_DAY, hour);
                        cal.set(Calendar.MINUTE, minute);
                        cal.set(Calendar.SECOND, 0);
                        cal.set(Calendar.MILLISECOND, 0);
                        int diff = (calDow - cal.get(Calendar.DAY_OF_WEEK) + 7) % 7;
                        if (diff == 0 && cal.getTimeInMillis() <= System.currentTimeMillis()) diff = 7;
                        cal.add(Calendar.DAY_OF_YEAR, diff);
                        scheduleSingleSlotAlarm(planId + "_s" + (slotIdx++), title, cal, timeHm, alertStyle, soundTone, 7);
                    }
                } else {
                    Calendar cal = Calendar.getInstance();
                    cal.set(Calendar.HOUR_OF_DAY, hour);
                    cal.set(Calendar.MINUTE, minute);
                    cal.set(Calendar.SECOND, 0);
                    cal.set(Calendar.MILLISECOND, 0);
                    if (cal.getTimeInMillis() <= System.currentTimeMillis()) cal.add(Calendar.DAY_OF_YEAR, 1);
                    scheduleSingleSlotAlarm(planId + "_s" + (slotIdx++), title, cal, timeHm, alertStyle, soundTone, 1);
                }
            }
        } catch (Exception ignored) {
        }
    }

    private void scheduleNativeAlarm(String planId, String title, String dateIso, String timeHm) {
        String dJson = (dateIso != null && dateIso.trim().length() == 10) ? ("[\"" + dateIso.trim() + "\"]") : "[]";
        String tJson = (timeHm != null && timeHm.contains(":")) ? ("[\"" + timeHm.trim() + "\"]") : "[]";
        scheduleNativeAlarmV2(planId, title, dJson, "[]", tJson, "sound_vibrate");
    }

    private void cancelNativeAlarm(String planId) {
        if (planId == null || planId.isEmpty()) return;
        PlanAlarmReceiver.markPlanCancelled(this, planId);
        try {
            AlarmManager am = (AlarmManager) getSystemService(ALARM_SERVICE);
            if (am == null) return;
            int flags = PendingIntent.FLAG_UPDATE_CURRENT;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) flags |= PendingIntent.FLAG_IMMUTABLE;
            Intent base = new Intent(this, PlanAlarmReceiver.class);
            am.cancel(PendingIntent.getBroadcast(this, Math.abs(planId.hashCode()), base, flags));
            for (int i = 0; i < 24; i++) {
                String k = planId + "_s" + i;
                am.cancel(PendingIntent.getBroadcast(this, Math.abs(k.hashCode()), base, flags));
            }
        } catch (Exception ignored) {
        }
    }

    private void saveToGalleryAsync(String downloadUrl, String rawFileName, String rawMime) {
        if (downloadUrl == null || downloadUrl.trim().isEmpty()) return;
        final String fileName = (rawFileName != null && !rawFileName.trim().isEmpty())
                ? rawFileName.trim() : ("meleven_" + System.currentTimeMillis() + ".mp4");
        final String low = fileName.toLowerCase();
        String mime = rawMime != null ? rawMime.trim().toLowerCase() : "";
        if (mime.isEmpty() || mime.equals("application/octet-stream")) {
            if (low.endsWith(".png")) mime = "image/png";
            else if (low.endsWith(".webp")) mime = "image/webp";
            else if (low.endsWith(".gif")) mime = "image/gif";
            else if (low.endsWith(".jpg") || low.endsWith(".jpeg")) mime = "image/jpeg";
            else if (low.endsWith(".m4a")) mime = "audio/mp4";
            else if (low.endsWith(".mp3")) mime = "audio/mpeg";
            else mime = "video/mp4";
        }
        final String finalMime = mime;
        mainHandler.post(() -> Toast.makeText(MainActivity.this, "⬇️ Galeriye indiriliyor: " + fileName, Toast.LENGTH_SHORT).show());

        new Thread(() -> {
            HttpURLConnection conn = null;
            try {
                URL u = new URL(downloadUrl);
                conn = (HttpURLConnection) u.openConnection();
                conn.setInstanceFollowRedirects(true);
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(60000);
                conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 13) MelevenM11/7.0");
                int code = conn.getResponseCode();
                if (code >= 300 && code < 400) {
                    String loc = conn.getHeaderField("Location");
                    if (loc != null && !loc.isEmpty()) {
                        conn.disconnect();
                        conn = (HttpURLConnection) new URL(loc).openConnection();
                        conn.setConnectTimeout(15000);
                        conn.setReadTimeout(60000);
                        conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 13) MelevenM11/7.0");
                    }
                }
                if (conn.getResponseCode() >= 400) {
                    throw new RuntimeException("HTTP " + conn.getResponseCode());
                }

                if (Build.VERSION.SDK_INT >= 29) {
                    ContentResolver resolver = getContentResolver();
                    ContentValues values = new ContentValues();
                    values.put(MediaStore.MediaColumns.DISPLAY_NAME, fileName);
                    values.put(MediaStore.MediaColumns.MIME_TYPE, finalMime);
                    values.put(MediaStore.MediaColumns.IS_PENDING, 1);

                    Uri collection;
                    if (finalMime.startsWith("image/")) {
                        values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/Meleven");
                        collection = MediaStore.Images.Media.EXTERNAL_CONTENT_URI;
                    } else if (finalMime.startsWith("audio/")) {
                        values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_MUSIC + "/Meleven");
                        collection = MediaStore.Audio.Media.EXTERNAL_CONTENT_URI;
                    } else {
                        values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/Meleven");
                        collection = MediaStore.Video.Media.EXTERNAL_CONTENT_URI;
                    }

                    Uri itemUri = resolver.insert(collection, values);
                    if (itemUri == null) throw new RuntimeException("MediaStore kaydı açılamadı");
                    try (InputStream in = conn.getInputStream(); OutputStream out = resolver.openOutputStream(itemUri)) {
                        if (out == null) throw new RuntimeException("Çıktı akışı açılamadı");
                        byte[] buf = new byte[65536];
                        int n;
                        while ((n = in.read(buf)) > 0) {
                            out.write(buf, 0, n);
                        }
                        out.flush();
                    }
                    ContentValues doneVals = new ContentValues();
                    doneVals.put(MediaStore.MediaColumns.IS_PENDING, 0);
                    resolver.update(itemUri, doneVals, null, null);
                } else {
                    DownloadManager.Request req = new DownloadManager.Request(Uri.parse(downloadUrl));
                    req.setMimeType(finalMime);
                    req.setTitle(fileName);
                    req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                    String dir = finalMime.startsWith("image/") ? Environment.DIRECTORY_PICTURES : Environment.DIRECTORY_MOVIES;
                    req.setDestinationInExternalPublicDir(dir, fileName);
                    DownloadManager dm = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
                    if (dm != null) dm.enqueue(req);
                }

                String okMsg = "✅ Galeriye kaydedildi: " + fileName;
                mainHandler.post(() -> {
                    Toast.makeText(MainActivity.this, okMsg, Toast.LENGTH_LONG).show();
                    String safe = okMsg.replace("\\", "\\\\").replace("'", "\\'");
                    webView.evaluateJavascript("if(window.onAndroidGallerySaved){window.onAndroidGallerySaved(true,'" + safe + "');}", null);
                });
            } catch (Exception e) {
                String errMsg = "Galeriye indirilemedi: " + e.getMessage();
                mainHandler.post(() -> {
                    Toast.makeText(MainActivity.this, errMsg, Toast.LENGTH_LONG).show();
                    String safe = errMsg.replace("\\", "\\\\").replace("'", "\\'");
                    webView.evaluateJavascript("if(window.onAndroidGallerySaved){window.onAndroidGallerySaved(false,'" + safe + "');}", null);
                });
            } finally {
                if (conn != null) conn.disconnect();
            }
        }).start();
    }

    private static String jsEscape(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\")
                .replace("'", "\\'")
                .replace("\r", "")
                .replace("\n", " ");
    }

    @Override
    public void onBackPressed() {
        if (webView.canGoBack()) {
            webView.goBack();
            return;
        }
        long now = System.currentTimeMillis();
        if (now - lastBackPressMs < 1800) {
            super.onBackPressed();
        } else {
            lastBackPressMs = now;
            Toast.makeText(this, "Çıkmak için tekrar geri tuşuna bas", Toast.LENGTH_SHORT).show();
        }
    }

    public class AndroidBridge {
        @JavascriptInterface
        public boolean isNativeApk() {
            return true;
        }

        @JavascriptInterface
        public String getSavedHost() {
            return activeHost != null ? activeHost : "";
        }

        @JavascriptInterface
        public void setAutoConnect(boolean on) {
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean(KEY_AUTO_CONN, on).apply();
        }

        @JavascriptInterface
        public void connectToPc(String host) {
            probeAndSwitchToPc(host, false);
        }

        @JavascriptInterface
        public void connectToRemoteUrl(String remoteUrl, String lanIp) {
            connectRemoteSmart(remoteUrl, lanIp);
        }

        @JavascriptInterface
        public void scanLanForPc() {
            startLanScanInBackground();
        }

        @JavascriptInterface
        public void disconnectToOffline() {
            mainHandler.post(() -> loadOfflineStandalone());
        }

        @JavascriptInterface
        public void openServerSettings() {
            startLanScanInBackground();
        }

        @JavascriptInterface
        public void showOsNotification(String title, String body, int id) {
            PlanAlarmReceiver.postOsNotification(MainActivity.this, title, body, id);
        }

        @JavascriptInterface
        public void schedulePlanAlarm(String planId, String title, String dateIso, String timeHm) {
            scheduleNativeAlarm(planId, title, dateIso, timeHm);
        }

        @JavascriptInterface
        public void schedulePlanAlarmV2(String planId, String title, String datesJson, String weekdaysJson, String timesJson, String alertStyle) {
            scheduleNativeAlarmV2(planId, title, datesJson, weekdaysJson, timesJson, alertStyle);
        }

        @JavascriptInterface
        public void schedulePlanAlarmV3(String planId, String title, String datesJson, String weekdaysJson, String timesJson, String alertStyle, String soundTone) {
            scheduleNativeAlarmV3(planId, title, datesJson, weekdaysJson, timesJson, alertStyle, soundTone);
        }

        @JavascriptInterface
        public void previewAlarmTone(String soundTone, String alertStyle) {
            PlanAlarmReceiver.playCustomAlarmToneAndVibrate(MainActivity.this, alertStyle, soundTone);
        }

        @JavascriptInterface
        public String getInstalledPhoneApps(boolean forceRefresh) {
            if (!forceRefresh && cachedInstalledAppsJson != null) {
                return cachedInstalledAppsJson;
            }
            try {
                PackageManager pm = getPackageManager();
                Intent mainIntent = new Intent(Intent.ACTION_MAIN, null);
                mainIntent.addCategory(Intent.CATEGORY_LAUNCHER);
                List<ResolveInfo> list = pm.queryIntentActivities(mainIntent, 0);
                List<JSONObject> items = new ArrayList<>();
                String selfPkg = getPackageName();
                java.util.HashSet<String> seen = new java.util.HashSet<>();
                for (ResolveInfo ri : list) {
                    if (ri == null || ri.activityInfo == null) continue;
                    String pkg = ri.activityInfo.packageName;
                    if (pkg == null || pkg.equals(selfPkg) || seen.contains(pkg)) continue;
                    seen.add(pkg);
                    CharSequence lblCs = ri.loadLabel(pm);
                    String lbl = lblCs != null ? lblCs.toString().trim() : pkg;
                    JSONObject obj = new JSONObject();
                    obj.put("pkg", pkg);
                    obj.put("name", lbl);
                    items.add(obj);
                }
                final Collator trCol = Collator.getInstance(new Locale("tr", "TR"));
                Collections.sort(items, (a, b) -> trCol.compare(a.optString("name", ""), b.optString("name", "")));
                JSONArray arr = new JSONArray();
                for (JSONObject o : items) arr.put(o);
                cachedInstalledAppsJson = arr.toString();
                return cachedInstalledAppsJson;
            } catch (Exception e) {
                return "[]";
            }
        }

        @JavascriptInterface
        public String getPhoneAppIcon(String pkg) {
            if (pkg == null || pkg.isEmpty()) return "";
            String hit = cachedAppIcons.get(pkg);
            if (hit != null) return hit;
            try {
                Drawable dr = getPackageManager().getApplicationIcon(pkg);
                int sz = 56;
                Bitmap bmp = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
                Canvas cv = new Canvas(bmp);
                dr.setBounds(0, 0, sz, sz);
                dr.draw(cv);
                ByteArrayOutputStream bos = new ByteArrayOutputStream();
                bmp.compress(Bitmap.CompressFormat.PNG, 90, bos);
                bmp.recycle();
                String dataUri = "data:image/png;base64," + Base64.encodeToString(bos.toByteArray(), Base64.NO_WRAP);
                cachedAppIcons.put(pkg, dataUri);
                return dataUri;
            } catch (Exception ignored) {
                return "";
            }
        }

        @JavascriptInterface
        public boolean launchPhoneApp(String pkg) {
            if (pkg == null || pkg.isEmpty()) return false;
            try {
                Intent launch = getPackageManager().getLaunchIntentForPackage(pkg);
                if (launch == null) return false;
                launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(launch);
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        // ===== PC -> MOBILE REMOTE CONTROL BRIDGE (v12.0) =====
        @JavascriptInterface
        public String getPhoneTelemetry() {
            JSONObject obj = new JSONObject();
            try {
                String mfg = Build.MANUFACTURER != null ? Build.MANUFACTURER.trim() : "";
                String mdl = Build.MODEL != null ? Build.MODEL.trim() : "Android";
                String devName = (!mfg.isEmpty() && !mdl.toLowerCase(Locale.ROOT).startsWith(mfg.toLowerCase(Locale.ROOT)))
                        ? (Character.toUpperCase(mfg.charAt(0)) + mfg.substring(1) + " " + mdl)
                        : mdl;
                obj.put("deviceName", devName);
                obj.put("androidVersion", "Android " + (Build.VERSION.RELEASE != null ? Build.VERSION.RELEASE : ""));
                obj.put("apkVersion", getApkVersionName());

                int batPct = -1;
                boolean charging = false;
                try {
                    Intent batIntent = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
                    if (batIntent != null) {
                        int level = batIntent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                        int scale = batIntent.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                        if (level >= 0 && scale > 0) batPct = Math.round((level * 100f) / scale);
                        int st = batIntent.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                        charging = (st == BatteryManager.BATTERY_STATUS_CHARGING || st == BatteryManager.BATTERY_STATUS_FULL);
                    }
                } catch (Exception ignored) {}
                obj.put("batteryPct", batPct);
                obj.put("charging", charging);

                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am != null) {
                    int mMax = Math.max(1, am.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
                    int rMax = Math.max(1, am.getStreamMaxVolume(AudioManager.STREAM_RING));
                    int aMax = Math.max(1, am.getStreamMaxVolume(AudioManager.STREAM_ALARM));
                    obj.put("mediaVol", Math.round((am.getStreamVolume(AudioManager.STREAM_MUSIC) * 100f) / mMax));
                    obj.put("ringVol", Math.round((am.getStreamVolume(AudioManager.STREAM_RING) * 100f) / rMax));
                    obj.put("alarmVol", Math.round((am.getStreamVolume(AudioManager.STREAM_ALARM) * 100f) / aMax));
                    int rm = am.getRingerMode();
                    obj.put("ringerMode", rm == AudioManager.RINGER_MODE_SILENT ? "silent" : (rm == AudioManager.RINGER_MODE_VIBRATE ? "vibrate" : "normal"));
                } else {
                    obj.put("mediaVol", 50);
                    obj.put("ringVol", 50);
                    obj.put("alarmVol", 50);
                    obj.put("ringerMode", "normal");
                }
                obj.put("torchOn", isTorchOn);
            } catch (Exception ignored) {}
            return obj.toString();
        }

        @JavascriptInterface
        public boolean setPhoneVolume(String stream, int pct) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                int st = AudioManager.STREAM_MUSIC;
                if ("ring".equalsIgnoreCase(stream)) st = AudioManager.STREAM_RING;
                else if ("alarm".equalsIgnoreCase(stream)) st = AudioManager.STREAM_ALARM;
                int clamped = Math.max(0, Math.min(100, pct));
                int max = am.getStreamMaxVolume(st);
                int target = Math.round((clamped * max) / 100f);
                am.setStreamVolume(st, target, 0);
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean setPhoneRingerMode(String mode) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                int m = AudioManager.RINGER_MODE_NORMAL;
                if ("vibrate".equalsIgnoreCase(mode)) m = AudioManager.RINGER_MODE_VIBRATE;
                else if ("silent".equalsIgnoreCase(mode)) m = AudioManager.RINGER_MODE_SILENT;
                am.setRingerMode(m);
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean sendPhoneMediaKey(String key) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                int code = KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
                if ("next".equalsIgnoreCase(key)) code = KeyEvent.KEYCODE_MEDIA_NEXT;
                else if ("prev".equalsIgnoreCase(key)) code = KeyEvent.KEYCODE_MEDIA_PREVIOUS;
                else if ("pause".equalsIgnoreCase(key)) code = KeyEvent.KEYCODE_MEDIA_PAUSE;
                else if ("play".equalsIgnoreCase(key)) code = KeyEvent.KEYCODE_MEDIA_PLAY;
                am.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, code));
                am.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, code));
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean setPhoneTorch(boolean on) {
            try {
                CameraManager cm = (CameraManager) getSystemService(Context.CAMERA_SERVICE);
                if (cm == null) return false;
                String rearId = null;
                for (String id : cm.getCameraIdList()) {
                    CameraCharacteristics cc = cm.getCameraCharacteristics(id);
                    Boolean hasFlash = cc.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                    Integer facing = cc.get(CameraCharacteristics.LENS_FACING);
                    if (Boolean.TRUE.equals(hasFlash) && facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) {
                        rearId = id;
                        break;
                    }
                }
                if (rearId == null && cm.getCameraIdList().length > 0) rearId = cm.getCameraIdList()[0];
                if (rearId == null) return false;
                cm.setTorchMode(rearId, on);
                isTorchOn = on;
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface
        public void findMyPhone(String tone) {
            String t = (tone != null && !tone.isEmpty()) ? tone : "urgent";
            PlanAlarmReceiver.playCustomAlarmToneAndVibrate(MainActivity.this, "sound_vibrate", t);
            PlanAlarmReceiver.postOsNotification(MainActivity.this, "📱 Telefonu Bul (PC'den)", "Bilgisayarından telefonunu bulma çağrısı gönderildi!", 9110);
            mainHandler.post(() -> Toast.makeText(MainActivity.this, "📢 PC'den 'Telefonu Bul' çalınıyor!", Toast.LENGTH_LONG).show());
        }

        @JavascriptInterface
        public void vibratePhone(int ms) {
            try {
                int dur = Math.max(40, Math.min(2000, ms));
                Vibrator vib = null;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                    VibratorManager vm = (VibratorManager) getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                    if (vm != null) vib = vm.getDefaultVibrator();
                } else {
                    vib = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
                }
                if (vib == null || !vib.hasVibrator()) return;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    AudioAttributes attrs = new AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ALARM)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                            .build();
                    vib.vibrate(VibrationEffect.createOneShot(dur, VibrationEffect.DEFAULT_AMPLITUDE), attrs);
                } else {
                    vib.vibrate(dur);
                }
            } catch (Exception ignored) {}
        }

        @JavascriptInterface
        public boolean copyToPhoneClipboard(String text) {
            if (text == null) return false;
            mainHandler.post(() -> {
                try {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null) {
                        cm.setPrimaryClip(ClipData.newPlainText("Meleven M11", text));
                        Toast.makeText(MainActivity.this, "📋 PC'den panoya kopyalandı!", Toast.LENGTH_SHORT).show();
                    }
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean openUrlOnPhone(String rawUrl) {
            if (rawUrl == null || rawUrl.trim().isEmpty()) return false;
            String u = rawUrl.trim();
            if (!u.startsWith("http://") && !u.startsWith("https://")) u = "https://" + u;
            final String targetUrl = u;
            mainHandler.post(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(targetUrl));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        // ===== FULL CONTROL, BACKGROUND SERVICE & LIVE SCREEN BRIDGE (v13.0) =====
        @JavascriptInterface
        public boolean isAccessibilityEnabled() {
            return MelevenAccessibilityService.isRunning();
        }

        @JavascriptInterface
        public void openAccessibilitySettings() {
            mainHandler.post(() -> {
                try {
                    Intent i = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                    Toast.makeText(MainActivity.this, "Yüklü Uygulamalar → Meleven M11 Tam Kontrol'ü AÇ!", Toast.LENGTH_LONG).show();
                } catch (Exception ignored) {}
            });
        }

        @JavascriptInterface
        public boolean isScreenCaptureActive() {
            return PhoneControlService.isScreenCasting();
        }

        @JavascriptInterface
        public void requestStartScreenCapture() {
            startScreenCastPermissionPrompt();
        }

        @JavascriptInterface
        public void stopScreenCapture() {
            try {
                Intent svc = new Intent(MainActivity.this, PhoneControlService.class);
                svc.setAction(PhoneControlService.ACTION_STOP_SCREEN);
                startService(svc);
            } catch (Exception ignored) {}
        }

        @JavascriptInterface
        public boolean isBgServiceEnabled() {
            return getSharedPreferences(PREFS, MODE_PRIVATE).getBoolean(KEY_BG_ENABLED, true);
        }

        @JavascriptInterface
        public boolean isBgServiceConnected() {
            return PhoneControlService.isConnectedToPc();
        }

        @JavascriptInterface
        public String executePcCommandJson(String cmdJson) {
            return PhoneControlService.executeCommandFromUi(MainActivity.this, cmdJson);
        }

        @JavascriptInterface
        public void saveActivePcUrl(String rawUrl) {
            if (rawUrl == null || rawUrl.trim().isEmpty()) return;
            String u = rawUrl.trim();
            if (u.startsWith("file://")) return;
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, u).apply();
            ensureBackgroundServiceRunning();
        }

        @JavascriptInterface
        public void openAppDetailsSettings() {
            mainHandler.post(() -> {
                try {
                    Intent i = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                    Toast.makeText(MainActivity.this, "Sağ üst ⋮ → 'Kısıtlanmış ayarlara izin ver'e bas, sonra Erişilebilirliği aç!", Toast.LENGTH_LONG).show();
                } catch (Exception ignored) {}
            });
        }

        @JavascriptInterface
        public void openDndPolicySettings() {
            mainHandler.post(() -> {
                try {
                    Intent i = new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                    Toast.makeText(MainActivity.this, "Meleven M11'i aç → Sesli / Titreşim / Sessiz geçişi tam çalışır!", Toast.LENGTH_LONG).show();
                } catch (Exception ignored) {}
            });
        }

        @JavascriptInterface
        public void setBgServiceEnabled(boolean on) {
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putBoolean(KEY_BG_ENABLED, on).apply();
            try {
                Intent svc = new Intent(MainActivity.this, PhoneControlService.class);
                svc.setAction(on ? PhoneControlService.ACTION_START_BG : PhoneControlService.ACTION_STOP_BG);
                if (on && Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    startForegroundService(svc);
                } else {
                    startService(svc);
                }
            } catch (Exception ignored) {}
        }

        @JavascriptInterface
        public void cancelPlanAlarm(String planId) {
            cancelNativeAlarm(planId);
        }

        @JavascriptInterface
        public void resetAllNativePlanAlarms() {
            PlanAlarmReceiver.bumpResetEpoch(MainActivity.this);
        }

        @JavascriptInterface
        public void saveToGallery(String url, String fileName, String mimeType) {
            saveToGalleryAsync(url, fileName, mimeType);
        }

        @JavascriptInterface
        public void downloadLinkToGallery(String rawUrl, String mode) {
            StandaloneMediaDownloader.downloadToGallery(MainActivity.this, mainHandler, rawUrl, mode, new StandaloneMediaDownloader.Callback() {
                @Override
                public void onProgress(String msg) {
                    String safe = jsEscape(msg);
                    webView.evaluateJavascript("if(window.onAndroidDlProgress){window.onAndroidDlProgress('" + safe + "');}", null);
                }

                @Override
                public void onDone(boolean ok, String title, String fileName, String sizeText, String msg, boolean fallbackToPc) {
                    Toast.makeText(MainActivity.this, msg, ok ? Toast.LENGTH_LONG : Toast.LENGTH_SHORT).show();
                    String js = "if(window.onAndroidDlDone){window.onAndroidDlDone("
                            + (ok ? "true" : "false") + ",'"
                            + jsEscape(title) + "','"
                            + jsEscape(fileName) + "','"
                            + jsEscape(sizeText) + "','"
                            + jsEscape(msg) + "',"
                            + (fallbackToPc ? "true" : "false") + ");}";
                    webView.evaluateJavascript(js, null);
                }
            });
        }

        @JavascriptInterface
        public void checkOtaNow() {
            mainHandler.post(() -> triggerOtaCheck(true));
        }

        @JavascriptInterface
        public String getOtaVersion() {
            return OtaUpdateManager.getCurrentUiVersion(MainActivity.this, getApkVersionName() + ".0");
        }

        @JavascriptInterface
        public void installLatestApkNow() {
            mainHandler.post(() -> OtaUpdateManager.downloadAndInstallApkAsync(
                    MainActivity.this, mainHandler, pendingApkUrl, makeOtaCallback()
            ));
        }

        @JavascriptInterface
        public void openSystemNotificationSettings() {
            mainHandler.post(() -> {
                try {
                    Intent intent = new Intent();
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        intent.setAction(Settings.ACTION_APP_NOTIFICATION_SETTINGS);
                        intent.putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
                    } else {
                        intent.setAction(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
                        intent.setData(Uri.parse("package:" + getPackageName()));
                    }
                    startActivity(intent);
                } catch (Exception ignored) {
                }
            });
        }

        // ===== 7-DAY PHONE NOTIFICATION VAULT (NotificationListenerService) =====
        @JavascriptInterface
        public boolean isNotificationListenerEnabled() {
            return MelevenNotificationListener.isEnabled(MainActivity.this);
        }

        @JavascriptInterface
        public void openNotificationListenerSettings() {
            mainHandler.post(() -> {
                try {
                    Intent intent = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS);
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(intent);
                    Toast.makeText(MainActivity.this, "Meleven Plan'ı AÇ → Gelen tüm bildirimler 7 gün boyunca burada depolanır!", Toast.LENGTH_LONG).show();
                } catch (Exception ignored) {
                }
            });
        }

        @JavascriptInterface
        public String getCapturedNotificationsJson() {
            return MelevenNotificationListener.getStoredJson(MainActivity.this);
        }

        @JavascriptInterface
        public void deleteCapturedNotification(String id) {
            MelevenNotificationListener.deleteById(MainActivity.this, id);
        }

        @JavascriptInterface
        public void clearCapturedNotifications() {
            MelevenNotificationListener.clearAll(MainActivity.this);
        }

        // ===== STANDALONE MULTI-ACCOUNT LIVE IMAP EMAIL CLIENT (2-3+ ACCOUNTS SIMULTANEOUSLY!) =====
        @JavascriptInterface
        public String getEmailAccountsJson() {
            return StandaloneImapClient.getPublicAccountsJson(MainActivity.this);
        }

        @JavascriptInterface
        public String getCachedEmailsJson() {
            return StandaloneImapClient.getCachedEmailsJson(MainActivity.this);
        }

        private String safeJsonForJs(String json) {
            if (json == null || json.isEmpty()) return "{}";
            return json.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029");
        }

        @JavascriptInterface
        public void addEmailAccountAsync(String email, String password, String label, String customHost, int customPort, String color) {
            new Thread(() -> {
                String resJson = safeJsonForJs(StandaloneImapClient.addAndTestAccount(MainActivity.this, email, password, label, customHost, customPort, color));
                mainHandler.post(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript("if(window.onNativeEmailAddResult){window.onNativeEmailAddResult(" + resJson + ");}", null);
                    }
                });
            }).start();
        }

        @JavascriptInterface
        public void removeEmailAccount(String accountId) {
            StandaloneImapClient.removeAccount(MainActivity.this, accountId);
        }

        @JavascriptInterface
        public void syncAllEmailsAsync(boolean notifyNew) {
            new Thread(() -> {
                String resJson = safeJsonForJs(StandaloneImapClient.syncAllAccounts(MainActivity.this, notifyNew));
                mainHandler.post(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript("if(window.onNativeEmailsSynced){window.onNativeEmailsSynced(" + resJson + ");}", null);
                    }
                });
            }).start();
        }

        @JavascriptInterface
        public void fetchEmailBodyAsync(String accountId, String uid) {
            new Thread(() -> {
                String resJson = safeJsonForJs(StandaloneImapClient.fetchEmailBody(MainActivity.this, accountId, uid));
                mainHandler.post(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript("if(window.onNativeEmailBody){window.onNativeEmailBody(" + resJson + ");}", null);
                    }
                });
            }).start();
        }
    }
}
