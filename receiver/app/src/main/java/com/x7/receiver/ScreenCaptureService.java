package com.x7.receiver;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.media.projection.MediaProjection;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.util.DisplayMetrics;
import android.view.WindowManager;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.ByteBuffer;

public class ScreenCaptureService extends Service {
    public static final String EXTRA_RESULT_CODE = "result_code";
    public static final String EXTRA_RESULT_DATA = "result_data";
    public static final String EXTRA_TARGET_IP = "target_ip";
    public static final String EXTRA_LANG = "lang";
    public static final int STREAM_PORT = 5000;
    private static final String CHANNEL_ID = "x7_cast_channel";
    private static final int NOTIF_ID = 1001;

    public interface StatusListener {
        void onStatus(String state, String detail);
    }

    public static volatile boolean isRunning = false;
    public static volatile int quality = 65;
    public static volatile int targetResHeight = 1080; // 0 = original, 720, 1080
    public static volatile int targetFps = 20;
    public static volatile StatusListener listener = null;

    private volatile boolean streaming = false;
    private MediaProjection mediaProjection;
    private VirtualDisplay virtualDisplay;
    private ImageReader imageReader;
    private HandlerThread handlerThread;
    private Handler captureHandler;
    private Thread streamThread;
    private Socket socket;

    private void emit(String state, String detail) {
        StatusListener l = listener;
        if (l != null) {
            l.onStatus(state, detail);
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        String lang = intent.getStringExtra(EXTRA_LANG);
        if (lang == null) lang = "ar";

        Notification notif = buildNotification(lang);
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION);
        } else {
            startForeground(NOTIF_ID, notif);
        }

        final int resultCode = intent.getIntExtra(EXTRA_RESULT_CODE, Activity.RESULT_CANCELED);
        final Intent resultData = intent.getParcelableExtra(EXTRA_RESULT_DATA);
        final String targetIp = intent.getStringExtra(EXTRA_TARGET_IP);

        if (resultData == null || targetIp == null || targetIp.trim().isEmpty()) {
            emit("error", "Invalid capture intent or IP");
            stopSelf();
            return START_NOT_STICKY;
        }

        cleanup();
        isRunning = true;
        streaming = true;

        handlerThread = new HandlerThread("X7CaptureThread");
        handlerThread.start();
        captureHandler = new Handler(handlerThread.getLooper());

        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        if (mpm == null) {
            emit("error", "MediaProjection unavailable");
            stopSelf();
            return START_NOT_STICKY;
        }

        mediaProjection = mpm.getMediaProjection(resultCode, resultData);
        if (mediaProjection == null) {
            emit("error", "Permission revoked");
            stopSelf();
            return START_NOT_STICKY;
        }

        // Register callback before createVirtualDisplay (required on Android 14 / API 34)
        mediaProjection.registerCallback(new MediaProjection.Callback() {
            @Override
            public void onStop() {
                if (streaming) {
                    streaming = false;
                    emit("stopped", "");
                    stopSelf();
                }
            }
        }, captureHandler);

        int[] sz = computeCaptureSize();
        final int density = sz[2];
        final int capW = sz[0];
        final int capH = sz[1];

        imageReader = ImageReader.newInstance(capW, capH, PixelFormat.RGBA_8888, 2);
        virtualDisplay = mediaProjection.createVirtualDisplay(
                "X7ScreenCast",
                capW,
                capH,
                density,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
                imageReader.getSurface(),
                null,
                captureHandler
        );

        final String cleanIp = targetIp.trim();
        streamThread = new Thread(() -> runStreamLoop(cleanIp, capW, capH), "X7StreamSender");
        streamThread.start();
        return START_NOT_STICKY;
    }

    /** Returns {width, height, densityDpi} for the CURRENT display orientation. */
    private int[] computeCaptureSize() {
        DisplayMetrics metrics = new DisplayMetrics();
        WindowManager wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
        if (wm != null && wm.getDefaultDisplay() != null) {
            wm.getDefaultDisplay().getRealMetrics(metrics);
        } else {
            metrics = getResources().getDisplayMetrics();
        }
        int density = metrics.densityDpi > 0 ? metrics.densityDpi : 160;
        int rawW = Math.max(320, metrics.widthPixels);
        int rawH = Math.max(240, metrics.heightPixels);
        int maxH = targetResHeight;
        int outW = rawW;
        int outH = rawH;
        if (maxH > 0) {
            // limit the SHORT side so portrait and landscape get the same quality
            int shortSide = Math.min(rawW, rawH);
            if (shortSide > maxH) {
                float ratio = (float) maxH / (float) shortSide;
                outW = Math.max(240, (int) Math.round(rawW * ratio));
                outH = Math.max(240, (int) Math.round(rawH * ratio));
            }
        }
        return new int[]{outW & ~1, outH & ~1, density};
    }

    /** Re-create ImageReader and resize the VirtualDisplay when the phone rotates. */
    private void applyNewSize(int w, int h, int density) {
        ImageReader old = imageReader;
        ImageReader nr = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2);
        VirtualDisplay vd = virtualDisplay;
        if (vd != null) {
            vd.resize(w, h, density);
            vd.setSurface(nr.getSurface());
        }
        imageReader = nr;
        if (old != null) {
            try {
                old.close();
            } catch (Exception ignored) {}
        }
    }

    private void runStreamLoop(String ip, int initW, int initH) {
        int capW = initW;
        int capH = initH;
        long lastOrientCheck = 0L;
        emit("connecting", ip);
        Bitmap bufferBitmap = null;
        Bitmap cropBitmap = null;
        Canvas cropCanvas = null;
        Rect srcRect = new Rect(0, 0, capW, capH);
        Rect dstRect = new Rect(0, 0, capW, capH);
        ByteArrayOutputStream baos = new ByteArrayOutputStream(1 << 16);
        byte[] lastFrame = null;
        long lastSendMs = 0L;

        try {
            Socket s = new Socket();
            s.connect(new InetSocketAddress(ip, STREAM_PORT), 5000);
            s.setTcpNoDelay(true);
            socket = s;
            DataOutputStream out = new DataOutputStream(s.getOutputStream());
            emit("streaming", ip);

            while (streaming) {
                long t0 = System.currentTimeMillis();
                if (t0 - lastOrientCheck > 250L) {
                    lastOrientCheck = t0;
                    try {
                        int[] ns = computeCaptureSize();
                        if (ns[0] != capW || ns[1] != capH) {
                            capW = ns[0];
                            capH = ns[1];
                            applyNewSize(capW, capH, ns[2]);
                            srcRect = new Rect(0, 0, capW, capH);
                            dstRect = new Rect(0, 0, capW, capH);
                            lastFrame = null;
                            continue;
                        }
                    } catch (Exception ignored) {}
                }
                Image image = null;
                byte[] frameBytes = null;

                try {
                    ImageReader reader = imageReader;
                    if (reader != null) {
                        image = reader.acquireLatestImage();
                    }
                    if (image != null) {
                        Image.Plane[] planes = image.getPlanes();
                        if (planes.length > 0) {
                            ByteBuffer buf = planes[0].getBuffer();
                            int pixelStride = planes[0].getPixelStride();
                            int rowStride = planes[0].getRowStride();
                            if (pixelStride > 0) {
                                int rowPadding = rowStride - pixelStride * capW;
                                int bufW = capW + Math.max(0, rowPadding / pixelStride);
                                if (bufferBitmap == null || bufferBitmap.getWidth() != bufW || bufferBitmap.getHeight() != capH) {
                                    if (bufferBitmap != null) bufferBitmap.recycle();
                                    bufferBitmap = Bitmap.createBitmap(bufW, capH, Bitmap.Config.ARGB_8888);
                                }
                                buf.rewind();
                                bufferBitmap.copyPixelsFromBuffer(buf);

                                Bitmap encodeTarget = bufferBitmap;
                                if (bufW > capW) {
                                    if (cropBitmap == null || cropBitmap.getWidth() != capW || cropBitmap.getHeight() != capH) {
                                        if (cropBitmap != null) cropBitmap.recycle();
                                        cropBitmap = Bitmap.createBitmap(capW, capH, Bitmap.Config.ARGB_8888);
                                        cropCanvas = new Canvas(cropBitmap);
                                    }
                                    cropCanvas.drawBitmap(bufferBitmap, srcRect, dstRect, null);
                                    encodeTarget = cropBitmap;
                                }

                                baos.reset();
                                int q = Math.max(30, Math.min(95, quality));
                                encodeTarget.compress(Bitmap.CompressFormat.JPEG, q, baos);
                                frameBytes = baos.toByteArray();
                                lastFrame = frameBytes;
                            }
                        }
                    }
                } finally {
                    if (image != null) {
                        try {
                            image.close();
                        } catch (Exception ignored) {}
                    }
                }

                long now = System.currentTimeMillis();
                if (frameBytes == null && lastFrame != null && (now - lastSendMs) >= 1000L) {
                    // Heartbeat re-send keeps receivers synced on static screens
                    frameBytes = lastFrame;
                }

                if (frameBytes != null && frameBytes.length > 0) {
                    out.writeInt(frameBytes.length);
                    out.write(frameBytes);
                    out.flush();
                    lastSendMs = now;
                }

                long targetMs = 1000L / Math.max(5, Math.min(30, targetFps));
                long spent = System.currentTimeMillis() - t0;
                long sleepMs = Math.max(15L, targetMs - spent);
                try {
                    Thread.sleep(sleepMs);
                } catch (InterruptedException ie) {
                    break;
                }
            }
        } catch (Exception e) {
            if (streaming) {
                emit("error", e.getMessage() != null ? e.getMessage() : e.toString());
            }
        } finally {
            if (bufferBitmap != null) bufferBitmap.recycle();
            if (cropBitmap != null) cropBitmap.recycle();
            boolean wasStreaming = streaming;
            streaming = false;
            if (wasStreaming) {
                emit("stopped", "");
            }
            stopSelf();
        }
    }

    private Notification buildNotification(String lang) {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL_ID,
                    "X7 Screen Cast",
                    NotificationManager.IMPORTANCE_LOW
            );
            NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (nm != null) {
                nm.createNotificationChannel(ch);
            }
            return new Notification.Builder(this, CHANNEL_ID)
                    .setContentTitle(I18n.get(lang, "notif_title"))
                    .setContentText(I18n.get(lang, "notif_text"))
                    .setSmallIcon(R.mipmap.ic_launcher)
                    .setOngoing(true)
                    .build();
        }
        return new Notification.Builder(this)
                .setContentTitle(I18n.get(lang, "notif_title"))
                .setContentText(I18n.get(lang, "notif_text"))
                .setSmallIcon(R.mipmap.ic_launcher)
                .setOngoing(true)
                .build();
    }

    private void cleanup() {
        streaming = false;
        isRunning = false;
        if (socket != null) {
            try {
                socket.close();
            } catch (Exception ignored) {}
            socket = null;
        }
        if (virtualDisplay != null) {
            try {
                virtualDisplay.release();
            } catch (Exception ignored) {}
            virtualDisplay = null;
        }
        if (imageReader != null) {
            try {
                imageReader.close();
            } catch (Exception ignored) {}
            imageReader = null;
        }
        if (mediaProjection != null) {
            try {
                mediaProjection.stop();
            } catch (Exception ignored) {}
            mediaProjection = null;
        }
        if (handlerThread != null) {
            try {
                handlerThread.quitSafely();
            } catch (Exception ignored) {}
            handlerThread = null;
        }
        captureHandler = null;
        if (streamThread != null) {
            streamThread.interrupt();
            streamThread = null;
        }
    }

    @Override
    public void onDestroy() {
        cleanup();
        if (Build.VERSION.SDK_INT >= 24) {
            stopForeground(STOP_FOREGROUND_REMOVE);
        } else {
            stopForeground(true);
        }
        super.onDestroy();
    }
}
