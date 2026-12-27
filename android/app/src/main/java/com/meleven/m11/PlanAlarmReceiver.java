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
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.media.Ringtone;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;

import java.util.Calendar;

/**
 * Fires genuine Android OS heads-up status bar notifications with selectable custom Sound Tones
 * (meleven, crystal, urgent, soft, classic) & reliable USAGE_ALARM AudioTrack + Vibrator delivery.
 */
public class PlanAlarmReceiver extends BroadcastReceiver {

    public static final String CH_ALERT_HEADSUP = "meleven_plan_headsup_v11";
    public static final String CH_SILENT = "meleven_plan_q";

    public static final String EXTRA_PLAN_ID = "plan_id";
    public static final String EXTRA_SLOT_KEY = "slot_key";
    public static final String EXTRA_TITLE = "plan_title";
    public static final String EXTRA_TIME = "plan_time";
    public static final String EXTRA_ALERT_STYLE = "alert_style";
    public static final String EXTRA_SOUND_TONE = "sound_tone";
    public static final String EXTRA_REPEAT_DAYS = "repeat_days"; // 0=none, 1=daily, 7=weekly
    public static final String EXTRA_EPOCH = "plan_epoch";

    private static final String PREFS_CANCEL = "meleven_cancelled_plans_v14";
    private static final String KEY_CANCEL_IDS = "cancelled_ids";
    private static final String KEY_RESET_EPOCH = "reset_epoch_ms";

    public static void markPlanCancelled(Context ctx, String planId) {
        if (ctx == null || planId == null || planId.isEmpty()) return;
        android.content.SharedPreferences sp = ctx.getSharedPreferences(PREFS_CANCEL, Context.MODE_PRIVATE);
        java.util.HashSet<String> set = new java.util.HashSet<>(sp.getStringSet(KEY_CANCEL_IDS, new java.util.HashSet<>()));
        set.add(planId);
        sp.edit().putStringSet(KEY_CANCEL_IDS, set).apply();
    }

    public static void markPlanActive(Context ctx, String planId) {
        if (ctx == null || planId == null || planId.isEmpty()) return;
        android.content.SharedPreferences sp = ctx.getSharedPreferences(PREFS_CANCEL, Context.MODE_PRIVATE);
        java.util.HashSet<String> set = new java.util.HashSet<>(sp.getStringSet(KEY_CANCEL_IDS, new java.util.HashSet<>()));
        if (set.remove(planId)) {
            sp.edit().putStringSet(KEY_CANCEL_IDS, set).apply();
        }
    }

    public static long bumpResetEpoch(Context ctx) {
        long now = System.currentTimeMillis();
        if (ctx != null) {
            ctx.getSharedPreferences(PREFS_CANCEL, Context.MODE_PRIVATE)
                    .edit()
                    .putLong(KEY_RESET_EPOCH, now)
                    .putStringSet(KEY_CANCEL_IDS, new java.util.HashSet<>())
                    .apply();
        }
        return now;
    }

    public static long getResetEpoch(Context ctx) {
        if (ctx == null) return 0L;
        return ctx.getSharedPreferences(PREFS_CANCEL, Context.MODE_PRIVATE).getLong(KEY_RESET_EPOCH, 0L);
    }

    private static final long[] VIB_PATTERN = new long[]{0, 380, 150, 380, 150, 480};

    public static void ensureChannel(Context ctx) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm == null) return;

            // High-importance heads-up banner channel (sound & vibration are driven directly via USAGE_ALARM
            // so user-selected custom tones & vibration ALWAYS work regardless of stale OS channel sound cache!)
            NotificationChannel cHead = new NotificationChannel(
                    CH_ALERT_HEADSUP,
                    "Planlayıcı Hatırlatmaları (Özel Ses & Titreşim)",
                    NotificationManager.IMPORTANCE_HIGH
            );
            cHead.setDescription("Plan ve not hatırlatma bildirimleri");
            cHead.setSound(null, null);
            cHead.enableVibration(false);
            nm.createNotificationChannel(cHead);

            NotificationChannel cQ = new NotificationChannel(CH_SILENT, "Planlayıcı (Sessiz)", NotificationManager.IMPORTANCE_LOW);
            cQ.setDescription("Sessiz plan bildirimleri");
            cQ.setSound(null, null);
            cQ.enableVibration(false);
            nm.createNotificationChannel(cQ);
        }
    }

    public static void postOsNotification(Context ctx, String title, String body, int notifId) {
        postOsNotification(ctx, title, body, notifId, "sound_vibrate", "meleven");
    }

    public static void postOsNotification(Context ctx, String title, String body, int notifId, String alertStyle) {
        postOsNotification(ctx, title, body, notifId, alertStyle, "meleven");
    }

    public static void postOsNotification(Context ctx, String title, String body, int notifId, String alertStyle, String soundTone) {
        ensureChannel(ctx);
        String style = alertStyle != null ? alertStyle : "sound_vibrate";
        String tone = (soundTone != null && !soundTone.isEmpty()) ? soundTone : "meleven";

        // Always fire custom audio & vibration even if notification permission was toggled
        playCustomAlarmToneAndVibrate(ctx, style, tone);

        if (Build.VERSION.SDK_INT >= 33) {
            if (ctx.checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                return;
            }
        }
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;

        String chId = "silent".equals(style) ? CH_SILENT : CH_ALERT_HEADSUP;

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
        }
        nb.setSmallIcon(R.mipmap.ic_launcher)
          .setContentTitle(title)
          .setContentText(body)
          .setTicker(body != null && !body.isEmpty() ? body : title)
          .setAutoCancel(true)
          .setCategory(Notification.CATEGORY_ALARM)
          .setContentIntent(contentPi);

        nm.notify(notifId, nb.build());
    }

    public static void playCustomAlarmToneAndVibrate(Context ctx, String alertStyle, String soundTone) {
        final String style = alertStyle != null ? alertStyle : "sound_vibrate";
        final String tone = (soundTone != null && !soundTone.isEmpty()) ? soundTone : "meleven";
        final boolean wantSound = "sound_vibrate".equals(style) || "sound".equals(style);
        final boolean wantVib = "sound_vibrate".equals(style) || "vibrate".equals(style);

        if (wantVib) {
            triggerStrongVibration(ctx);
        }
        if (wantSound) {
            new Thread(() -> playSynthesizedOrSystemTone(ctx, tone)).start();
        }
    }

    private static void triggerStrongVibration(Context ctx) {
        try {
            Vibrator vib = null;
            if (Build.VERSION.SDK_INT >= 31) {
                VibratorManager vm = (VibratorManager) ctx.getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                if (vm != null) vib = vm.getDefaultVibrator();
            }
            if (vib == null) {
                vib = (Vibrator) ctx.getSystemService(Context.VIBRATOR_SERVICE);
            }
            if (vib != null && vib.hasVibrator()) {
                AudioAttributes alarmAttr = new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build();
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    vib.vibrate(VibrationEffect.createWaveform(VIB_PATTERN, -1), alarmAttr);
                } else {
                    vib.vibrate(VIB_PATTERN, -1, alarmAttr);
                }
            }
        } catch (Exception ignored) {
        }
    }

    private static void playSynthesizedOrSystemTone(Context ctx, String tone) {
        if ("classic".equalsIgnoreCase(tone)) {
            try {
                Uri uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
                if (uri == null) uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);
                if (uri != null) {
                    Ringtone rt = RingtoneManager.getRingtone(ctx, uri);
                    if (rt != null) {
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                            rt.setAudioAttributes(new AudioAttributes.Builder()
                                    .setUsage(AudioAttributes.USAGE_ALARM)
                                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                                    .build());
                        }
                        rt.play();
                        Thread.sleep(2400);
                        if (rt.isPlaying()) rt.stop();
                        return;
                    }
                }
            } catch (Exception ignored) {
            }
        }

        // Musical note sequences: {freqHz, durationMs, gapMs}
        int[][] seq;
        if ("crystal".equalsIgnoreCase(tone)) {
            seq = new int[][]{
                    {880, 140, 30}, {1109, 140, 30}, {1319, 160, 40}, {1760, 320, 120},
                    {880, 140, 30}, {1109, 140, 30}, {1319, 160, 40}, {1760, 360, 40}
            };
        } else if ("urgent".equalsIgnoreCase(tone)) {
            seq = new int[][]{
                    {960, 170, 30}, {720, 170, 40}, {960, 170, 30}, {720, 170, 90},
                    {1046, 180, 30}, {784, 180, 40}, {1046, 220, 30}
            };
        } else if ("soft".equalsIgnoreCase(tone)) {
            seq = new int[][]{
                    {440, 240, 50}, {554, 240, 50}, {659, 380, 140},
                    {440, 240, 50}, {554, 240, 50}, {659, 420, 40}
            };
        } else {
            // "meleven" signature emerald digital chord
            seq = new int[][]{
                    {587, 130, 25}, {784, 130, 25}, {1047, 250, 110},
                    {587, 130, 25}, {784, 130, 25}, {1175, 320, 40}
            };
        }

        final int sampleRate = 22050;
        int totalMs = 0;
        for (int[] n : seq) totalMs += n[1] + n[2];
        int totalSamples = (sampleRate * totalMs) / 1000;
        short[] pcm = new short[Math.max(1024, totalSamples)];
        int pos = 0;

        for (int[] n : seq) {
            int freq = n[0];
            int durSamples = (sampleRate * n[1]) / 1000;
            int gapSamples = (sampleRate * n[2]) / 1000;
            int attack = Math.max(1, Math.min(durSamples / 5, (sampleRate * 15) / 1000));
            for (int i = 0; i < durSamples && pos < pcm.length; i++) {
                double t = (double) i / sampleRate;
                double env;
                if (i < attack) {
                    env = (double) i / attack;
                } else {
                    double rem = 1.0 - ((double) (i - attack) / Math.max(1, durSamples - attack));
                    env = Math.pow(Math.max(0.0, rem), 0.75);
                }
                double wave = Math.sin(2.0 * Math.PI * freq * t) + 0.25 * Math.sin(4.0 * Math.PI * freq * t);
                int val = (int) (wave * env * 18500);
                if (val > 32767) val = 32767;
                if (val < -32768) val = -32768;
                pcm[pos++] = (short) val;
            }
            pos = Math.min(pcm.length, pos + gapSamples);
        }

        AudioTrack track = null;
        try {
            AudioAttributes attrs = new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build();
            AudioFormat fmt = new AudioFormat.Builder()
                    .setSampleRate(sampleRate)
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build();
            track = new AudioTrack(attrs, fmt, pcm.length * 2, AudioTrack.MODE_STATIC, 0);
            track.write(pcm, 0, pcm.length);
            track.play();
            Thread.sleep(totalMs + 150L);
        } catch (Exception ignored) {
        } finally {
            if (track != null) {
                try { track.stop(); } catch (Exception ignored) {}
                try { track.release(); } catch (Exception ignored) {}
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
        String planId = intent.getStringExtra(EXTRA_PLAN_ID);
        long alarmEpoch = intent.getLongExtra(EXTRA_EPOCH, 0L);
        long resetEpoch = getResetEpoch(context);
        if (resetEpoch > 0L && alarmEpoch < resetEpoch) {
            return; // Old pre-reset alarm -> silently ignore forever!
        }
        if (planId != null && !planId.isEmpty()) {
            java.util.Set<String> cancelled = context.getSharedPreferences(PREFS_CANCEL, Context.MODE_PRIVATE)
                    .getStringSet(KEY_CANCEL_IDS, null);
            if (cancelled != null && cancelled.contains(planId)) {
                return; // Deleted plan -> NEVER fire again!
            }
        }
        String slotKey = intent.getStringExtra(EXTRA_SLOT_KEY);
        if (slotKey == null) slotKey = planId;
        String title = intent.getStringExtra(EXTRA_TITLE);
        String timeStr = intent.getStringExtra(EXTRA_TIME);
        String alertStyle = intent.getStringExtra(EXTRA_ALERT_STYLE);
        String soundTone = intent.getStringExtra(EXTRA_SOUND_TONE);
        int repeatDays = intent.getIntExtra(EXTRA_REPEAT_DAYS, 0);

        int notifId = slotKey != null ? Math.abs(slotKey.hashCode()) % 100000 + 500 : (int) (System.currentTimeMillis() % 100000);
        String head = "📅 Plan Vakti" + (timeStr != null && !timeStr.isEmpty() ? " (" + timeStr + ")" : "");
        String body = (title != null && !title.isEmpty()) ? title : "Planlanan hatırlatman geldi!";
        postOsNotification(
                context,
                head,
                body,
                notifId,
                alertStyle != null ? alertStyle : "sound_vibrate",
                soundTone != null ? soundTone : "meleven"
        );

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
