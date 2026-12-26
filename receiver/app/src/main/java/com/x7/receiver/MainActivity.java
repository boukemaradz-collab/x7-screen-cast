package com.x7.receiver;

import android.app.Activity;
import android.graphics.*;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.util.*;

public class MainActivity extends Activity {
    static final int PORT = 5000;
    ImageView img; TextView info; volatile boolean running = true;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        img = new ImageView(this);
        img.setScaleType(ImageView.ScaleType.FIT_CENTER);
        info = new TextView(this);
        info.setTextColor(Color.WHITE); info.setTextSize(28); info.setGravity(Gravity.CENTER);
        root.addView(img, -1, -1);
        root.addView(info, -1, -1);
        setContentView(root);
        info.setText("في انتظار الحاسوب...\nIP: " + localIps() + "\nPort: " + PORT);
        new Thread(this::serve).start();
        new Thread(this::discovery).start();
    }

    String localIps() {
        StringBuilder sb = new StringBuilder();
        try {
            for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces()))
                for (InetAddress a : Collections.list(n.getInetAddresses()))
                    if (!a.isLoopbackAddress() && a instanceof Inet4Address) sb.append(a.getHostAddress()).append("  ");
        } catch (Exception e) {}
        return sb.toString();
    }

    void serve() {
        while (running) {
            try (ServerSocket ss = new ServerSocket(PORT)) {
                ss.setReuseAddress(true);
                while (running) {
                    try (Socket s = ss.accept()) {
                        s.setTcpNoDelay(true);
                        DataInputStream in = new DataInputStream(new BufferedInputStream(s.getInputStream(), 1 << 16));
                        runOnUiThread(() -> info.setVisibility(View.GONE));
                        while (running) {
                            int len = in.readInt();
                            if (len <= 0 || len > 20_000_000) break;
                            byte[] d = new byte[len];
                            in.readFully(d);
                            final Bitmap bm = BitmapFactory.decodeByteArray(d, 0, len);
                            if (bm != null) runOnUiThread(() -> img.setImageBitmap(bm));
                        }
                    } catch (Exception e) {}
                    runOnUiThread(() -> { info.setVisibility(View.VISIBLE);
                        info.setText("انتهى الاتصال. في انتظار الحاسوب...\nIP: " + localIps() + "\nPort: " + PORT); });
                }
            } catch (Exception e) { try { Thread.sleep(1000); } catch (Exception x) {} }
        }
    }

    void discovery() {
        while (running) {
            try (DatagramSocket ds = new DatagramSocket(null)) {
                ds.setReuseAddress(true);
                ds.bind(new InetSocketAddress(5001));
                byte[] buf = new byte[64];
                while (running) {
                    DatagramPacket p = new DatagramPacket(buf, buf.length);
                    ds.receive(p);
                    if (new String(p.getData(), 0, p.getLength()).equals("X7DISCOVER")) {
                        byte[] r = ("X7RECEIVER|" + android.os.Build.MODEL).getBytes();
                        ds.send(new DatagramPacket(r, r.length, p.getAddress(), p.getPort()));
                    }
                }
            } catch (Exception e) { try { Thread.sleep(1000); } catch (Exception x) {} }
        }
    }

    @Override protected void onDestroy() { running = false; super.onDestroy(); }
}
