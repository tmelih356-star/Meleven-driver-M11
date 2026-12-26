package com.meleven.m11;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.graphics.Path;
import android.os.Build;
import android.os.Bundle;
import android.util.DisplayMetrics;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

/**
 * Meleven M11 Full Control Accessibility Service (v13.0):
 * Allows the connected PC to perform real touch taps, swipes, navigation keys
 * (Back/Home/Recents/Notifications/Quick Settings/Lock/Screenshot/Power) and text typing
 * on the Android phone over the existing PC <-> Mobile connection.
 */
public class MelevenAccessibilityService extends AccessibilityService {

    private static volatile MelevenAccessibilityService instance;

    public static boolean isRunning() {
        return instance != null;
    }

    public static MelevenAccessibilityService getInstance() {
        return instance;
    }

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        instance = this;
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // Passive listener — we only act when PC sends a remote control command.
    }

    @Override
    public void onInterrupt() {
        // Nothing to interrupt.
    }

    @Override
    public void onDestroy() {
        if (instance == this) instance = null;
        super.onDestroy();
    }

    private int[] getScreenSize() {
        DisplayMetrics dm = new DisplayMetrics();
        try {
            WindowManager wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
            if (wm != null && wm.getDefaultDisplay() != null) {
                wm.getDefaultDisplay().getRealMetrics(dm);
                if (dm.widthPixels > 0 && dm.heightPixels > 0) {
                    return new int[]{dm.widthPixels, dm.heightPixels};
                }
            }
        } catch (Exception ignored) {}
        dm = getResources().getDisplayMetrics();
        return new int[]{Math.max(1, dm.widthPixels), Math.max(1, dm.heightPixels)};
    }

    public boolean performTap(float nx, float ny) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.N) return false;
        try {
            int[] sz = getScreenSize();
            float x = Math.max(1f, Math.min(sz[0] - 2f, nx * sz[0]));
            float y = Math.max(1f, Math.min(sz[1] - 2f, ny * sz[1]));
            Path p = new Path();
            p.moveTo(x, y);
            GestureDescription.StrokeDescription stroke = new GestureDescription.StrokeDescription(p, 0, 45);
            return dispatchGesture(new GestureDescription.Builder().addStroke(stroke).build(), null, null);
        } catch (Exception ignored) {
            return false;
        }
    }

    public boolean performSwipe(float nx1, float ny1, float nx2, float ny2, int durationMs) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.N) return false;
        try {
            int[] sz = getScreenSize();
            float x1 = Math.max(1f, Math.min(sz[0] - 2f, nx1 * sz[0]));
            float y1 = Math.max(1f, Math.min(sz[1] - 2f, ny1 * sz[1]));
            float x2 = Math.max(1f, Math.min(sz[0] - 2f, nx2 * sz[0]));
            float y2 = Math.max(1f, Math.min(sz[1] - 2f, ny2 * sz[1]));
            int dur = Math.max(60, Math.min(1500, durationMs));
            Path p = new Path();
            p.moveTo(x1, y1);
            p.lineTo(x2, y2);
            GestureDescription.StrokeDescription stroke = new GestureDescription.StrokeDescription(p, 0, dur);
            return dispatchGesture(new GestureDescription.Builder().addStroke(stroke).build(), null, null);
        } catch (Exception ignored) {
            return false;
        }
    }

    public boolean performGlobalNav(String action) {
        if (action == null) return false;
        switch (action.toLowerCase()) {
            case "back":
                return performGlobalAction(GLOBAL_ACTION_BACK);
            case "home":
                return performGlobalAction(GLOBAL_ACTION_HOME);
            case "recents":
                return performGlobalAction(GLOBAL_ACTION_RECENTS);
            case "notifications":
                return performGlobalAction(GLOBAL_ACTION_NOTIFICATIONS);
            case "quick_settings":
                return performGlobalAction(GLOBAL_ACTION_QUICK_SETTINGS);
            case "power_dialog":
                return performGlobalAction(GLOBAL_ACTION_POWER_DIALOG);
            case "lock_screen":
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    return performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN);
                }
                return false;
            case "screenshot":
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    return performGlobalAction(GLOBAL_ACTION_TAKE_SCREENSHOT);
                }
                return false;
            default:
                return false;
        }
    }

    public boolean inputTextToFocused(String text) {
        if (text == null) return false;
        try {
            AccessibilityNodeInfo root = getRootInActiveWindow();
            AccessibilityNodeInfo target = null;
            if (root != null) {
                target = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
            }
            if (target != null && target.isEditable()) {
                CharSequence cur = target.getText();
                String combined = (cur != null ? cur.toString() : "") + text;
                Bundle args = new Bundle();
                args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, combined);
                boolean ok = target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
                if (ok) return true;
            }
            // Fallback: copy to clipboard and paste into focused field
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Meleven M11", text));
            }
            if (target != null) {
                return target.performAction(AccessibilityNodeInfo.ACTION_PASTE);
            }
        } catch (Exception ignored) {}
        return false;
    }
}
