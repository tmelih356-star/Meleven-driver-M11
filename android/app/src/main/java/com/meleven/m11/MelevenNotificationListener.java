package com.meleven.m11;

import android.app.Notification;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.provider.Settings;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/**
 * Captures incoming Android phone notifications (WhatsApp, Instagram, SMS, Bank, Mail, etc.)
 * into a private on-device JSON vault and automatically deletes entries older than 7 days.
 */
public class MelevenNotificationListener extends NotificationListenerService {

    private static final String VAULT_FILE = "notif_vault.json";
    private static final long SEVEN_DAYS_MS = 7L * 24L * 3600L * 1000L;
    private static final int MAX_ITEMS = 400;
    private static final Object LOCK = new Object();

    public static boolean isEnabled(Context ctx) {
        try {
            String flat = Settings.Secure.getString(ctx.getContentResolver(), "enabled_notification_listeners");
            return flat != null && flat.contains(ctx.getPackageName());
        } catch (Exception ignored) {
            return false;
        }
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (sbn == null) return;
        try {
            String pkg = sbn.getPackageName();
            if (pkg == null || pkg.isEmpty() || pkg.equals(getPackageName())) return;
            if ("android".equals(pkg) || "com.android.systemui".equals(pkg)) return;

            Notification n = sbn.getNotification();
            if (n == null) return;
            int flags = n.flags;
            if ((flags & Notification.FLAG_ONGOING_EVENT) != 0) return;
            if ((flags & Notification.FLAG_GROUP_SUMMARY) != 0) return;

            Bundle ex = n.extras;
            if (ex == null) return;
            CharSequence titleCs = ex.getCharSequence(Notification.EXTRA_TITLE);
            CharSequence bigCs = ex.getCharSequence(Notification.EXTRA_BIG_TEXT);
            CharSequence textCs = ex.getCharSequence(Notification.EXTRA_TEXT);
            CharSequence subCs = ex.getCharSequence(Notification.EXTRA_SUB_TEXT);

            String title = titleCs != null ? titleCs.toString().trim() : "";
            String body = "";
            if (bigCs != null && bigCs.toString().trim().length() > 0) {
                body = bigCs.toString().trim();
            } else if (textCs != null && textCs.toString().trim().length() > 0) {
                body = textCs.toString().trim();
            } else if (subCs != null) {
                body = subCs.toString().trim();
            }
            if (title.isEmpty() && body.isEmpty()) return;

            String appName = resolveAppName(this, pkg);
            long ts = sbn.getPostTime() > 0 ? sbn.getPostTime() : System.currentTimeMillis();
            if (title.length() > 160) title = title.substring(0, 160);
            if (body.length() > 600) body = body.substring(0, 600);

            saveCaptured(this, pkg, appName, title, body, ts);
            MainActivity act = MainActivity.getForegroundActivity();
            if (act != null) {
                act.notifyCapturedNotificationsChanged();
            }
        } catch (Exception ignored) {
        }
    }

    private static String resolveAppName(Context ctx, String pkg) {
        try {
            PackageManager pm = ctx.getPackageManager();
            ApplicationInfo ai = pm.getApplicationInfo(pkg, 0);
            CharSequence lbl = pm.getApplicationLabel(ai);
            if (lbl != null && lbl.toString().trim().length() > 0) {
                return lbl.toString().trim();
            }
        } catch (Exception ignored) {
        }
        int dot = pkg.lastIndexOf('.');
        return dot >= 0 && dot < pkg.length() - 1 ? pkg.substring(dot + 1) : pkg;
    }

    private static File vaultFile(Context ctx) {
        return new File(ctx.getFilesDir(), VAULT_FILE);
    }

    private static JSONArray readPrunedUnlocked(Context ctx, boolean[] prunedFlag) {
        JSONArray out = new JSONArray();
        long cutoff = System.currentTimeMillis() - SEVEN_DAYS_MS;
        File f = vaultFile(ctx);
        if (!f.isFile()) return out;
        try (FileInputStream fis = new FileInputStream(f)) {
            byte[] buf = new byte[(int) Math.min(f.length(), 2_000_000)];
            int n = fis.read(buf);
            if (n <= 0) return out;
            JSONArray raw = new JSONArray(new String(buf, 0, n, StandardCharsets.UTF_8));
            for (int i = 0; i < raw.length(); i++) {
                JSONObject o = raw.optJSONObject(i);
                if (o == null) continue;
                long ts = o.optLong("ts", 0L);
                if (ts > 0 && ts >= cutoff) {
                    out.put(o);
                } else if (prunedFlag != null && prunedFlag.length > 0) {
                    prunedFlag[0] = true;
                }
            }
        } catch (Exception ignored) {
        }
        return out;
    }

    private static void writeUnlocked(Context ctx, JSONArray arr) {
        try (FileOutputStream fos = new FileOutputStream(vaultFile(ctx))) {
            fos.write(arr.toString().getBytes(StandardCharsets.UTF_8));
            fos.flush();
        } catch (Exception ignored) {
        }
    }

    public static void saveCaptured(Context ctx, String pkg, String appName, String title, String body, long ts) {
        synchronized (LOCK) {
            JSONArray cur = readPrunedUnlocked(ctx, null);
            // Avoid duplicate rapid reposts of identical notification within 6 seconds
            for (int i = 0; i < Math.min(6, cur.length()); i++) {
                JSONObject prev = cur.optJSONObject(i);
                if (prev == null) continue;
                if (pkg.equals(prev.optString("pkg"))
                        && title.equals(prev.optString("title"))
                        && body.equals(prev.optString("body"))
                        && Math.abs(ts - prev.optLong("ts", 0L)) < 6000L) {
                    return;
                }
            }
            JSONArray next = new JSONArray();
            try {
                JSONObject item = new JSONObject();
                item.put("id", "nv_" + ts + "_" + Math.abs((pkg + title).hashCode() % 10000));
                item.put("pkg", pkg);
                item.put("app", appName);
                item.put("title", title);
                item.put("body", body);
                item.put("ts", ts);
                item.put("expiresAt", ts + SEVEN_DAYS_MS);
                next.put(item);
            } catch (Exception ignored) {
                return;
            }
            for (int i = 0; i < cur.length() && next.length() < MAX_ITEMS; i++) {
                next.put(cur.opt(i));
            }
            writeUnlocked(ctx, next);
        }
    }

    public static String getStoredJson(Context ctx) {
        synchronized (LOCK) {
            boolean[] pruned = new boolean[]{false};
            JSONArray arr = readPrunedUnlocked(ctx, pruned);
            if (pruned[0]) {
                writeUnlocked(ctx, arr);
            }
            return arr.toString();
        }
    }

    public static void deleteById(Context ctx, String id) {
        if (id == null || id.isEmpty()) return;
        synchronized (LOCK) {
            JSONArray cur = readPrunedUnlocked(ctx, null);
            JSONArray next = new JSONArray();
            for (int i = 0; i < cur.length(); i++) {
                JSONObject o = cur.optJSONObject(i);
                if (o != null && !id.equals(o.optString("id"))) {
                    next.put(o);
                }
            }
            writeUnlocked(ctx, next);
        }
    }

    public static void clearAll(Context ctx) {
        synchronized (LOCK) {
            writeUnlocked(ctx, new JSONArray());
        }
    }
}
