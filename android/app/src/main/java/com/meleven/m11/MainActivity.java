package com.meleven.m11;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.DownloadManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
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
import java.util.Collections;
import java.util.Enumeration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Meleven driver (M11) v6.4 — Offline-First Native Android Companion App
 * - Launches IMMEDIATELY into the standalone offline mobile UI (Cep + Baglan) with ZERO blocking connection screen!
 * - Silently probes saved PC IP in the background when Auto-Connect is ON; seamlessly switches to live PC server if reachable.
 * - If PC is offline or unreachable, stays cleanly in standalone offline mobile mode without any error overlay.
 * - Supports Android intent:// URIs (Galaxy Wearable, Tokart, Istanbulkart) & native DownloadManager saves.
 */
public class MainActivity extends Activity {

    private static final String PREFS = "meleven_m11_prefs";
    private static final String KEY_HOST = "pc_host";
    private static final String KEY_AUTO_CONN = "auto_connect";
    private static final int DEFAULT_PORT = 47110;
    private static final String OFFLINE_URL = "file:///android_asset/mobile.html";

    private WebView webView;
    private String activeHost = "";
    private long lastBackPressMs = 0L;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicBoolean scanning = new AtomicBoolean(false);

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        FrameLayout rootLayout = new FrameLayout(this);
        rootLayout.setBackgroundColor(Color.parseColor("#050806"));
        setContentView(rootLayout);

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#050806"));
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
        ws.setUserAgentString(ws.getUserAgentString() + " MelevenM11APK/6.4");

        webView.addJavascriptInterface(new AndroidBridge(), "M11Android");
        webView.setWebChromeClient(new WebChromeClient());

        // Native DownloadManager hook so downloaded videos/audio/images save straight to Downloads/Gallery!
        webView.setDownloadListener((url, userAgent, contentDisposition, mimetype, contentLength) -> {
            try {
                DownloadManager.Request req = new DownloadManager.Request(Uri.parse(url));
                String fileName = URLUtil.guessFileName(url, contentDisposition, mimetype);
                req.setMimeType(mimetype);
                req.setTitle(fileName);
                req.setDescription("Meleven driver (M11) indiriliyor...");
                req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
                req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName);
                DownloadManager dm = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
                if (dm != null) {
                    dm.enqueue(req);
                    Toast.makeText(MainActivity.this, "İndirilenlere kaydediliyor: " + fileName, Toast.LENGTH_SHORT).show();
                }
            } catch (Exception e) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (Exception ignored) {
                }
            }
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
                if (host != null && !activeHost.isEmpty() && activeHost.contains(host)) {
                    return false;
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

        // Always start immediately in the clean standalone offline mobile UI (NEVER show a blocking error screen!)
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        activeHost = sp.getString(KEY_HOST, "").trim();
        boolean autoConn = sp.getBoolean(KEY_AUTO_CONN, true);

        loadOfflineStandalone();

        // Quietly check saved PC host in background if Auto-Connect is ON
        if (autoConn && !activeHost.isEmpty()) {
            probeAndSwitchToPc(activeHost, true);
        }
    }

    private void loadOfflineStandalone() {
        webView.loadUrl(OFFLINE_URL);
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

    private void probeAndSwitchToPc(String rawHost, boolean silent) {
        String clean = normalizeHostOnly(rawHost);
        if (clean.isEmpty()) {
            if (!silent) notifyJsStatus(false, "PC IP adresini yaz veya Wi-Fi Bul'a bas!");
            return;
        }
        new Thread(() -> {
            HttpURLConnection conn = null;
            boolean ok = false;
            try {
                URL u = new URL(normalizeVersionUrl(clean));
                conn = (HttpURLConnection) u.openConnection();
                conn.setConnectTimeout(1200);
                conn.setReadTimeout(1200);
                conn.setRequestMethod("GET");
                ok = (conn.getResponseCode() == 200);
            } catch (Exception ignored) {
            } finally {
                if (conn != null) conn.disconnect();
            }
            if (ok) {
                activeHost = clean;
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, clean).apply();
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
                HttpURLConnection conn = null;
                try {
                    URL u = new URL("http://" + ip + ":" + DEFAULT_PORT + "/api/version");
                    conn = (HttpURLConnection) u.openConnection();
                    conn.setConnectTimeout(420);
                    conn.setReadTimeout(420);
                    conn.setRequestMethod("GET");
                    if (conn.getResponseCode() == 200) {
                        if (found.compareAndSet(false, true)) {
                            activeHost = ip;
                            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, ip).apply();
                            mainHandler.post(() -> {
                                scanning.set(false);
                                Toast.makeText(MainActivity.this, "Meleven PC bulundu: " + ip, Toast.LENGTH_SHORT).show();
                                webView.clearCache(true);
                                webView.loadUrl(normalizeMobileUrl(ip));
                            });
                        }
                    }
                } catch (Exception ignored) {
                } finally {
                    if (conn != null) conn.disconnect();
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
    }
}
