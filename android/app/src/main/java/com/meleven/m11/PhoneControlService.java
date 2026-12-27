package com.meleven.m11;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.graphics.PixelFormat;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.provider.Settings;
import android.util.DisplayMetrics;
import android.view.KeyEvent;
import android.view.WindowManager;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.text.Collator;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Meleven M11 Persistent Background Connection & Live Screen Service (v13.0):
 * - Keeps PC <-> Mobile connected even when MainActivity is closed or screen is locked!
 * - Runs native Java sync loop (POST /api/phone-ctrl/sync) so PC can control EVERYTHING
 *   on the phone 24/7 without needing the WebView open.
 * - Streams live phone screen (MediaProjection -> scaled JPEG -> POST /api/phone-ctrl/screen-frame)
 *   ONLY while PC is actively watching, saving battery when idle.
 */
public class PhoneControlService extends Service {

    public static final String ACTION_START_BG = "com.meleven.m11.ACTION_START_BG";
    public static final String ACTION_STOP_BG = "com.meleven.m11.ACTION_STOP_BG";
    public static final String ACTION_START_SCREEN = "com.meleven.m11.ACTION_START_SCREEN";
    public static final String ACTION_STOP_SCREEN = "com.meleven.m11.ACTION_STOP_SCREEN";
    public static final String EXTRA_RESULT_CODE = "result_code";
    public static final String EXTRA_RESULT_DATA = "result_data";

    private static final String PREFS = "meleven_m11_prefs";
    private static final String KEY_HOST = "pc_host";
    private static final String KEY_BG_ENABLED = "bg_service_enabled";
    private static final String CH_BG_SERVICE = "meleven_bg_conn_v13";
    private static final int NOTIF_ID = 13001;

    private static volatile boolean serviceRunning = false;
    private static volatile boolean screenCasting = false;
    private static volatile boolean torchOn = false;
    private static volatile long lastSyncOkMs = 0L;
    private static volatile PhoneControlService activeService = null;

    public static boolean isServiceRunning() { return serviceRunning; }
    public static boolean isScreenCasting() { return screenCasting; }
    public static boolean isConnectedToPc() { return serviceRunning && (System.currentTimeMillis() - lastSyncOkMs) < 9000L; }

    public static String executeCommandFromUi(Context ctx, String cmdJson) {
        try {
            JSONObject cmd = new JSONObject(cmdJson);
            PhoneControlService svc = activeService;
            if (svc != null) {
                JSONObject res = svc.executeCommandNative(cmd);
                return res != null ? res.toString() : "{}";
            }
            JSONObject res = executeCommandStateless(ctx, cmd);
            return res != null ? res.toString() : "{}";
        } catch (Exception e) {
            return "{\"ok\":false,\"message\":\"Komut hatası: " + e.getMessage() + "\"}";
        }
    }

    private final AtomicBoolean loopActive = new AtomicBoolean(false);
    private final CopyOnWriteArrayList<JSONObject> pendingResults = new CopyOnWriteArrayList<>();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private Thread syncThread;
    private Thread cmdWaitThread;
    private Thread screenThread;

    private volatile boolean appsSentOnce = false;
    private volatile boolean forceAppsNext = false;
    private volatile boolean pcWatchingScreen = false;
    private volatile long lastScreenUploadMs = 0L;
    private volatile byte[] lastJpegFrame = null;

    private MediaProjection mediaProjection;
    private VirtualDisplay virtualDisplay;
    private ImageReader imageReader;
    private int capW = 540;
    private int capH = 960;

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        activeService = this;
        ensureChannel();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent != null ? intent.getAction() : ACTION_START_BG;

        if (ACTION_STOP_BG.equals(action)) {
            stopScreenCaptureInternal();
            stopSyncLoop();
            serviceRunning = false;
            stopForeground(true);
            stopSelf();
            return START_NOT_STICKY;
        }

        if (ACTION_STOP_SCREEN.equals(action)) {
            stopScreenCaptureInternal();
            startForegroundCompat(false);
            return START_STICKY;
        }

        if (ACTION_START_SCREEN.equals(action) && intent != null) {
            int rc = intent.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED);
            Intent data = intent.getParcelableExtra(EXTRA_RESULT_DATA);
            startForegroundCompat(true);
            if (rc == Activity.RESULT_OK && data != null) {
                startScreenCaptureInternal(rc, data);
            }
            startSyncLoop();
            return START_STICKY;
        }

        // Default: ACTION_START_BG
        startForegroundCompat(screenCasting);
        serviceRunning = true;
        startSyncLoop();
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        stopScreenCaptureInternal();
        stopSyncLoop();
        serviceRunning = false;
        if (activeService == this) activeService = null;
        super.onDestroy();
    }

    private void ensureChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null) {
                NotificationChannel ch = new NotificationChannel(
                        CH_BG_SERVICE,
                        "Meleven Arka Plan Bağlantısı",
                        NotificationManager.IMPORTANCE_MIN
                );
                ch.setDescription("Uygulama kapalıyken PC ile telefon bağlantısını canlı tutar.");
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            }
        }
    }

    private void startForegroundCompat(boolean withMediaProjection) {
        ensureChannel();
        Intent openIntent = new Intent(this, MainActivity.class);
        openIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent pi = PendingIntent.getActivity(
                this, 0, openIntent,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );

        String sub = withMediaProjection
                ? "📺 Canlı ekran paylaşımı & tam kontrol aktif"
                : "🔗 PC bağlantısı arka planda aktif";

        Notification.Builder nb = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? new Notification.Builder(this, CH_BG_SERVICE)
                : new Notification.Builder(this);

        Notification notif = nb
                .setSmallIcon(R.mipmap.ic_launcher)
                .setContentTitle("Meleven driver (M11)")
                .setContentText(sub)
                .setContentIntent(pi)
                .setOngoing(true)
                .build();

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            int fgsType = ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC;
            if (withMediaProjection) {
                fgsType |= ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION;
            }
            try {
                startForeground(NOTIF_ID, notif, fgsType);
            } catch (Exception e) {
                startForeground(NOTIF_ID, notif);
            }
        } else {
            startForeground(NOTIF_ID, notif);
        }
    }

    private void startSyncLoop() {
        if (!loopActive.compareAndSet(false, true)) return;
        // 1) Lightweight telemetry heartbeat every 2.5s
        syncThread = new Thread(() -> {
            while (loopActive.get()) {
                try {
                    String host = getTargetPcBaseUrl();
                    if (host != null && !host.isEmpty()) {
                        doSingleSync(host);
                    }
                    Thread.sleep(2500);
                } catch (InterruptedException ie) {
                    break;
                } catch (Exception ignored) {
                    try { Thread.sleep(3000); } catch (InterruptedException ie2) { break; }
                }
            }
        }, "M11-BgPhoneSync");
        syncThread.setDaemon(true);
        syncThread.start();

        // 2) Instant Long-Poll command receiver (<30ms delivery for taps, swipes, volume, nav!)
        cmdWaitThread = new Thread(() -> {
            while (loopActive.get()) {
                try {
                    String host = getTargetPcBaseUrl();
                    if (host != null && !host.isEmpty()) {
                        doWaitCommandsLongPoll(host);
                    } else {
                        Thread.sleep(2000);
                    }
                } catch (InterruptedException ie) {
                    break;
                } catch (Exception ignored) {
                    try { Thread.sleep(1200); } catch (InterruptedException ie2) { break; }
                }
            }
        }, "M11-InstantCmdWait");
        cmdWaitThread.setDaemon(true);
        cmdWaitThread.start();
    }

    private void stopSyncLoop() {
        loopActive.set(false);
        if (syncThread != null) {
            syncThread.interrupt();
            syncThread = null;
        }
        if (cmdWaitThread != null) {
            cmdWaitThread.interrupt();
            cmdWaitThread = null;
        }
    }

    private void doWaitCommandsLongPoll(String baseUrl) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(baseUrl + "/api/phone-ctrl/wait-cmd");
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(22000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("Connection", "keep-alive");
            try (OutputStream os = conn.getOutputStream()) {
                os.write("{}".getBytes(StandardCharsets.UTF_8));
            }
            int code = conn.getResponseCode();
            if (code >= 200 && code < 300) {
                lastSyncOkMs = System.currentTimeMillis();
                String respStr = readStream(conn.getInputStream());
                JSONObject resp = new JSONObject(respStr);
                pcWatchingScreen = resp.optBoolean("screenWatching", pcWatchingScreen);
                JSONArray cmds = resp.optJSONArray("commands");
                if (cmds != null && cmds.length() > 0) {
                    for (int i = 0; i < cmds.length(); i++) {
                        JSONObject cmd = cmds.optJSONObject(i);
                        if (cmd != null) {
                            JSONObject r = executeCommandNative(cmd);
                            if (r != null) pendingResults.add(r);
                        }
                    }
                    if (loopActive.get()) doResultFlush(baseUrl);
                }
            }
        } catch (Exception ignored) {
            try { Thread.sleep(1000); } catch (InterruptedException ignored2) {}
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private String getTargetPcBaseUrl() {
        SharedPreferences sp = getSharedPreferences(PREFS, MODE_PRIVATE);
        String h = sp.getString(KEY_HOST, "");
        if (h == null) return "";
        h = h.trim();
        if (h.isEmpty()) return "";
        if (h.startsWith("http://") || h.startsWith("https://")) {
            if (h.endsWith("/")) h = h.substring(0, h.length() - 1);
            return h;
        }
        // Strip any trailing path
        int slash = h.indexOf('/');
        if (slash >= 0) h = h.substring(0, slash).trim();
        if (h.isEmpty()) return "";
        // CRITICAL FIX: LAN IPs are stored without port (e.g. 10.37.163.30) -> append :47110!
        if (!h.contains(":")) {
            h = h + ":47110";
        }
        return "http://" + h;
    }

    private void doSingleSync(String baseUrl) {
        HttpURLConnection conn = null;
        try {
            JSONObject body = new JSONObject();
            body.put("telemetry", collectTelemetryJson());
            if (!appsSentOnce || forceAppsNext) {
                JSONArray apps = collectInstalledAppsJson();
                if (apps.length() > 0) {
                    body.put("apps", apps);
                    appsSentOnce = true;
                    forceAppsNext = false;
                }
            }
            if (!pendingResults.isEmpty()) {
                JSONArray resArr = new JSONArray();
                List<JSONObject> snap = new ArrayList<>(pendingResults);
                pendingResults.removeAll(snap);
                for (JSONObject o : snap) resArr.put(o);
                body.put("results", resArr);
            }

            URL url = new URL(baseUrl + "/api/phone-ctrl/sync");
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(3500);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("User-Agent", "MelevenM11APK/13.0 (Android Background Service)");
            byte[] outBytes = body.toString().getBytes(StandardCharsets.UTF_8);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(outBytes);
            }

            int code = conn.getResponseCode();
            if (code >= 200 && code < 300) {
                lastSyncOkMs = System.currentTimeMillis();
                String respStr = readStream(conn.getInputStream());
                JSONObject resp = new JSONObject(respStr);
                pcWatchingScreen = resp.optBoolean("screenWatching", false);
                JSONArray cmds = resp.optJSONArray("commands");
                if (cmds != null && cmds.length() > 0) {
                    for (int i = 0; i < cmds.length(); i++) {
                        JSONObject cmd = cmds.optJSONObject(i);
                        if (cmd != null) {
                            JSONObject r = executeCommandNative(cmd);
                            if (r != null) pendingResults.add(r);
                        }
                    }
                    // Immediately push back fresh telemetry + results!
                    if (loopActive.get()) {
                        doResultFlush(baseUrl);
                    }
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void doResultFlush(String baseUrl) {
        if (pendingResults.isEmpty()) return;
        HttpURLConnection conn = null;
        try {
            JSONObject body = new JSONObject();
            body.put("telemetry", collectTelemetryJson());
            JSONArray resArr = new JSONArray();
            List<JSONObject> snap = new ArrayList<>(pendingResults);
            pendingResults.removeAll(snap);
            for (JSONObject o : snap) resArr.put(o);
            body.put("results", resArr);
            URL url = new URL(baseUrl + "/api/phone-ctrl/sync");
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(2500);
            conn.setReadTimeout(2500);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("User-Agent", "MelevenM11APK/13.0 (Android Background Service)");
            try (OutputStream os = conn.getOutputStream()) {
                os.write(body.toString().getBytes(StandardCharsets.UTF_8));
            }
            conn.getResponseCode();
        } catch (Exception ignored) {
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private JSONObject collectTelemetryJson() {
        JSONObject obj = new JSONObject();
        try {
            String mfg = Build.MANUFACTURER != null ? Build.MANUFACTURER.trim() : "";
            String mdl = Build.MODEL != null ? Build.MODEL.trim() : "Android";
            String devName = (!mfg.isEmpty() && !mdl.toLowerCase(Locale.ROOT).startsWith(mfg.toLowerCase(Locale.ROOT)))
                    ? (Character.toUpperCase(mfg.charAt(0)) + mfg.substring(1) + " " + mdl)
                    : mdl;
            obj.put("deviceName", devName);
            obj.put("androidVersion", "Android " + (Build.VERSION.RELEASE != null ? Build.VERSION.RELEASE : ""));
            obj.put("apkVersion", "14.0");
            obj.put("bgService", true);
            obj.put("accessibilityOn", MelevenAccessibilityService.isRunning());
            obj.put("screenActive", screenCasting);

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

            int brightPct = -1;
            try {
                int rawB = Settings.System.getInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, -1);
                if (rawB >= 0) brightPct = Math.round((rawB * 100f) / 255f);
            } catch (Exception ignored) {}
            obj.put("brightness", brightPct);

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
            }
            obj.put("torchOn", torchOn);
        } catch (Exception ignored) {}
        return obj;
    }

    private JSONArray collectInstalledAppsJson() {
        JSONArray arr = new JSONArray();
        try {
            PackageManager pm = getPackageManager();
            Intent mainIntent = new Intent(Intent.ACTION_MAIN, null);
            mainIntent.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> list = pm.queryIntentActivities(mainIntent, 0);
            List<JSONObject> items = new ArrayList<>();
            String selfPkg = getPackageName();
            HashSet<String> seen = new HashSet<>();
            for (ResolveInfo ri : list) {
                if (ri == null || ri.activityInfo == null) continue;
                String pkg = ri.activityInfo.packageName;
                if (pkg == null || pkg.equals(selfPkg) || seen.contains(pkg)) continue;
                seen.add(pkg);
                CharSequence lblCs = ri.loadLabel(pm);
                String lbl = lblCs != null ? lblCs.toString().trim() : pkg;
                JSONObject o = new JSONObject();
                o.put("pkg", pkg);
                o.put("name", lbl);
                items.add(o);
            }
            final Collator trCol = Collator.getInstance(new Locale("tr", "TR"));
            Collections.sort(items, (a, b) -> trCol.compare(a.optString("name", ""), b.optString("name", "")));
            for (JSONObject o : items) arr.put(o);
        } catch (Exception ignored) {}
        return arr;
    }

    private JSONObject makeRes(String id, String act, boolean ok, String msg) {
        JSONObject r = new JSONObject();
        try {
            r.put("id", id);
            r.put("action", act);
            r.put("ok", ok);
            r.put("message", msg);
        } catch (Exception ignored) {}
        return r;
    }

    private JSONObject executeCommandNative(JSONObject cmd) {
        String id = cmd.optString("id", "");
        String act = cmd.optString("action", "");
        if ("sync_apps".equals(act)) {
            forceAppsNext = true;
            return makeRes(id, act, true, "📱 Uygulama listesi yenileniyor...");
        }
        if ("stop_screen".equals(act)) {
            stopScreenCaptureInternal();
            startForegroundCompat(false);
            return makeRes(id, act, true, "📺 Canlı ekran paylaşımı durduruldu");
        }
        return executeCommandStateless(this, cmd);
    }

    private static JSONObject makeResStatic(String id, String act, boolean ok, String msg) {
        JSONObject r = new JSONObject();
        try {
            r.put("id", id);
            r.put("action", act);
            r.put("ok", ok);
            r.put("message", msg);
        } catch (Exception ignored) {}
        return r;
    }

    private static JSONObject executeCommandStateless(Context ctx, JSONObject cmd) {
        Handler uiHandler = new Handler(Looper.getMainLooper());
        String id = cmd.optString("id", "");
        String act = cmd.optString("action", "");
        JSONObject p = cmd.optJSONObject("payload");
        if (p == null) p = new JSONObject();

        try {
            switch (act) {
                case "set_volume": {
                    String stream = p.optString("stream", "media");
                    int pct = Math.max(0, Math.min(100, p.optInt("level", 50)));
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    if (am == null) return makeResStatic(id, act, false, "Ses yöneticisi yok");
                    int st = AudioManager.STREAM_MUSIC;
                    if ("ring".equalsIgnoreCase(stream)) st = AudioManager.STREAM_RING;
                    else if ("alarm".equalsIgnoreCase(stream)) st = AudioManager.STREAM_ALARM;
                    int max = Math.max(1, am.getStreamMaxVolume(st));
                    try {
                        am.setStreamVolume(st, Math.round((pct * max) / 100f), AudioManager.FLAG_SHOW_UI);
                    } catch (SecurityException se) {
                        am.setStreamVolume(st, Math.round((pct * max) / 100f), 0);
                    }
                    return makeResStatic(id, act, true, "🔊 " + stream + " sesi %" + pct);
                }
                case "set_ringer": {
                    String mode = p.optString("mode", "normal").toLowerCase(Locale.ROOT);
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
                    if (am == null) return makeResStatic(id, act, false, "Ses yöneticisi yok");

                    boolean hasDndAccess = Build.VERSION.SDK_INT < Build.VERSION_CODES.M
                            || (nm != null && nm.isNotificationPolicyAccessGranted());

                    int targetMode = AudioManager.RINGER_MODE_NORMAL;
                    if ("vibrate".equals(mode)) targetMode = AudioManager.RINGER_MODE_VIBRATE;
                    else if ("silent".equals(mode)) targetMode = AudioManager.RINGER_MODE_SILENT;

                    try {
                        // On Samsung/Android, leaving SILENT requires clearing DND interruption filter first!
                        if (hasDndAccess && nm != null && Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                            if (targetMode != AudioManager.RINGER_MODE_SILENT) {
                                nm.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_ALL);
                            }
                        }
                        am.setRingerMode(targetMode);
                        if (targetMode == AudioManager.RINGER_MODE_NORMAL) {
                            int curRing = am.getStreamVolume(AudioManager.STREAM_RING);
                            int maxRing = Math.max(1, am.getStreamMaxVolume(AudioManager.STREAM_RING));
                            if (curRing == 0) {
                                am.setStreamVolume(AudioManager.STREAM_RING, Math.max(1, Math.round(maxRing * 0.6f)), AudioManager.FLAG_SHOW_UI);
                            }
                        }
                        return makeResStatic(id, act, true, "🔔 Zil modu: " + mode);
                    } catch (SecurityException se) {
                        if (!hasDndAccess && Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                            uiHandler.post(() -> {
                                try {
                                    Intent i = new Intent(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS);
                                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                                    ctx.startActivity(i);
                                    Toast.makeText(ctx, "Sesli/Titreşim/Sessiz geçişi için Meleven M11'e 'Rahatsız Etme Erişimi' ver!", Toast.LENGTH_LONG).show();
                                } catch (Exception ignored) {}
                            });
                            return makeResStatic(id, act, false, "Sessizden çıkmak için telefonda 'Rahatsız Etme Erişimi' iznini aç!");
                        }
                        return makeResStatic(id, act, false, "Zil modu değiştirilemedi: " + se.getMessage());
                    }
                }
                case "set_brightness": {
                    int pct = Math.max(5, Math.min(100, p.optInt("level", 60)));
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !Settings.System.canWrite(ctx)) {
                        uiHandler.post(() -> {
                            try {
                                Intent i = new Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.parse("package:" + ctx.getPackageName()));
                                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                                ctx.startActivity(i);
                                Toast.makeText(ctx, "Parlaklık kontrolü için 'Sistem ayarlarını değiştir' iznini aç!", Toast.LENGTH_LONG).show();
                            } catch (Exception ignored) {}
                        });
                        return makeResStatic(id, act, false, "Parlaklık izni gerekiyor — telefonda izin ekranı açıldı");
                    }
                    int val = Math.round((pct * 255f) / 100f);
                    Settings.System.putInt(ctx.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS_MODE, Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
                    Settings.System.putInt(ctx.getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, val);
                    return makeResStatic(id, act, true, "☀️ Parlaklık %" + pct);
                }
                case "media_key": {
                    String key = p.optString("key", "play_pause");
                    AudioManager am = (AudioManager) ctx.getSystemService(Context.AUDIO_SERVICE);
                    if (am == null) return makeResStatic(id, act, false, "Ses yöneticisi yok");
                    int code = KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
                    if ("next".equalsIgnoreCase(key)) code = KeyEvent.KEYCODE_MEDIA_NEXT;
                    else if ("prev".equalsIgnoreCase(key)) code = KeyEvent.KEYCODE_MEDIA_PREVIOUS;
                    am.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, code));
                    am.dispatchMediaKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, code));
                    return makeResStatic(id, act, true, "🎵 Medya: " + key);
                }
                case "toggle_torch": {
                    boolean on = p.optBoolean("on", !torchOn);
                    CameraManager cm = (CameraManager) ctx.getSystemService(Context.CAMERA_SERVICE);
                    if (cm == null) return makeResStatic(id, act, false, "Kamera yok");
                    String rearId = null;
                    for (String cid : cm.getCameraIdList()) {
                        CameraCharacteristics cc = cm.getCameraCharacteristics(cid);
                        Boolean hasFlash = cc.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                        Integer facing = cc.get(CameraCharacteristics.LENS_FACING);
                        if (Boolean.TRUE.equals(hasFlash) && facing != null && facing == CameraCharacteristics.LENS_FACING_BACK) {
                            rearId = cid;
                            break;
                        }
                    }
                    if (rearId == null && cm.getCameraIdList().length > 0) rearId = cm.getCameraIdList()[0];
                    if (rearId == null) return makeResStatic(id, act, false, "Flaş bulunamadı");
                    cm.setTorchMode(rearId, on);
                    torchOn = on;
                    return makeResStatic(id, act, true, on ? "🔦 Fener AÇILDI" : "🔦 Fener KAPATILDI");
                }
                case "find_phone": {
                    String tone = p.optString("tone", "urgent");
                    PlanAlarmReceiver.playCustomAlarmToneAndVibrate(ctx, "sound_vibrate", tone);
                    PlanAlarmReceiver.postOsNotification(ctx, "📱 Telefonu Bul (PC'den)", "Bilgisayarından telefonunu bulma çağrısı gönderildi!", 9110);
                    return makeResStatic(id, act, true, "📢 Telefon çaldırıldı!");
                }
                case "vibrate": {
                    int ms = Math.max(40, Math.min(2000, p.optInt("ms", 350)));
                    Vibrator vib = null;
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                        VibratorManager vm = (VibratorManager) ctx.getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                        if (vm != null) vib = vm.getDefaultVibrator();
                    } else {
                        vib = (Vibrator) ctx.getSystemService(Context.VIBRATOR_SERVICE);
                    }
                    if (vib != null && vib.hasVibrator()) {
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                            AudioAttributes attrs = new AudioAttributes.Builder()
                                    .setUsage(AudioAttributes.USAGE_ALARM)
                                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                                    .build();
                            vib.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE), attrs);
                        } else {
                            vib.vibrate(ms);
                        }
                    }
                    return makeResStatic(id, act, true, "📳 Telefon titretildi");
                }
                case "notify": {
                    String rawTitle = p.optString("title", "").trim();
                    String body = p.optString("body", "").trim();
                    // Show the actual sent message directly at the top instead of generic "Meleven" / "PC'den Mesaj"!
                    String notifTitle = (!rawTitle.isEmpty() && !rawTitle.equals("🖥️ PC'den Mesaj")) ? rawTitle : (body.isEmpty() ? "Bildirim" : body);
                    String notifBody = (!rawTitle.isEmpty() && !rawTitle.equals("🖥️ PC'den Mesaj")) ? body : "";
                    PlanAlarmReceiver.postOsNotification(ctx, notifTitle, notifBody, (int) ((System.currentTimeMillis() / 1000) % 100000));
                    return makeResStatic(id, act, true, "🔔 Bildirim gönderildi: " + notifTitle);
                }
                case "copy_clipboard": {
                    final String text = p.optString("text", "");
                    uiHandler.post(() -> {
                        try {
                            ClipboardManager cm = (ClipboardManager) ctx.getSystemService(Context.CLIPBOARD_SERVICE);
                            if (cm != null) {
                                cm.setPrimaryClip(ClipData.newPlainText("Meleven M11", text));
                                Toast.makeText(ctx, "📋 PC'den panoya kopyalandı!", Toast.LENGTH_SHORT).show();
                            }
                        } catch (Exception ignored) {}
                    });
                    return makeResStatic(id, act, true, "📋 Telefon panosuna kopyalandı");
                }
                case "open_url": {
                    String raw = p.optString("url", "").trim();
                    if (raw.isEmpty()) return makeResStatic(id, act, false, "URL boş");
                    final String u = (raw.startsWith("http://") || raw.startsWith("https://")) ? raw : ("https://" + raw);
                    uiHandler.post(() -> {
                        try {
                            Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(u));
                            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            ctx.startActivity(i);
                        } catch (Exception ignored) {}
                    });
                    return makeResStatic(id, act, true, "🌐 Telefonda açıldı: " + u);
                }
                case "launch_app": {
                    String pkg = p.optString("pkg", "");
                    String name = p.optString("name", pkg);
                    Intent launch = ctx.getPackageManager().getLaunchIntentForPackage(pkg);
                    if (launch == null) return makeResStatic(id, act, false, "Uygulama bulunamadı: " + name);
                    launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(launch);
                    return makeResStatic(id, act, true, "🚀 Açıldı: " + name);
                }
                case "touch_tap": {
                    MelevenAccessibilityService acc = MelevenAccessibilityService.getInstance();
                    if (acc == null) return makeResStatic(id, act, false, "Tam Kontrol için telefonda Ayarlar → Erişilebilirlik iznini aç!");
                    float nx = (float) p.optDouble("nx", 0.5);
                    float ny = (float) p.optDouble("ny", 0.5);
                    boolean ok = acc.performTap(nx, ny);
                    return makeResStatic(id, act, ok, ok ? "👆 Ekrana dokunuldu" : "Dokunma başarısız");
                }
                case "touch_swipe": {
                    MelevenAccessibilityService acc = MelevenAccessibilityService.getInstance();
                    if (acc == null) return makeResStatic(id, act, false, "Tam Kontrol için telefonda Ayarlar → Erişilebilirlik iznini aç!");
                    float nx1 = (float) p.optDouble("nx1", 0.5);
                    float ny1 = (float) p.optDouble("ny1", 0.7);
                    float nx2 = (float) p.optDouble("nx2", 0.5);
                    float ny2 = (float) p.optDouble("ny2", 0.3);
                    int dur = p.optInt("duration", 260);
                    boolean ok = acc.performSwipe(nx1, ny1, nx2, ny2, dur);
                    return makeResStatic(id, act, ok, ok ? "👆 Ekran kaydırıldı" : "Kaydırma başarısız");
                }
                case "nav_action": {
                    MelevenAccessibilityService acc = MelevenAccessibilityService.getInstance();
                    if (acc == null) return makeResStatic(id, act, false, "Tam Kontrol için telefonda Ayarlar → Erişilebilirlik iznini aç!");
                    String nav = p.optString("nav", "home");
                    boolean ok = acc.performGlobalNav(nav);
                    return makeResStatic(id, act, ok, ok ? ("🎮 Tuş: " + nav) : ("Yapılamadı: " + nav));
                }
                case "input_text": {
                    MelevenAccessibilityService acc = MelevenAccessibilityService.getInstance();
                    if (acc == null) return makeResStatic(id, act, false, "Tam Kontrol için telefonda Ayarlar → Erişilebilirlik iznini aç!");
                    String txt = p.optString("text", "");
                    boolean ok = acc.inputTextToFocused(txt);
                    return makeResStatic(id, act, ok, ok ? "⌨️ Telefona yazıldı" : "Odaklı metin kutusu bulunamadı (panoya kopyalandı)");
                }
                case "request_screen_start": {
                    MainActivity fg = MainActivity.getForegroundActivity();
                    if (fg != null) {
                        fg.triggerScreenCastFromPc();
                        return makeResStatic(id, act, true, "📺 Telefonda Canlı Ekran onay penceresi açıldı!");
                    }
                    // App is in background/closed: Android 10-15 blocks silent startActivity from Service,
                    // so post a high-priority heads-up notification that opens the consent dialog on tap!
                    postScreenCastRequestNotification(ctx);
                    return makeResStatic(id, act, true, "📺 Telefona 'Canlı Ekranı Onayla' bildirimi gönderildi — telefonda dokunup onayla!");
                }
                default:
                    return makeResStatic(id, act, false, "Bilinmeyen komut: " + act);
            }
        } catch (Exception e) {
            return makeResStatic(id, act, false, "Hata: " + e.getMessage());
        }
    }

    private static void postScreenCastRequestNotification(Context ctx) {
        try {
            NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm == null) return;
            String chId = "meleven_screen_req_v13";
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                NotificationChannel ch = new NotificationChannel(chId, "Canlı Ekran İsteği", NotificationManager.IMPORTANCE_HIGH);
                ch.enableVibration(true);
                nm.createNotificationChannel(ch);
            }
            Intent intent = new Intent(ctx, MainActivity.class);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            intent.putExtra("trigger_screen_cast", true);
            PendingIntent pi = PendingIntent.getActivity(ctx, 13009, intent, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

            Notification.Builder nb = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                    ? new Notification.Builder(ctx, chId)
                    : new Notification.Builder(ctx);
            Notification n = nb
                    .setSmallIcon(R.mipmap.ic_launcher)
                    .setContentTitle("📺 PC Canlı Ekran İstedi")
                    .setContentText("Telefon ekranını PC'de görmek için dokun ve onayla")
                    .setAutoCancel(true)
                    .setContentIntent(pi)
                    .build();
            nm.notify(13009, n);
        } catch (Exception ignored) {}
    }

    // ===== LIVE PHONE SCREEN CAPTURE (MediaProjection -> Scaled JPEG -> PC) =====
    private void startScreenCaptureInternal(int resultCode, Intent data) {
        stopScreenCaptureInternal();
        try {
            MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
            if (mpm == null) return;
            mediaProjection = mpm.getMediaProjection(resultCode, data);
            if (mediaProjection == null) return;

            DisplayMetrics dm = new DisplayMetrics();
            WindowManager wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
            if (wm != null && wm.getDefaultDisplay() != null) {
                wm.getDefaultDisplay().getRealMetrics(dm);
            } else {
                dm = getResources().getDisplayMetrics();
            }
            int realW = Math.max(360, dm.widthPixels);
            int realH = Math.max(640, dm.heightPixels);
            float scale = Math.min(1.0f, 440f / (float) realW);
            capW = Math.max(240, Math.round(realW * scale) & ~1);
            capH = Math.max(400, Math.round(realH * scale) & ~1);
            int dpi = Math.max(100, Math.round(dm.densityDpi * scale));

            imageReader = ImageReader.newInstance(capW, capH, PixelFormat.RGBA_8888, 2);
            mediaProjection.registerCallback(new MediaProjection.Callback() {
                @Override
                public void onStop() {
                    stopScreenCaptureInternal();
                }
            }, mainHandler);

            virtualDisplay = mediaProjection.createVirtualDisplay(
                    "MelevenLiveScreen",
                    capW, capH, dpi,
                    DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                    imageReader.getSurface(),
                    null, null
            );

            screenCasting = true;
            pcWatchingScreen = true;
            lastJpegFrame = null;
            screenThread = new Thread(this::screenStreamLoop, "M11-LiveScreen");
            screenThread.setDaemon(true);
            screenThread.start();
            pendingResults.add(makeRes("screen", "start_screen", true, "📺 Tüm telefon ekranı PC'ye aktarılıyor!"));
            mainHandler.post(() -> Toast.makeText(this, "📺 Tüm telefon ekranı PC'ye aktarılıyor!", Toast.LENGTH_SHORT).show());
        } catch (Exception e) {
            final String err = e.getMessage() != null ? e.getMessage() : e.getClass().getSimpleName();
            pendingResults.add(makeRes("screen", "start_screen", false, "Canlı ekran hatası: " + err));
            mainHandler.post(() -> Toast.makeText(this, "Canlı ekran hatası: " + err, Toast.LENGTH_LONG).show());
            stopScreenCaptureInternal();
        }
    }

    private void screenStreamLoop() {
        while (screenCasting && imageReader != null) {
            try {
                if (!pcWatchingScreen) {
                    Thread.sleep(300);
                    continue;
                }
                long now = System.currentTimeMillis();
                if (now - lastScreenUploadMs < 45) {
                    Thread.sleep(15);
                    continue;
                }
                Image img = null;
                try {
                    img = imageReader.acquireLatestImage();
                } catch (Exception ignored) {}

                byte[] jpegBytes = null;
                if (img != null) {
                    try {
                        Image.Plane[] planes = img.getPlanes();
                        if (planes != null && planes.length > 0) {
                            ByteBuffer buf = planes[0].getBuffer();
                            int pixelStride = planes[0].getPixelStride();
                            int rowStride = planes[0].getRowStride();
                            int rowPadding = rowStride - pixelStride * capW;
                            Bitmap fullBmp = Bitmap.createBitmap(capW + rowPadding / pixelStride, capH, Bitmap.Config.ARGB_8888);
                            fullBmp.copyPixelsFromBuffer(buf);
                            Bitmap cropped = (rowPadding == 0) ? fullBmp : Bitmap.createBitmap(fullBmp, 0, 0, capW, capH);
                            ByteArrayOutputStream bos = new ByteArrayOutputStream(24576);
                            cropped.compress(Bitmap.CompressFormat.JPEG, 50, bos);
                            jpegBytes = bos.toByteArray();
                            if (cropped != fullBmp) cropped.recycle();
                            fullBmp.recycle();
                            if (jpegBytes != null && jpegBytes.length > 0) {
                                lastJpegFrame = jpegBytes;
                            }
                        }
                    } finally {
                        img.close();
                    }
                } else if (lastJpegFrame != null && (now - lastScreenUploadMs) > 900) {
                    jpegBytes = lastJpegFrame;
                } else {
                    Thread.sleep(20);
                    continue;
                }

                if (jpegBytes != null && jpegBytes.length > 0) {
                    String host = getTargetPcBaseUrl();
                    if (!host.isEmpty()) {
                        uploadScreenFrame(host, jpegBytes);
                        lastScreenUploadMs = System.currentTimeMillis();
                    }
                }
            } catch (InterruptedException ie) {
                break;
            } catch (Exception ignored) {
                try { Thread.sleep(250); } catch (InterruptedException ie2) { break; }
            }
        }
    }

    private void uploadScreenFrame(String baseUrl, byte[] jpeg) {
        HttpURLConnection conn = null;
        try {
            URL url = new URL(baseUrl + "/api/phone-ctrl/screen-frame");
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(1500);
            conn.setReadTimeout(2000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "image/jpeg");
            conn.setRequestProperty("Connection", "keep-alive");
            conn.setRequestProperty("X-Screen-W", String.valueOf(capW));
            conn.setRequestProperty("X-Screen-H", String.valueOf(capH));
            try (OutputStream os = conn.getOutputStream()) {
                os.write(jpeg);
            }
            if (conn.getResponseCode() == 200) {
                String respStr = readStream(conn.getInputStream());
                JSONObject resp = new JSONObject(respStr);
                pcWatchingScreen = resp.optBoolean("screenWatching", true);
                JSONArray cmds = resp.optJSONArray("commands");
                if (cmds != null && cmds.length() > 0) {
                    for (int i = 0; i < cmds.length(); i++) {
                        JSONObject cmd = cmds.optJSONObject(i);
                        if (cmd != null) {
                            JSONObject r = executeCommandNative(cmd);
                            if (r != null) pendingResults.add(r);
                        }
                    }
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void stopScreenCaptureInternal() {
        screenCasting = false;
        if (screenThread != null) {
            screenThread.interrupt();
            screenThread = null;
        }
        try { if (virtualDisplay != null) virtualDisplay.release(); } catch (Exception ignored) {}
        virtualDisplay = null;
        try { if (imageReader != null) imageReader.close(); } catch (Exception ignored) {}
        imageReader = null;
        try { if (mediaProjection != null) mediaProjection.stop(); } catch (Exception ignored) {}
        mediaProjection = null;
    }

    private static String readStream(InputStream is) {
        if (is == null) return "{}";
        try (BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = br.readLine()) != null) sb.append(line);
            return sb.toString();
        } catch (Exception e) {
            return "{}";
        }
    }
}
