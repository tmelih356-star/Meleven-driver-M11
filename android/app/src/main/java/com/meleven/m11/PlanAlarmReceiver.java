package com.meleven.m11;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;

import java.util.Calendar;

/**
 * Fires genuine Android OS heads-up status bar notifications for scheduled Daily Planner items
 * even when the Meleven M11 app is closed or backgrounded.
 */
public class PlanAlarmReceiver extends BroadcastReceiver {

    public static final String CHANNEL_ID = "meleven_planner";
    public static final String EXTRA_PLAN_ID = "plan_id";
    public static final String EXTRA_TITLE = "plan_title";
    public static final String EXTRA_TIME = "plan_time";
    public static final String EXTRA_IS_DAILY = "is_daily";

    public static void ensureChannel(Context ctx) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null) {
                NotificationChannel ch = new NotificationChannel(
                        CHANNEL_ID,
                        "Planlayıcı & Hatırlatıcılar",
                        NotificationManager.IMPORTANCE_HIGH
                );
                ch.setDescription("Günlük plan ve hatırlatma bildirimleri");
                ch.enableVibration(true);
                ch.setShowBadge(true);
                nm.createNotificationChannel(ch);
            }
        }
    }

    public static void postOsNotification(Context ctx, String title, String body, int notifId) {
        ensureChannel(ctx);
        if (Build.VERSION.SDK_INT >= 33) {
            if (ctx.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                return;
            }
        }
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;

        Intent openIntent = new Intent(ctx, MainActivity.class);
        openIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            piFlags |= PendingIntent.FLAG_IMMUTABLE;
        }
        PendingIntent contentPi = PendingIntent.getActivity(ctx, notifId, openIntent, piFlags);

        Notification.Builder nb;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            nb = new Notification.Builder(ctx, CHANNEL_ID);
        } else {
            nb = new Notification.Builder(ctx);
            nb.setPriority(Notification.PRIORITY_HIGH);
            nb.setDefaults(Notification.DEFAULT_ALL);
        }
        nb.setSmallIcon(R.mipmap.ic_launcher)
          .setContentTitle(title)
          .setContentText(body)
          .setAutoCancel(true)
          .setContentIntent(contentPi);

        nm.notify(notifId, nb.build());
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null) return;
        String planId = intent.getStringExtra(EXTRA_PLAN_ID);
        String title = intent.getStringExtra(EXTRA_TITLE);
        String timeStr = intent.getStringExtra(EXTRA_TIME);
        boolean isDaily = intent.getBooleanExtra(EXTRA_IS_DAILY, false);

        int notifId = planId != null ? Math.abs(planId.hashCode()) % 100000 + 500 : (int) (System.currentTimeMillis() % 100000);
        String head = "📅 Plan Vakti" + (timeStr != null && !timeStr.isEmpty() ? " (" + timeStr + ")" : "");
        String body = (title != null && !title.isEmpty()) ? title : "Planlanan hatırlatman geldi!";
        postOsNotification(context, head, body, notifId);

        // If daily repeating plan, schedule next day's alarm automatically
        if (isDaily && planId != null && timeStr != null && timeStr.contains(":")) {
            try {
                String[] hm = timeStr.split(":");
                int h = Integer.parseInt(hm[0].trim());
                int m = Integer.parseInt(hm[1].trim());
                Calendar cal = Calendar.getInstance();
                cal.add(Calendar.DAY_OF_YEAR, 1);
                cal.set(Calendar.HOUR_OF_DAY, h);
                cal.set(Calendar.MINUTE, m);
                cal.set(Calendar.SECOND, 0);
                cal.set(Calendar.MILLISECOND, 0);

                AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
                if (am != null) {
                    int flags = PendingIntent.FLAG_UPDATE_CURRENT;
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) flags |= PendingIntent.FLAG_IMMUTABLE;
                    PendingIntent pi = PendingIntent.getBroadcast(context, Math.abs(planId.hashCode()), intent, flags);
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                        am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, cal.getTimeInMillis(), pi);
                    } else {
                        am.set(AlarmManager.RTC_WAKEUP, cal.getTimeInMillis(), pi);
                    }
                }
            } catch (Exception ignored) {
            }
        }
    }
}
