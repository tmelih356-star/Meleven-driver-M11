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
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.VibrationEffect;
import android.os.Vibrator;

import java.util.Calendar;

/**
 * Fires genuine Android OS heads-up status bar notifications with exact Sound / Vibration modes
 * (sound_vibrate, vibrate, sound, silent) and multi-day / weekday repeating support.
 */
public class PlanAlarmReceiver extends BroadcastReceiver {

    public static final String CH_SOUND_VIB = "meleven_plan_sv";
    public static final String CH_VIB_ONLY = "meleven_plan_v";
    public static final String CH_SOUND_ONLY = "meleven_plan_s";
    public static final String CH_SILENT = "meleven_plan_q";

    public static final String EXTRA_PLAN_ID = "plan_id";
    public static final String EXTRA_SLOT_KEY = "slot_key";
    public static final String EXTRA_TITLE = "plan_title";
    public static final String EXTRA_TIME = "plan_time";
    public static final String EXTRA_ALERT_STYLE = "alert_style";
    public static final String EXTRA_REPEAT_DAYS = "repeat_days"; // 0=none, 1=daily, 7=weekly

    private static final long[] VIB_PATTERN = new long[]{0, 320, 150, 320};

    public static void ensureChannel(Context ctx) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm == null) return;
            Uri snd = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
            AudioAttributes aa = new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_NOTIFICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build();

            NotificationChannel cSv = new NotificationChannel(CH_SOUND_VIB, "Planlayıcı (Ses + Titreşim)", NotificationManager.IMPORTANCE_HIGH);
            cSv.setDescription("Sesli ve titreşimli plan bildirimleri");
            cSv.setSound(snd, aa);
            cSv.enableVibration(true);
            cSv.setVibrationPattern(VIB_PATTERN);
            nm.createNotificationChannel(cSv);

            NotificationChannel cV = new NotificationChannel(CH_VIB_ONLY, "Planlayıcı (Sadece Titreşim)", NotificationManager.IMPORTANCE_HIGH);
            cV.setDescription("Sadece titreşimli plan bildirimleri");
            cV.setSound(null, null);
            cV.enableVibration(true);
            cV.setVibrationPattern(VIB_PATTERN);
            nm.createNotificationChannel(cV);

            NotificationChannel cS = new NotificationChannel(CH_SOUND_ONLY, "Planlayıcı (Sadece Ses)", NotificationManager.IMPORTANCE_HIGH);
            cS.setDescription("Sadece sesli plan bildirimleri");
            cS.setSound(snd, aa);
            cS.enableVibration(false);
            nm.createNotificationChannel(cS);

            NotificationChannel cQ = new NotificationChannel(CH_SILENT, "Planlayıcı (Sessiz)", NotificationManager.IMPORTANCE_LOW);
            cQ.setDescription("Sessiz plan bildirimleri");
            cQ.setSound(null, null);
            cQ.enableVibration(false);
            nm.createNotificationChannel(cQ);
        }
    }

    public static void postOsNotification(Context ctx, String title, String body, int notifId) {
        postOsNotification(ctx, title, body, notifId, "sound_vibrate");
    }

    public static void postOsNotification(Context ctx, String title, String body, int notifId, String alertStyle) {
        ensureChannel(ctx);
        if (Build.VERSION.SDK_INT >= 33) {
            if (ctx.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                return;
            }
        }
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;

        String style = alertStyle != null ? alertStyle : "sound_vibrate";
        String chId = CH_SOUND_VIB;
        if ("vibrate".equals(style)) chId = CH_VIB_ONLY;
        else if ("sound".equals(style)) chId = CH_SOUND_ONLY;
        else if ("silent".equals(style)) chId = CH_SILENT;

        Intent openIntent = new Intent(ctx, MainActivity.class);
        openIntent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) piFlags |= PendingIntent.FLAG_IMMUTABLE;
        PendingIntent contentPi = PendingIntent.getActivity(ctx, notifId, openIntent, piFlags);

        Notification.Builder nb;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            nb = new Notification.Builder(ctx, chId);
        } else {
            nb = new Notification.Builder(ctx);
            nb.setPriority("silent".equals(style) ? Notification.PRIORITY_LOW : Notification.PRIORITY_HIGH);
            if ("sound_vibrate".equals(style)) nb.setDefaults(Notification.DEFAULT_ALL);
            else if ("sound".equals(style)) nb.setDefaults(Notification.DEFAULT_SOUND);
            else if ("vibrate".equals(style)) nb.setVibrate(VIB_PATTERN);
        }
        nb.setSmallIcon(R.mipmap.ic_launcher)
          .setContentTitle(title)
          .setContentText(body)
          .setAutoCancel(true)
          .setContentIntent(contentPi);

        nm.notify(notifId, nb.build());

        if ("sound_vibrate".equals(style) || "vibrate".equals(style)) {
            try {
                Vibrator vib = (Vibrator) ctx.getSystemService(Context.VIBRATOR_SERVICE);
                if (vib != null && vib.hasVibrator()) {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        vib.vibrate(VibrationEffect.createWaveform(VIB_PATTERN, -1));
                    } else {
                        vib.vibrate(VIB_PATTERN, -1);
                    }
                }
            } catch (Exception ignored) {
            }
        }
    }

    public static void scheduleExactClock(Context ctx, AlarmManager am, long triggerAtMs, PendingIntent alarmPi) {
        if (am == null || alarmPi == null) return;
        try {
            boolean canExact = (Build.VERSION.SDK_INT < 31) || am.canScheduleExactAlarms();
            if (canExact && Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                Intent showIntent = new Intent(ctx, MainActivity.class);
                int showFlags = PendingIntent.FLAG_UPDATE_CURRENT;
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) showFlags |= PendingIntent.FLAG_IMMUTABLE;
                PendingIntent showPi = PendingIntent.getActivity(ctx, 9001, showIntent, showFlags);
                am.setAlarmClock(new AlarmManager.AlarmClockInfo(triggerAtMs, showPi), alarmPi);
                return;
            }
            if (canExact && Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMs, alarmPi);
                return;
            }
        } catch (SecurityException ignored) {
        } catch (Exception ignored) {
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAtMs, alarmPi);
        } else {
            am.set(AlarmManager.RTC_WAKEUP, triggerAtMs, alarmPi);
        }
    }

    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null) return;
        String slotKey = intent.getStringExtra(EXTRA_SLOT_KEY);
        if (slotKey == null) slotKey = intent.getStringExtra(EXTRA_PLAN_ID);
        String title = intent.getStringExtra(EXTRA_TITLE);
        String timeStr = intent.getStringExtra(EXTRA_TIME);
        String alertStyle = intent.getStringExtra(EXTRA_ALERT_STYLE);
        int repeatDays = intent.getIntExtra(EXTRA_REPEAT_DAYS, 0);

        int notifId = slotKey != null ? Math.abs(slotKey.hashCode()) % 100000 + 500 : (int) (System.currentTimeMillis() % 100000);
        String head = "📅 Plan Vakti" + (timeStr != null && !timeStr.isEmpty() ? " (" + timeStr + ")" : "");
        String body = (title != null && !title.isEmpty()) ? title : "Planlanan hatırlatman geldi!";
        postOsNotification(context, head, body, notifId, alertStyle != null ? alertStyle : "sound_vibrate");

        if (repeatDays > 0 && slotKey != null && timeStr != null && timeStr.contains(":")) {
            try {
                String[] hm = timeStr.split(":");
                int h = Integer.parseInt(hm[0].trim());
                int m = Integer.parseInt(hm[1].trim());
                Calendar cal = Calendar.getInstance();
                cal.add(Calendar.DAY_OF_YEAR, repeatDays);
                cal.set(Calendar.HOUR_OF_DAY, h);
                cal.set(Calendar.MINUTE, m);
                cal.set(Calendar.SECOND, 0);
                cal.set(Calendar.MILLISECOND, 0);

                AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
                if (am != null) {
                    int flags = PendingIntent.FLAG_UPDATE_CURRENT;
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) flags |= PendingIntent.FLAG_IMMUTABLE;
                    PendingIntent pi = PendingIntent.getBroadcast(context, Math.abs(slotKey.hashCode()), intent, flags);
                    scheduleExactClock(context, am, cal.getTimeInMillis(), pi);
                }
            } catch (Exception ignored) {
            }
        }
    }
}
