package com.meleven.m11;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.graphics.Path;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/**
 * Meleven M11 Full Control Accessibility Service (v13.2):
 * Runs ALL gesture dispatches, global navigation actions, and text inputs on the Android Main Thread
 * so they work reliably across the ENTIRE phone (Home screen, WhatsApp, Instagram, Settings, all apps — not just M11!).
 */
public class MelevenAccessibilityService extends AccessibilityService {

    private static volatile MelevenAccessibilityService instance;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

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
        // Passive — only acts on remote commands from PC.
    }

    @Override
    public void onInterrupt() {
    }

    @Override
    public void onDestroy() {
        if (instance == this) instance = null;
        super.onDestroy();
    }

    private boolean runOnUiSync(java.util.concurrent.Callable<Boolean> task) {
        if (Looper.myLooper() == Looper.getMainLooper()) {
            try { return Boolean.TRUE.equals(task.call()); } catch (Exception e) { return false; }
        }
        final AtomicBoolean result = new AtomicBoolean(false);
        final CountDownLatch latch = new CountDownLatch(1);
        mainHandler.post(() -> {
            try {
                result.set(Boolean.TRUE.equals(task.call()));
            } catch (Exception ignored) {
                result.set(false);
            } finally {
                latch.countDown();
            }
        });
        try {
            latch.await(1500, TimeUnit.MILLISECONDS);
        } catch (InterruptedException ignored) {}
        return result.get();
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
        return runOnUiSync(() -> {
            int[] sz = getScreenSize();
            float x = Math.max(2f, Math.min(sz[0] - 2f, nx * sz[0]));
            float y = Math.max(2f, Math.min(sz[1] - 2f, ny * sz[1]));
            Path p = new Path();
            p.moveTo(x, y);
            GestureDescription.StrokeDescription stroke = new GestureDescription.StrokeDescription(p, 0, 50);
            return dispatchGesture(new GestureDescription.Builder().addStroke(stroke).build(), null, null);
        });
    }

    public boolean performSwipe(float nx1, float ny1, float nx2, float ny2, int durationMs) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.N) return false;
        return runOnUiSync(() -> {
            int[] sz = getScreenSize();
            float x1 = Math.max(2f, Math.min(sz[0] - 2f, nx1 * sz[0]));
            float y1 = Math.max(2f, Math.min(sz[1] - 2f, ny1 * sz[1]));
            float x2 = Math.max(2f, Math.min(sz[0] - 2f, nx2 * sz[0]));
            float y2 = Math.max(2f, Math.min(sz[1] - 2f, ny2 * sz[1]));
            int dur = Math.max(80, Math.min(1500, durationMs));
            Path p = new Path();
            p.moveTo(x1, y1);
            p.lineTo(x2, y2);
            GestureDescription.StrokeDescription stroke = new GestureDescription.StrokeDescription(p, 0, dur);
            return dispatchGesture(new GestureDescription.Builder().addStroke(stroke).build(), null, null);
        });
    }

    public boolean performGlobalNav(String action) {
        if (action == null) return false;
        final String act = action.toLowerCase();
        return runOnUiSync(() -> {
            switch (act) {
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
                    return Build.VERSION.SDK_INT >= Build.VERSION_CODES.P && performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN);
                case "screenshot":
                    return Build.VERSION.SDK_INT >= Build.VERSION_CODES.P && performGlobalAction(GLOBAL_ACTION_TAKE_SCREENSHOT);
                default:
                    return false;
            }
        });
    }

    public boolean inputTextToFocused(String text) {
        if (text == null) return false;
        return runOnUiSync(() -> {
            AccessibilityNodeInfo root = getRootInActiveWindow();
            AccessibilityNodeInfo target = root != null ? root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT) : null;
            if (target != null && target.isEditable()) {
                CharSequence cur = target.getText();
                String combined = (cur != null ? cur.toString() : "") + text;
                Bundle args = new Bundle();
                args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, combined);
                if (target.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)) return true;
            }
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Meleven M11", text));
            }
            return target != null && target.performAction(AccessibilityNodeInfo.ACTION_PASTE);
        });
    }
}
