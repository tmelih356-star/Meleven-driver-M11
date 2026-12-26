package com.meleven.m11;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

/**
 * Starts PhoneControlService automatically after phone reboot so PC <-> Mobile
 * stays connected even before opening the Meleven M11 app!
 */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null) return;
        String act = intent.getAction();
        if (!Intent.ACTION_BOOT_COMPLETED.equals(act) && !Intent.ACTION_MY_PACKAGE_REPLACED.equals(act)) {
            return;
        }
        SharedPreferences sp = context.getSharedPreferences("meleven_m11_prefs", Context.MODE_PRIVATE);
        boolean bgOn = sp.getBoolean("bg_service_enabled", true);
        String host = sp.getString("pc_host", "");
        if (!bgOn || host == null || host.trim().isEmpty()) return;
        try {
            Intent svc = new Intent(context, PhoneControlService.class);
            svc.setAction(PhoneControlService.ACTION_START_BG);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(svc);
            } else {
                context.startService(svc);
            }
        } catch (Exception ignored) {}
    }
}
