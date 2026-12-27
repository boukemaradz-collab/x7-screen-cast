package com.x7.receiver;

import android.Manifest;
import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.wifi.SoftApConfiguration;
import android.net.wifi.WifiConfiguration;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Handler;
import android.provider.Settings;

public class HotspotManager {
    public interface Listener {
        void onStateChanged(boolean active, String ssid, String pass, String errorKey, String detail);
    }

    private WifiManager.LocalOnlyHotspotReservation reservation;
    private boolean active = false;
    private boolean customApplied = false;
    private String ssid = "";
    private String pass = "";
    private Listener listener;

    public static boolean isSupported() {
        return Build.VERSION.SDK_INT >= 26;
    }

    public static String[] requiredPermissions() {
        if (Build.VERSION.SDK_INT >= 33) {
            return new String[]{"android.permission.NEARBY_WIFI_DEVICES"};
        }
        if (Build.VERSION.SDK_INT >= 26) {
            return new String[]{Manifest.permission.ACCESS_FINE_LOCATION};
        }
        return new String[0];
    }

    public boolean isActive() {
        return active;
    }

    public boolean isCustomApplied() {
        return customApplied;
    }

    public String getSsid() {
        return ssid;
    }

    public String getPass() {
        return pass;
    }

    private static String stripQuotes(String s) {
        if (s == null) return "";
        String t = s.trim();
        if (t.length() >= 2 && t.startsWith("\"") && t.endsWith("\"")) {
            return t.substring(1, t.length() - 1);
        }
        return t;
    }

    private static Object buildSoftApConfig(String desiredSsid, String desiredPass) {
        if (Build.VERSION.SDK_INT < 30) return null;
        try {
            Class<?> builderCls = Class.forName("android.net.wifi.SoftApConfiguration$Builder");
            Object builder = builderCls.getDeclaredConstructor().newInstance();
            builderCls.getMethod("setSsid", String.class).invoke(builder, desiredSsid);
            builderCls.getMethod("setPassphrase", String.class, int.class)
                    .invoke(builder, desiredPass, SoftApConfiguration.SECURITY_TYPE_WPA2_PSK);
            return builderCls.getMethod("build").invoke(builder);
        } catch (Throwable ignored) {
            return null;
        }
    }

    public void start(Context ctx, Handler uiHandler, Listener l) {
        start(ctx, uiHandler, null, null, l);
    }

    public void start(Context ctx, Handler uiHandler, String desiredSsid, String desiredPass, Listener l) {
        this.listener = l;
        if (!isSupported()) {
            notifyState(false, "", "", "hotspot_err_api", "");
            return;
        }
        stop();

        WifiManager wm = (WifiManager) ctx.getApplicationContext().getSystemService(Context.WIFI_SERVICE);
        if (wm == null) {
            notifyState(false, "", "", "hotspot_err_generic", "WifiManager unavailable");
            return;
        }

        final String wantSsid = desiredSsid != null ? desiredSsid.trim() : "";
        final String wantPass = desiredPass != null ? desiredPass : "";

        WifiManager.LocalOnlyHotspotCallback cb = new WifiManager.LocalOnlyHotspotCallback() {
            @Override
            public void onStarted(WifiManager.LocalOnlyHotspotReservation res) {
                super.onStarted(res);
                reservation = res;
                active = true;
                extractCredentials(res);
                customApplied = (!wantSsid.isEmpty() && wantSsid.equals(ssid));
                notifyState(true, ssid, pass, "", "");
            }

            @Override
            public void onStopped() {
                super.onStopped();
                reservation = null;
                active = false;
                customApplied = false;
                notifyState(false, "", "", "", "");
            }

            @Override
            public void onFailed(int reason) {
                super.onFailed(reason);
                reservation = null;
                active = false;
                customApplied = false;
                String key;
                switch (reason) {
                    case WifiManager.LocalOnlyHotspotCallback.ERROR_INCOMPATIBLE_MODE:
                        key = "hotspot_err_incompatible";
                        break;
                    case WifiManager.LocalOnlyHotspotCallback.ERROR_TETHERING_DISALLOWED:
                        key = "hotspot_err_disallowed";
                        break;
                    case WifiManager.LocalOnlyHotspotCallback.ERROR_NO_CHANNEL:
                        key = "hotspot_err_no_channel";
                        break;
                    default:
                        key = "hotspot_err_generic";
                        break;
                }
                notifyState(false, "", "", key, "code " + reason);
            }
        };

        // Best-effort custom credentials on Android 11+ via reflected SoftApConfiguration
        if (Build.VERSION.SDK_INT >= 30 && !wantSsid.isEmpty() && wantPass.length() >= 8) {
            try {
                Object cfg = buildSoftApConfig(wantSsid, wantPass);
                if (cfg != null) {
                    java.lang.reflect.Method m = wm.getClass().getMethod(
                            "startLocalOnlyHotspot",
                            SoftApConfiguration.class,
                            java.util.concurrent.Executor.class,
                            WifiManager.LocalOnlyHotspotCallback.class
                    );
                    java.util.concurrent.Executor exec = uiHandler::post;
                    m.invoke(wm, cfg, exec, cb);
                    return;
                }
            } catch (Throwable ignored) {
                // Fall through to standard startLocalOnlyHotspot
            }
        }

        try {
            wm.startLocalOnlyHotspot(cb, uiHandler);
        } catch (SecurityException se) {
            notifyState(false, "", "", "hotspot_err_perm", "");
        } catch (Exception ex) {
            String msg = ex.getMessage() != null ? ex.getMessage() : ex.toString();
            notifyState(false, "", "", "hotspot_err_generic", msg);
        }
    }

    private void extractCredentials(WifiManager.LocalOnlyHotspotReservation res) {
        ssid = "";
        pass = "";
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                SoftApConfiguration cfg = res.getSoftApConfiguration();
                if (cfg != null) {
                    if (cfg.getSsid() != null) {
                        ssid = stripQuotes(cfg.getSsid());
                    } else if (Build.VERSION.SDK_INT >= 33 && cfg.getWifiSsid() != null) {
                        ssid = stripQuotes(cfg.getWifiSsid().toString());
                    }
                    if (cfg.getPassphrase() != null) {
                        pass = cfg.getPassphrase();
                    }
                }
            } catch (Exception ignored) {}
        }
        if (ssid.isEmpty()) {
            try {
                WifiConfiguration wc = res.getWifiConfiguration();
                if (wc != null) {
                    ssid = stripQuotes(wc.SSID);
                    pass = stripQuotes(wc.preSharedKey);
                }
            } catch (Exception ignored) {}
        }
    }

    public void stop() {
        WifiManager.LocalOnlyHotspotReservation res = reservation;
        reservation = null;
        boolean wasActive = active;
        active = false;
        customApplied = false;
        ssid = "";
        pass = "";
        if (res != null) {
            try {
                res.close();
            } catch (Exception ignored) {}
        }
        if (wasActive) {
            notifyState(false, "", "", "", "");
        }
    }

    private void notifyState(boolean isAct, String s, String p, String errKey, String detail) {
        Listener l = this.listener;
        if (l != null) {
            l.onStateChanged(isAct, s, p, errKey, detail);
        }
    }

    /** Best-effort: apply custom SSID/password to the system hotspot (works only on devices/ROMs that allow it). */
    public static boolean tryApplyCustomConfig(Context ctx, String ssid, String pass) {
        WifiManager wm = (WifiManager) ctx.getApplicationContext().getSystemService(Context.WIFI_SERVICE);
        if (wm == null) return false;
        if (Build.VERSION.SDK_INT >= 30) {
            try {
                Object cfg = buildSoftApConfig(ssid, pass);
                if (cfg != null) {
                    java.lang.reflect.Method m = wm.getClass().getMethod("setSoftApConfiguration", SoftApConfiguration.class);
                    Object r = m.invoke(wm, cfg);
                    if (r instanceof Boolean && (Boolean) r) return true;
                }
            } catch (Throwable ignored) {}
        }
        try {
            WifiConfiguration wc = new WifiConfiguration();
            wc.SSID = ssid;
            wc.preSharedKey = pass;
            wc.allowedKeyManagement.set(WifiConfiguration.KeyMgmt.WPA_PSK);
            java.lang.reflect.Method m = wm.getClass().getMethod("setWifiApConfiguration", WifiConfiguration.class);
            Object r = m.invoke(wm, wc);
            return r instanceof Boolean && (Boolean) r;
        } catch (Throwable t) {
            return false;
        }
    }

    public static void openSystemHotspotSettings(Activity act) {
        // 1. Direct Tethering / Hotspot settings activity
        try {
            Intent intent = new Intent(Intent.ACTION_MAIN);
            intent.setComponent(new ComponentName("com.android.settings", "com.android.settings.TetherSettings"));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            act.startActivity(intent);
            return;
        } catch (Exception ignored) {}
        // 2. Wireless settings fallback
        try {
            act.startActivity(new Intent(Settings.ACTION_WIRELESS_SETTINGS));
            return;
        } catch (Exception ignored) {}
        // 3. Wi-Fi settings fallback
        try {
            act.startActivity(new Intent(Settings.ACTION_WIFI_SETTINGS));
        } catch (Exception ignored) {}
    }
}
