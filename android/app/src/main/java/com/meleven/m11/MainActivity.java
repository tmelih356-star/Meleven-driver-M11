package com.meleven.m11;

import android.annotation.SuppressLint;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AppCompatActivity;

import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.net.URL;
import java.util.Collections;
import java.util.Enumeration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Meleven driver (M11) — Native Android Live-Shell Companion App
 * - Fullscreen obsidian-black & emerald-green experience with Crescent M11 launcher icon
 * - 1-Tap Automatic LAN Discovery (scans Wi-Fi subnet for Meleven driver PC on port 47110)
 * - Loads live mobile UI from PC with zero stale cache (PC updates appear instantly without reinstalling APK!)
 * - Opens YouTube / external links cleanly in native phone apps
 */
public class MainActivity extends AppCompatActivity {

    private static final String PREFS = "meleven_m11_prefs";
    private static final String KEY_HOST = "pc_host";
    private static final int DEFAULT_PORT = 47110;

    private FrameLayout rootLayout;
    private WebView webView;
    private LinearLayout setupOverlay;
    private EditText ipInput;
    private TextView setupStatus;
    private Button btnAutoScan;
    private Button btnConnect;
    private String activeHost = "";
    private long lastBackPressMs = 0L;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final AtomicBoolean scanning = new AtomicBoolean(false);

    @SuppressLint({"SetJavaScriptEnabled", "AddJavascriptInterface"})
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        rootLayout = new FrameLayout(this);
        rootLayout.setBackgroundColor(Color.parseColor("#050806"));
        setContentView(rootLayout);

        // 1) Fullscreen Live WebView
        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#050806"));
        WebSettings ws = webView.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        ws.setDatabaseEnabled(true);
        ws.setCacheMode(WebSettings.LOAD_NO_CACHE);
        ws.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        ws.setMediaPlaybackRequiresUserGesture(false);
        ws.setUserAgentString(ws.getUserAgentString() + " MelevenM11APK/5.9");

        webView.addJavascriptInterface(new AndroidBridge(), "M11Android");
        webView.setWebChromeClient(new WebChromeClient());
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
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
            public void onPageFinished(WebView view, String url) {
                super.onPageFinished(view, url);
                if (url != null && url.contains("/mobile")) {
                    setupOverlay.setVisibility(View.GONE);
                    webView.setVisibility(View.VISIBLE);
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request.isForMainFrame()) {
                    mainHandler.post(() -> showSetup("Bilgisayara ulaşılamadı (" + activeHost + "). PC'nin açık ve aynı Wi-Fi ağında olduğundan emin ol."));
                }
            }
        });

        rootLayout.addView(webView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // 2) Obsidian & Emerald Setup / Reconnect Overlay
        buildSetupOverlay();
        rootLayout.addView(setupOverlay, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        String saved = sp.getString(KEY_HOST, "").trim();
        if (!saved.isEmpty()) {
            ipInput.setText(saved);
            connectToHost(saved);
        } else {
            showSetup("Aynı Wi-Fi ağındaki bilgisayarını otomatik bul veya PC IP adresini yaz:");
            startAutoScan();
        }
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private GradientDrawable roundedBg(int fill, int stroke, int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(radiusDp));
        if (stroke != 0) d.setStroke(dp(1), stroke);
        return d;
    }

    private void buildSetupOverlay() {
        setupOverlay = new LinearLayout(this);
        setupOverlay.setOrientation(LinearLayout.VERTICAL);
        setupOverlay.setGravity(Gravity.CENTER);
        setupOverlay.setBackgroundColor(Color.parseColor("#050806"));
        setupOverlay.setPadding(dp(24), dp(32), dp(24), dp(32));

        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setGravity(Gravity.CENTER_HORIZONTAL);
        card.setBackground(roundedBg(Color.parseColor("#0B130F"), Color.parseColor("#2200E664"), 20));
        card.setPadding(dp(22), dp(26), dp(22), dp(24));

        ImageView logo = new ImageView(this);
        logo.setImageResource(R.mipmap.ic_launcher);
        LinearLayout.LayoutParams lpLogo = new LinearLayout.LayoutParams(dp(76), dp(76));
        lpLogo.bottomMargin = dp(14);
        card.addView(logo, lpLogo);

        TextView title = new TextView(this);
        title.setText("Meleven driver (M11)");
        title.setTextColor(Color.parseColor("#00E664"));
        title.setTextSize(20);
        title.setTypeface(null, Typeface.BOLD);
        card.addView(title);

        setupStatus = new TextView(this);
        setupStatus.setTextColor(Color.parseColor("#9CB3A6"));
        setupStatus.setTextSize(13);
        setupStatus.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams lpStat = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lpStat.topMargin = dp(8);
        lpStat.bottomMargin = dp(18);
        card.addView(setupStatus, lpStat);

        btnAutoScan = new Button(this);
        btnAutoScan.setText("PC'yi Wi-Fi'da Otomatik Bul");
        btnAutoScan.setAllCaps(false);
        btnAutoScan.setTextColor(Color.parseColor("#04140A"));
        btnAutoScan.setTextSize(14);
        btnAutoScan.setTypeface(null, Typeface.BOLD);
        btnAutoScan.setBackground(roundedBg(Color.parseColor("#00E664"), 0, 12));
        btnAutoScan.setOnClickListener(v -> startAutoScan());
        LinearLayout.LayoutParams lpBtn1 = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(48));
        lpBtn1.bottomMargin = dp(14);
        card.addView(btnAutoScan, lpBtn1);

        ipInput = new EditText(this);
        ipInput.setHint("Örn: 192.168.1.35");
        ipInput.setHintTextColor(Color.parseColor("#5B7366"));
        ipInput.setTextColor(Color.parseColor("#F3F8F5"));
        ipInput.setTextSize(15);
        ipInput.setGravity(Gravity.CENTER);
        ipInput.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        ipInput.setBackground(roundedBg(Color.parseColor("#060B08"), Color.parseColor("#21382B"), 12));
        ipInput.setPadding(dp(12), dp(12), dp(12), dp(12));
        LinearLayout.LayoutParams lpInp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(48));
        lpInp.bottomMargin = dp(10);
        card.addView(ipInput, lpInp);

        btnConnect = new Button(this);
        btnConnect.setText("Bağlan");
        btnConnect.setAllCaps(false);
        btnConnect.setTextColor(Color.parseColor("#00E664"));
        btnConnect.setTextSize(14);
        btnConnect.setTypeface(null, Typeface.BOLD);
        btnConnect.setBackground(roundedBg(Color.parseColor("#112119"), Color.parseColor("#00E664"), 12));
        btnConnect.setOnClickListener(v -> {
            String raw = ipInput.getText().toString().trim();
            if (raw.isEmpty()) {
                Toast.makeText(this, "PC IP adresini yaz veya Otomatik Bul'a bas", Toast.LENGTH_SHORT).show();
                return;
            }
            connectToHost(raw);
        });
        card.addView(btnConnect, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(46)));

        setupOverlay.addView(card, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
    }

    private String normalizeMobileUrl(String raw) {
        String s = raw.trim();
        if (s.startsWith("http://") || s.startsWith("https://")) {
            if (!s.contains("/mobile")) {
                return s.endsWith("/") ? s + "mobile" : s + "/mobile";
            }
            return s;
        }
        if (s.contains(":")) {
            return "http://" + s + "/mobile";
        }
        return "http://" + s + ":" + DEFAULT_PORT + "/mobile";
    }

    private void connectToHost(String rawHost) {
        activeHost = rawHost.trim();
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString(KEY_HOST, activeHost).apply();
        String targetUrl = normalizeMobileUrl(activeHost);
        setupStatus.setText("Bağlanılıyor: " + activeHost + "...");
        webView.clearCache(true);
        webView.loadUrl(targetUrl);
    }

    private void showSetup(String msg) {
        setupStatus.setText(msg);
        webView.setVisibility(View.GONE);
        setupOverlay.setVisibility(View.VISIBLE);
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

    private void startAutoScan() {
        if (!scanning.compareAndSet(false, true)) return;
        String prefix = detectLocalSubnetPrefix();
        setupStatus.setText("Wi-Fi ağı taranıyor (" + prefix + "x)...");
        btnAutoScan.setEnabled(false);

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
                            mainHandler.post(() -> {
                                scanning.set(false);
                                btnAutoScan.setEnabled(true);
                                ipInput.setText(ip);
                                Toast.makeText(MainActivity.this, "Meleven PC bulundu: " + ip, Toast.LENGTH_SHORT).show();
                                connectToHost(ip);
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
                pool.awaitTermination(5, java.util.concurrent.TimeUnit.SECONDS);
            } catch (InterruptedException ignored) {
            }
            if (!found.get()) {
                mainHandler.post(() -> {
                    scanning.set(false);
                    btnAutoScan.setEnabled(true);
                    setupStatus.setText("PC otomatik bulunamadı. PC'de Meleven driver açık mı? IP adresini elle de yazabilirsin:");
                });
            }
        }).start();
    }

    @Override
    public void onBackPressed() {
        if (setupOverlay.getVisibility() == View.GONE && webView.canGoBack()) {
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
        public void openServerSettings() {
            mainHandler.post(() -> showSetup("Bağlı PC IP adresini değiştir veya Wi-Fi'da yeniden tara:"));
        }
    }
}
