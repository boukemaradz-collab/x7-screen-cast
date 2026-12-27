package com.x7.receiver;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.media.projection.MediaProjectionManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.Toast;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class MainActivity extends Activity {
    private static final int STREAM_PORT = 5000;
    private static final int DISCOVERY_PORT = 5001;
    private static final int MAX_FRAME_BYTES = 20_000_000;
    private static final int REQ_MEDIA_PROJECTION = 4001;
    private static final int REQ_HOTSPOT_PERM = 4002;

    private static final int TAB_HOME = 0;
    private static final int TAB_SEND = 1;
    private static final int TAB_RECV = 2;
    private static final int TAB_DEVICES = 3;
    private static final int TAB_HOTSPOT = 4;
    private static final int TAB_SETTINGS = 5;

    // Mockup-matched palette (ui_reference.jpeg)
    private static final int C_BG = Color.parseColor("#0D1526");
    private static final int C_SURFACE = Color.parseColor("#121C30");
    private static final int C_LINE = Color.parseColor("#1F2D45");
    private static final int C_CARD = Color.parseColor("#142034");
    private static final int C_INPUT = Color.parseColor("#19273D");
    private static final int C_BORDER = Color.parseColor("#23324E");
    private static final int C_NAV_ACTIVE = Color.parseColor("#243249");
    private static final int C_BLUE = Color.parseColor("#2563EB");
    private static final int C_BLUE_BORDER = Color.parseColor("#3B82F6");
    private static final int C_TEAL = Color.parseColor("#0F9D8A");
    private static final int C_TEAL_BORDER = Color.parseColor("#14B8A6");
    private static final int C_STOP_BG = Color.parseColor("#3A1F2B");
    private static final int C_STOP_ACTIVE = Color.parseColor("#DC2626");
    private static final int C_STOP_FG = Color.parseColor("#F87171");
    private static final int C_NET_BG = Color.parseColor("#113130");
    private static final int C_NET_GREEN = Color.parseColor("#10B981");
    private static final int C_NET_FG = Color.parseColor("#D1FAE5");
    private static final int C_GOLD = Color.parseColor("#FBBF24");
    private static final int C_TEXT = Color.parseColor("#F1F5F9");
    private static final int C_MUTED = Color.parseColor("#94A3B8");
    private static final int C_BTN_DARK = Color.parseColor("#1E293B");

    private SharedPreferences prefs;
    private String lang = "ar";
    private int currentTab = TAB_HOME;
    private final Handler uiHandler = new Handler(Looper.getMainLooper());
    private final Runnable hideOverlayTask = this::hideFloatingMenu;
    private final HotspotManager hotspotManager = new HotspotManager();
    private boolean hsStarting = false;
    private String hsErrorKey = "";
    private String hsErrorDetail = "";

    private final Map<String, String> discovered = new LinkedHashMap<>();
    private boolean quickConnectPending = false;
    private String senderState = "ready";
    private String senderDetail = "";
    private String pendingTargetIp = "";
    private boolean ipUserChosen = false;
    private boolean updatingIpText = false;

    // Shell views
    private LinearLayout rootLayout, headerBar, footerBar, bodyLayout, navBar;
    private View headerLine, footerLine, navLine;
    private FrameLayout contentFrame;
    private TextView txtSubtitle, txtNetPill, txtFooter, txtFooterEmail;
    private LinearLayout btnExit, btnQuick;
    private TextView txtExitBtn, txtQuickBtn;
    private final LinearLayout[] navItems = new LinearLayout[6];
    private final ImageView[] navIcons = new ImageView[6];
    private final TextView[] navLabels = new TextView[6];

    // Home views
    private ScrollView pageHome;
    private LinearLayout homeTopRow, homeDevRow;
    private TextView txtHomeSendTitle, txtHomeSendMeta, txtHomeRecvTitle, txtHomeRecvMeta;
    private TextView txtHomeDestLabel, txtHomeDestVal, txtQSettingsLbl, txtConnHdr;
    private LinearLayout btnHomeStart, btnHomeStop, btnHomeRecv, btnQRes, btnQFps;
    private TextView txtHomeStart, txtHomeStop, txtHomeRecv, txtQRes, txtQFps;
    private TextView txtDevPcTitle, txtDevPcSub, txtDevPhoneTitle, txtDevPhoneSub, txtDevProjTitle, txtDevProjSub;
    private View dotPc, dotPhone, dotProj;

    // Send views
    private ScrollView pageSend;
    private TextView txtSendPageTitle, txtSendDestLbl, txtSendDiscStatus, txtSendQualityLbl, txtSendQualityVal;
    private TextView txtSendStatus, txtSendResLbl, txtSendFpsLbl;
    private EditText editTargetIp;
    private Button btnSendDiscover, btnSendRes, btnSendFps;
    private LinearLayout sendChipsRow, btnSendStart, btnSendStop;
    private TextView txtSendStartBtn, txtSendStopBtn;
    private SeekBar seekQuality;

    // Receive views
    private FrameLayout pageRecv;
    private ImageView imgStream;
    private LinearLayout recvWaitCard;
    private TextView txtRecvWaitTitle, txtRecvWaitHint, txtRecvIpBig, txtRecvMeta, txtOverlayHint;
    private Button btnFloatingHome;
    private volatile boolean recvRunning = false;
    private volatile boolean recvStreaming = false;
    private volatile ServerSocket activeServerSocket;
    private volatile Socket activeClientSocket;
    private volatile DatagramSocket activeUdpSocket;

    // Devices views
    private ScrollView pageDevices;
    private TextView txtDevPageTitle, txtDevPageHint;
    private Button btnDevRefresh;
    private LinearLayout devListContainer;

    // Hotspot views
    private ScrollView pageHotspot;
    private TextView txtHsTitle, txtHsSub, txtHsNote, txtHsSsidLbl, txtHsPassLbl, txtHsStatus, txtHsCredTitle, txtHsSsidVal, txtHsPassVal, txtHsIpVal, txtHsSteps;
    private EditText editHsSsid, editHsPass;
    private LinearLayout btnHsToggle;
    private TextView txtHsToggle;
    private Button btnHsSys, btnHsGoRecv, btnHsGoSend;

    // Settings / About views
    private ScrollView pageSettings;
    private TextView txtAboutText, txtAboutFb;
    private TextView txtSetTitle, txtSetLangLbl, txtSetResLbl, txtSetFpsLbl, txtAboutTitle, txtAboutMeta;
    private Button btnLangAr, btnLangEn, btnLangFr, btnSetRes, btnSetFps;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        prefs = getSharedPreferences("noursoftdz_prefs", Context.MODE_PRIVATE);
        lang = prefs.getString("lang", "ar");
        if (!"ar".equals(lang) && !"en".equals(lang) && !"fr".equals(lang)) {
            lang = "ar";
        }
        ScreenCaptureService.quality = prefs.getInt("quality", 65);
        ScreenCaptureService.targetResHeight = prefs.getInt("res", 1080);
        ScreenCaptureService.targetFps = prefs.getInt("fps", 20);

        ScreenCaptureService.listener = (state, detail) -> uiHandler.post(() -> {
            senderState = state;
            senderDetail = detail != null ? detail : "";
            if (("stopped".equals(state) || "error".equals(state) || "perm_denied".equals(state))
                    && !ScreenCaptureService.isRunning && !recvRunning) {
                startReceiver();
            }
            refreshStreamUi();
            refreshDeviceCards();
        });

        buildShell();
        buildHomePage();
        buildSendPage();
        buildRecvPage();
        buildDevicesPage();
        buildHotspotPage();
        buildSettingsPage();

        contentFrame.addView(pageHome, matchParent());
        contentFrame.addView(pageSend, matchParent());
        contentFrame.addView(pageRecv, matchParent());
        contentFrame.addView(pageDevices, matchParent());
        contentFrame.addView(pageHotspot, matchParent());
        contentFrame.addView(pageSettings, matchParent());

        applyLanguage();
        showTab(TAB_HOME);
        startReceiver();
        runDiscovery(true);
    }

    private FrameLayout.LayoutParams matchParent() {
        return new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
    }

    private int dp(int v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private GradientDrawable roundBg(int fill, int stroke, int strokeDp, int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(radiusDp));
        if (strokeDp > 0) d.setStroke(dp(strokeDp), stroke);
        return d;
    }

    private StateListDrawable focusBg(int fill, int pressed, int border, int focusBorder, int radiusDp, int strokeDp) {
        StateListDrawable s = new StateListDrawable();
        s.addState(new int[]{android.R.attr.state_pressed}, roundBg(pressed, focusBorder, Math.max(2, strokeDp + 1), radiusDp));
        s.addState(new int[]{android.R.attr.state_focused}, roundBg(pressed, focusBorder, Math.max(2, strokeDp + 1), radiusDp));
        s.addState(new int[]{}, roundBg(fill, border, strokeDp, radiusDp));
        return s;
    }

    private LinearLayout makeIconBtn(int iconRes, int fill, int pressed, int border, int textColor, int textSp, int radiusDp, int padH, int padV) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER);
        row.setBackground(focusBg(fill, pressed, border, C_GOLD, radiusDp, 1));
        row.setPadding(dp(padH), dp(padV), dp(padH), dp(padV));
        row.setFocusable(true);
        row.setClickable(true);
        if (iconRes != 0) {
            ImageView iv = new ImageView(this);
            iv.setImageResource(iconRes);
            LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(dp(18), dp(18));
            ilp.rightMargin = dp(6);
            row.addView(iv, ilp);
        }
        TextView tv = new TextView(this);
        tv.setTextColor(textColor);
        tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, textSp);
        tv.setTypeface(Typeface.DEFAULT_BOLD);
        tv.setSingleLine(true);
        row.addView(tv);
        row.setTag(tv);
        return row;
    }

    private Button makeBtn(int fill, int pressed, int border, int textColor, int textSp, int radiusDp) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setTextColor(textColor);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, textSp);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(focusBg(fill, pressed, border, C_GOLD, radiusDp, 1));
        b.setPadding(dp(14), dp(8), dp(14), dp(8));
        b.setFocusable(true);
        return b;
    }

    private View makeStatusDot(int color) {
        View v = new View(this);
        v.setBackground(roundBg(color, 0, 0, 6));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(9), dp(9));
        v.setLayoutParams(lp);
        return v;
    }

    // ==================== SHELL ====================

    private void buildShell() {
        rootLayout = new LinearLayout(this);
        rootLayout.setOrientation(LinearLayout.VERTICAL);
        rootLayout.setBackgroundColor(C_BG);

        // Header
        headerBar = new LinearLayout(this);
        headerBar.setOrientation(LinearLayout.HORIZONTAL);
        headerBar.setGravity(Gravity.CENTER_VERTICAL);
        headerBar.setBackgroundColor(C_SURFACE);
        headerBar.setPadding(dp(12), dp(8), dp(12), dp(8));
        if (Build.VERSION.SDK_INT >= 17) headerBar.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);

        ImageView appIcon = new ImageView(this);
        appIcon.setImageResource(R.mipmap.ic_launcher);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(dp(38), dp(38));
        iconLp.rightMargin = dp(9);
        headerBar.addView(appIcon, iconLp);

        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        TextView txtTitle = new TextView(this);
        txtTitle.setText(I18n.APP_NAME);
        txtTitle.setTextColor(C_TEXT);
        txtTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        txtTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtTitle.setSingleLine(true);

        txtSubtitle = new TextView(this);
        txtSubtitle.setTextColor(C_MUTED);
        txtSubtitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 9);
        txtSubtitle.setSingleLine(true);
        txtSubtitle.setEllipsize(TextUtils.TruncateAt.END);

        TextView txtEmail = new TextView(this);
        txtEmail.setText(I18n.APP_EMAIL);
        txtEmail.setTextColor(C_GOLD);
        txtEmail.setTextSize(TypedValue.COMPLEX_UNIT_SP, 9);
        txtEmail.setTypeface(Typeface.DEFAULT_BOLD);
        txtEmail.setSingleLine(true);

        titleCol.addView(txtTitle);
        titleCol.addView(txtSubtitle);
        titleCol.addView(txtEmail);
        headerBar.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        // Exit button
        btnExit = makeIconBtn(R.drawable.ic_power, C_STOP_BG, C_STOP_ACTIVE, C_STOP_ACTIVE, C_STOP_FG, 11, 8, 10, 6);
        txtExitBtn = (TextView) btnExit.getTag();
        btnExit.setOnClickListener(v -> finish());
        LinearLayout.LayoutParams exLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        exLp.leftMargin = dp(6);
        headerBar.addView(btnExit, exLp);

        // Quick connect button
        btnQuick = makeIconBtn(R.drawable.ic_bolt, C_BTN_DARK, C_NAV_ACTIVE, C_BORDER, C_TEXT, 11, 8, 10, 6);
        txtQuickBtn = (TextView) btnQuick.getTag();
        btnQuick.setOnClickListener(v -> quickConnect());
        LinearLayout.LayoutParams qLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qLp.leftMargin = dp(6);
        headerBar.addView(btnQuick, qLp);

        // Network pill (shown in landscape header for compactness)
        LinearLayout netWrap = new LinearLayout(this);
        netWrap.setOrientation(LinearLayout.HORIZONTAL);
        netWrap.setGravity(Gravity.CENTER_VERTICAL);
        netWrap.setBackground(roundBg(C_NET_BG, C_NET_GREEN, 1, 14));
        netWrap.setPadding(dp(10), dp(5), dp(10), dp(5));
        netWrap.addView(makeStatusDot(C_NET_GREEN));
        txtNetPill = new TextView(this);
        txtNetPill.setTextColor(C_NET_FG);
        txtNetPill.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        txtNetPill.setTypeface(Typeface.DEFAULT_BOLD);
        txtNetPill.setSingleLine(true);
        LinearLayout.LayoutParams npLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        npLp.leftMargin = dp(6);
        netWrap.addView(txtNetPill, npLp);
        LinearLayout.LayoutParams nwLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nwLp.leftMargin = dp(6);
        headerBar.addView(netWrap, nwLp);
        netWrap.setVisibility(isLandscape() ? View.VISIBLE : View.GONE);
        netWrap.setId(View.generateViewId());
        headerBar.setTag(netWrap);

        headerLine = new View(this);
        headerLine.setBackgroundColor(C_LINE);

        rootLayout.addView(headerBar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        rootLayout.addView(headerLine, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));

        // Body (nav sidebar + contentFrame)
        bodyLayout = new LinearLayout(this);
        contentFrame = new FrameLayout(this);
        buildNavBar();
        arrangeBodyLayout();

        rootLayout.addView(bodyLayout, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        // Footer
        footerLine = new View(this);
        footerLine.setBackgroundColor(C_LINE);
        footerBar = new LinearLayout(this);
        footerBar.setOrientation(LinearLayout.HORIZONTAL);
        footerBar.setGravity(Gravity.CENTER_VERTICAL);
        footerBar.setBackgroundColor(C_SURFACE);
        footerBar.setPadding(dp(14), dp(6), dp(14), dp(6));
        if (Build.VERSION.SDK_INT >= 17) footerBar.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);

        txtFooterEmail = new TextView(this);
        txtFooterEmail.setText(I18n.APP_EMAIL);
        txtFooterEmail.setTextColor(C_GOLD);
        txtFooterEmail.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        txtFooterEmail.setTypeface(Typeface.DEFAULT_BOLD);
        footerBar.addView(txtFooterEmail, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        txtFooter = new TextView(this);
        txtFooter.setTextColor(C_MUTED);
        txtFooter.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        txtFooter.setSingleLine(true);
        txtFooter.setEllipsize(TextUtils.TruncateAt.END);
        footerBar.addView(txtFooter);

        rootLayout.addView(footerLine, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
        rootLayout.addView(footerBar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        setContentView(rootLayout);
    }

    private void buildNavBar() {
        navBar = new LinearLayout(this);
        navBar.setBackgroundColor(C_SURFACE);
        navBar.setPadding(dp(8), dp(10), dp(8), dp(10));
        navLine = new View(this);
        navLine.setBackgroundColor(C_LINE);

        int[] iconsOff = {
                R.drawable.nav_home, R.drawable.nav_send, R.drawable.nav_recv,
                R.drawable.nav_devices, R.drawable.nav_hotspot, R.drawable.nav_settings
        };
        for (int i = 0; i < 6; i++) {
            final int tab = i;
            LinearLayout item = new LinearLayout(this);
            item.setOrientation(LinearLayout.HORIZONTAL);
            item.setGravity(Gravity.CENTER_VERTICAL);
            item.setPadding(dp(12), dp(10), dp(12), dp(10));
            item.setFocusable(true);
            item.setClickable(true);
            item.setOnClickListener(v -> showTab(tab));

            ImageView iv = new ImageView(this);
            iv.setImageResource(iconsOff[i]);
            TextView tv = new TextView(this);
            tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
            tv.setTypeface(Typeface.DEFAULT_BOLD);
            tv.setSingleLine(true);

            item.addView(iv, new LinearLayout.LayoutParams(dp(18), dp(18)));
            LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            tlp.leftMargin = dp(8);
            item.addView(tv, tlp);

            navItems[i] = item;
            navIcons[i] = iv;
            navLabels[i] = tv;
            navBar.addView(item);
        }
    }

    private void arrangeBodyLayout() {
        bodyLayout.removeAllViews();
        boolean land = isLandscape();
        Object netTag = headerBar.getTag();
        if (netTag instanceof View) {
            ((View) netTag).setVisibility(land ? View.VISIBLE : View.GONE);
        }

        if (land) {
            bodyLayout.setOrientation(LinearLayout.HORIZONTAL);
            navBar.setOrientation(LinearLayout.VERTICAL);
            for (int i = 0; i < 6; i++) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                lp.bottomMargin = dp(6);
                navItems[i].setLayoutParams(lp);
                navItems[i].setGravity(I18n.isRtl(lang) ? Gravity.END | Gravity.CENTER_VERTICAL : Gravity.START | Gravity.CENTER_VERTICAL);
            }
            LinearLayout.LayoutParams sideLp = new LinearLayout.LayoutParams(dp(182), ViewGroup.LayoutParams.MATCH_PARENT);
            LinearLayout.LayoutParams lineLp = new LinearLayout.LayoutParams(dp(1), ViewGroup.LayoutParams.MATCH_PARENT);
            LinearLayout.LayoutParams contLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
            if (I18n.isRtl(lang)) {
                bodyLayout.addView(contentFrame, contLp);
                bodyLayout.addView(navLine, lineLp);
                bodyLayout.addView(navBar, sideLp);
            } else {
                bodyLayout.addView(navBar, sideLp);
                bodyLayout.addView(navLine, lineLp);
                bodyLayout.addView(contentFrame, contLp);
            }
        } else {
            bodyLayout.setOrientation(LinearLayout.VERTICAL);
            navBar.setOrientation(LinearLayout.HORIZONTAL);
            for (int i = 0; i < 6; i++) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
                lp.leftMargin = dp(2);
                lp.rightMargin = dp(2);
                navItems[i].setLayoutParams(lp);
                navItems[i].setPadding(dp(4), dp(8), dp(4), dp(8));
                navItems[i].setGravity(Gravity.CENTER);
                navLabels[i].setVisibility(View.GONE);
            }
            bodyLayout.addView(navBar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            bodyLayout.addView(navLine, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(1)));
            bodyLayout.addView(contentFrame, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        }
        if (land) {
            for (int i = 0; i < 6; i++) {
                navItems[i].setPadding(dp(12), dp(10), dp(12), dp(10));
                navLabels[i].setVisibility(View.VISIBLE);
            }
        }
    }

    private boolean isLandscape() {
        return getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
    }

    // ==================== HOME PAGE ====================

    private void buildHomePage() {
        pageHome = new ScrollView(this);
        pageHome.setFillViewport(true);
        pageHome.setBackgroundColor(C_BG);

        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(14), dp(14), dp(14), dp(14));

        // Top 2 cards
        homeTopRow = new LinearLayout(this);
        homeTopRow.setOrientation(isLandscape() ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);

        // Send card (Blue)
        LinearLayout sendCard = new LinearLayout(this);
        sendCard.setOrientation(LinearLayout.VERTICAL);
        sendCard.setGravity(Gravity.CENTER_HORIZONTAL);
        sendCard.setBackground(roundBg(C_CARD, C_BLUE_BORDER, 2, 16));
        sendCard.setPadding(dp(14), dp(16), dp(14), dp(14));

        ImageView sendArt = new ImageView(this);
        sendArt.setImageResource(R.drawable.ui_send_group);
        sendCard.addView(sendArt, new LinearLayout.LayoutParams(dp(72), dp(72)));

        txtHomeSendTitle = new TextView(this);
        txtHomeSendTitle.setTextColor(C_TEXT);
        txtHomeSendTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        txtHomeSendTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtHomeSendTitle.setPadding(0, dp(6), 0, dp(10));
        sendCard.addView(txtHomeSendTitle);

        LinearLayout pairRow = new LinearLayout(this);
        pairRow.setOrientation(LinearLayout.HORIZONTAL);
        pairRow.setGravity(Gravity.CENTER);
        btnHomeStop = makeIconBtn(R.drawable.ic_stop, C_STOP_BG, C_STOP_ACTIVE, C_STOP_ACTIVE, C_STOP_FG, 12, 10, 14, 9);
        txtHomeStop = (TextView) btnHomeStop.getTag();
        btnHomeStop.setOnClickListener(v -> stopAndroidSender());
        btnHomeStart = makeIconBtn(R.drawable.ic_signal, C_BLUE, C_BLUE_BORDER, C_BLUE_BORDER, Color.WHITE, 12, 10, 14, 9);
        txtHomeStart = (TextView) btnHomeStart.getTag();
        btnHomeStart.setOnClickListener(v -> startOrGoSend());
        LinearLayout.LayoutParams p1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        p1.rightMargin = dp(6);
        LinearLayout.LayoutParams p2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        p2.leftMargin = dp(6);
        pairRow.addView(btnHomeStop, p1);
        pairRow.addView(btnHomeStart, p2);
        sendCard.addView(pairRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Destination pill
        LinearLayout destPill = new LinearLayout(this);
        destPill.setOrientation(LinearLayout.HORIZONTAL);
        destPill.setGravity(Gravity.CENTER);
        destPill.setBackground(focusBg(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_GOLD, 10, 1));
        destPill.setPadding(dp(12), dp(7), dp(12), dp(7));
        destPill.setFocusable(true);
        destPill.setOnClickListener(v -> showTab(TAB_SEND));
        txtHomeDestLabel = new TextView(this);
        txtHomeDestLabel.setTextColor(C_MUTED);
        txtHomeDestLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtHomeDestVal = new TextView(this);
        txtHomeDestVal.setTextColor(C_TEXT);
        txtHomeDestVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtHomeDestVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        destPill.addView(txtHomeDestLabel);
        destPill.addView(txtHomeDestVal);
        LinearLayout.LayoutParams dpLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        dpLp.topMargin = dp(10);
        sendCard.addView(destPill, dpLp);

        txtHomeSendMeta = new TextView(this);
        txtHomeSendMeta.setTextColor(C_MUTED);
        txtHomeSendMeta.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtHomeSendMeta.setPadding(0, dp(6), 0, 0);
        sendCard.addView(txtHomeSendMeta);

        // Receive card (Teal)
        LinearLayout recvCard = new LinearLayout(this);
        recvCard.setOrientation(LinearLayout.VERTICAL);
        recvCard.setGravity(Gravity.CENTER_HORIZONTAL);
        recvCard.setBackground(roundBg(C_CARD, C_TEAL_BORDER, 2, 16));
        recvCard.setPadding(dp(14), dp(16), dp(14), dp(14));

        ImageView recvArt = new ImageView(this);
        recvArt.setImageResource(R.drawable.ui_cast_recv);
        recvCard.addView(recvArt, new LinearLayout.LayoutParams(dp(72), dp(72)));

        txtHomeRecvTitle = new TextView(this);
        txtHomeRecvTitle.setTextColor(C_TEXT);
        txtHomeRecvTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        txtHomeRecvTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtHomeRecvTitle.setPadding(0, dp(6), 0, dp(10));
        recvCard.addView(txtHomeRecvTitle);

        btnHomeRecv = makeIconBtn(0, C_TEAL, C_TEAL_BORDER, C_TEAL_BORDER, Color.WHITE, 13, 10, 20, 10);
        txtHomeRecv = (TextView) btnHomeRecv.getTag();
        btnHomeRecv.setOnClickListener(v -> showTab(TAB_RECV));
        recvCard.addView(btnHomeRecv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        txtHomeRecvMeta = new TextView(this);
        txtHomeRecvMeta.setTextColor(C_MUTED);
        txtHomeRecvMeta.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtHomeRecvMeta.setGravity(Gravity.CENTER);
        txtHomeRecvMeta.setPadding(0, dp(12), 0, 0);
        recvCard.addView(txtHomeRecvMeta);

        homeTopRow.addView(sendCard);
        homeTopRow.addView(recvCard);
        layoutHomeTopCards(isLandscape());
        wrap.addView(homeTopRow);

        // Quick stream settings bar
        LinearLayout qBar = new LinearLayout(this);
        qBar.setOrientation(LinearLayout.HORIZONTAL);
        qBar.setGravity(Gravity.CENTER_VERTICAL);
        qBar.setBackground(roundBg(C_CARD, C_BORDER, 1, 12));
        qBar.setPadding(dp(12), dp(8), dp(12), dp(8));
        if (Build.VERSION.SDK_INT >= 17) qBar.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);

        btnQRes = makeIconBtn(0, C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 11, 8, 12, 6);
        txtQRes = (TextView) btnQRes.getTag();
        btnQRes.setOnClickListener(v -> cycleResolution());
        btnQFps = makeIconBtn(0, C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 11, 8, 12, 6);
        txtQFps = (TextView) btnQFps.getTag();
        btnQFps.setOnClickListener(v -> cycleFps());

        txtQSettingsLbl = new TextView(this);
        txtQSettingsLbl.setTextColor(C_TEXT);
        txtQSettingsLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtQSettingsLbl.setTypeface(Typeface.DEFAULT_BOLD);
        qBar.addView(txtQSettingsLbl, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams qrLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qrLp.leftMargin = dp(8);
        qBar.addView(btnQRes, qrLp);
        LinearLayout.LayoutParams qfLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qfLp.leftMargin = dp(8);
        qBar.addView(btnQFps, qfLp);

        LinearLayout.LayoutParams qbLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        qbLp.topMargin = dp(12);
        wrap.addView(qBar, qbLp);

        // Connected devices section
        txtConnHdr = new TextView(this);
        txtConnHdr.setTextColor(C_TEXT);
        txtConnHdr.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtConnHdr.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams chLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        chLp.topMargin = dp(12);
        chLp.bottomMargin = dp(6);
        wrap.addView(txtConnHdr, chLp);

        homeDevRow = new LinearLayout(this);
        homeDevRow.setOrientation(isLandscape() ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);

        Object[] pcCard = makeDeviceCard(R.drawable.ic_monitor, C_NET_GREEN);
        dotPc = (View) pcCard[1];
        txtDevPcTitle = (TextView) pcCard[2];
        txtDevPcSub = (TextView) pcCard[3];

        Object[] phCard = makeDeviceCard(R.drawable.ic_phone, C_MUTED);
        dotPhone = (View) phCard[1];
        txtDevPhoneTitle = (TextView) phCard[2];
        txtDevPhoneSub = (TextView) phCard[3];

        Object[] prCard = makeDeviceCard(R.drawable.ic_projector, C_MUTED);
        dotProj = (View) prCard[1];
        txtDevProjTitle = (TextView) prCard[2];
        txtDevProjSub = (TextView) prCard[3];

        homeDevRow.addView((View) pcCard[0]);
        homeDevRow.addView((View) phCard[0]);
        homeDevRow.addView((View) prCard[0]);
        layoutHomeDevCards(isLandscape());
        wrap.addView(homeDevRow);

        pageHome.addView(wrap);
    }

    private Object[] makeDeviceCard(int iconRes, int dotColor) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.HORIZONTAL);
        card.setGravity(Gravity.CENTER_VERTICAL);
        card.setBackground(roundBg(C_CARD, C_BORDER, 1, 12));
        card.setPadding(dp(12), dp(10), dp(12), dp(10));

        View dot = makeStatusDot(dotColor);
        card.addView(dot);

        LinearLayout txtCol = new LinearLayout(this);
        txtCol.setOrientation(LinearLayout.VERTICAL);
        TextView t = new TextView(this);
        t.setTextColor(C_TEXT);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setSingleLine(true);
        TextView s = new TextView(this);
        s.setTextColor(C_MUTED);
        s.setTextSize(TypedValue.COMPLEX_UNIT_SP, 10);
        s.setSingleLine(true);
        txtCol.addView(t);
        txtCol.addView(s);
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        tlp.leftMargin = dp(10);
        tlp.rightMargin = dp(10);
        card.addView(txtCol, tlp);

        ImageView iv = new ImageView(this);
        iv.setImageResource(iconRes);
        card.addView(iv, new LinearLayout.LayoutParams(dp(26), dp(26)));

        return new Object[]{card, dot, t, s};
    }

    private void layoutHomeTopCards(boolean land) {
        homeTopRow.setOrientation(land ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        View c0 = homeTopRow.getChildAt(0);
        View c1 = homeTopRow.getChildAt(1);
        if (land) {
            LinearLayout.LayoutParams l0 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            l0.rightMargin = dp(8);
            LinearLayout.LayoutParams l1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            l1.leftMargin = dp(8);
            c0.setLayoutParams(l0);
            c1.setLayoutParams(l1);
        } else {
            LinearLayout.LayoutParams l0 = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            l0.bottomMargin = dp(10);
            LinearLayout.LayoutParams l1 = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            c0.setLayoutParams(l0);
            c1.setLayoutParams(l1);
        }
    }

    private void layoutHomeDevCards(boolean land) {
        homeDevRow.setOrientation(land ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        for (int i = 0; i < 3; i++) {
            View c = homeDevRow.getChildAt(i);
            if (land) {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
                if (i > 0) lp.leftMargin = dp(6);
                if (i < 2) lp.rightMargin = dp(6);
                c.setLayoutParams(lp);
            } else {
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
                if (i < 2) lp.bottomMargin = dp(8);
                c.setLayoutParams(lp);
            }
        }
    }

    // ==================== SEND PAGE ====================

    private void buildSendPage() {
        pageSend = new ScrollView(this);
        pageSend.setFillViewport(true);
        pageSend.setBackgroundColor(C_BG);

        LinearLayout outer = new LinearLayout(this);
        outer.setOrientation(LinearLayout.VERTICAL);
        outer.setPadding(dp(16), dp(16), dp(16), dp(16));

        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setGravity(Gravity.CENTER_HORIZONTAL);
        card.setBackground(roundBg(C_CARD, C_BLUE_BORDER, 2, 16));
        card.setPadding(dp(18), dp(18), dp(18), dp(18));

        txtSendPageTitle = new TextView(this);
        txtSendPageTitle.setTextColor(C_TEXT);
        txtSendPageTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
        txtSendPageTitle.setTypeface(Typeface.DEFAULT_BOLD);
        card.addView(txtSendPageTitle);

        txtSendDestLbl = new TextView(this);
        txtSendDestLbl.setTextColor(C_MUTED);
        txtSendDestLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtSendDestLbl.setPadding(0, dp(12), 0, dp(6));
        card.addView(txtSendDestLbl);

        LinearLayout ipRow = new LinearLayout(this);
        ipRow.setOrientation(LinearLayout.HORIZONTAL);
        ipRow.setGravity(Gravity.CENTER);
        editTargetIp = new EditText(this);
        editTargetIp.setText(prefs.getString("last_ip", ""));
        editTargetIp.setTextColor(C_BLUE_BORDER);
        editTargetIp.setHintTextColor(C_MUTED);
        editTargetIp.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        editTargetIp.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        editTargetIp.setGravity(Gravity.CENTER);
        editTargetIp.setSingleLine(true);
        editTargetIp.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        editTargetIp.setBackground(focusBg(C_INPUT, C_INPUT, C_BORDER, C_BLUE_BORDER, 10, 1));
        editTargetIp.setPadding(dp(12), dp(9), dp(12), dp(9));
        editTargetIp.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) {}
            @Override public void afterTextChanged(Editable s) {
                if (!updatingIpText) {
                    ipUserChosen = !s.toString().trim().isEmpty();
                }
            }
        });
        LinearLayout.LayoutParams etLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        etLp.rightMargin = dp(8);
        ipRow.addView(editTargetIp, etLp);

        btnSendDiscover = makeBtn(C_BTN_DARK, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 10);
        btnSendDiscover.setOnClickListener(v -> runDiscovery(false));
        ipRow.addView(btnSendDiscover);
        card.addView(ipRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        txtSendDiscStatus = new TextView(this);
        txtSendDiscStatus.setTextColor(C_MUTED);
        txtSendDiscStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtSendDiscStatus.setPadding(0, dp(6), 0, dp(4));
        card.addView(txtSendDiscStatus);

        sendChipsRow = new LinearLayout(this);
        sendChipsRow.setOrientation(LinearLayout.VERTICAL);
        sendChipsRow.setGravity(Gravity.CENTER);
        card.addView(sendChipsRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Resolution & FPS buttons row
        LinearLayout optRow = new LinearLayout(this);
        optRow.setOrientation(LinearLayout.HORIZONTAL);
        optRow.setGravity(Gravity.CENTER);
        optRow.setPadding(0, dp(10), 0, dp(4));
        txtSendResLbl = new TextView(this);
        txtSendResLbl.setTextColor(C_MUTED);
        txtSendResLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        btnSendRes = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnSendRes.setOnClickListener(v -> cycleResolution());
        txtSendFpsLbl = new TextView(this);
        txtSendFpsLbl.setTextColor(C_MUTED);
        txtSendFpsLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        btnSendFps = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnSendFps.setOnClickListener(v -> cycleFps());
        optRow.addView(txtSendResLbl);
        LinearLayout.LayoutParams rblp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rblp.leftMargin = dp(6);
        rblp.rightMargin = dp(14);
        optRow.addView(btnSendRes, rblp);
        optRow.addView(txtSendFpsLbl);
        LinearLayout.LayoutParams fblp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        fblp.leftMargin = dp(6);
        optRow.addView(btnSendFps, fblp);
        card.addView(optRow);

        // Quality SeekBar
        LinearLayout qRow = new LinearLayout(this);
        qRow.setOrientation(LinearLayout.HORIZONTAL);
        qRow.setPadding(0, dp(10), 0, dp(2));
        txtSendQualityLbl = new TextView(this);
        txtSendQualityLbl.setTextColor(C_TEXT);
        txtSendQualityLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtSendQualityLbl.setTypeface(Typeface.DEFAULT_BOLD);
        txtSendQualityVal = new TextView(this);
        txtSendQualityVal.setTextColor(C_BLUE_BORDER);
        txtSendQualityVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtSendQualityVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        qRow.addView(txtSendQualityLbl, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        qRow.addView(txtSendQualityVal);
        card.addView(qRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        seekQuality = new SeekBar(this);
        seekQuality.setMax(65);
        seekQuality.setProgress(Math.max(0, Math.min(65, ScreenCaptureService.quality - 30)));
        txtSendQualityVal.setText((seekQuality.getProgress() + 30) + "%");
        seekQuality.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar sb, int p, boolean fromUser) {
                int q = p + 30;
                ScreenCaptureService.quality = q;
                txtSendQualityVal.setText(q + "%");
                prefs.edit().putInt("quality", q).apply();
            }
            @Override public void onStartTrackingTouch(SeekBar sb) {}
            @Override public void onStopTrackingTouch(SeekBar sb) {}
        });
        card.addView(seekQuality, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Start / Stop button pair
        LinearLayout br = new LinearLayout(this);
        br.setOrientation(LinearLayout.HORIZONTAL);
        br.setGravity(Gravity.CENTER);
        br.setPadding(0, dp(16), 0, dp(6));
        btnSendStop = makeIconBtn(R.drawable.ic_stop, C_STOP_BG, C_STOP_ACTIVE, C_STOP_ACTIVE, C_STOP_FG, 13, 10, 18, 11);
        txtSendStopBtn = (TextView) btnSendStop.getTag();
        btnSendStop.setOnClickListener(v -> stopAndroidSender());
        btnSendStart = makeIconBtn(R.drawable.ic_signal, C_BLUE, C_BLUE_BORDER, C_BLUE_BORDER, Color.WHITE, 13, 10, 18, 11);
        txtSendStartBtn = (TextView) btnSendStart.getTag();
        btnSendStart.setOnClickListener(v -> startAndroidSender());
        LinearLayout.LayoutParams s1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        s1.rightMargin = dp(8);
        LinearLayout.LayoutParams s2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        s2.leftMargin = dp(8);
        br.addView(btnSendStop, s1);
        br.addView(btnSendStart, s2);
        card.addView(br, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        txtSendStatus = new TextView(this);
        txtSendStatus.setTextColor(C_MUTED);
        txtSendStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtSendStatus.setTypeface(Typeface.DEFAULT_BOLD);
        txtSendStatus.setGravity(Gravity.CENTER);
        txtSendStatus.setPadding(0, dp(8), 0, 0);
        card.addView(txtSendStatus);

        outer.addView(card, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        pageSend.addView(outer);
    }

    // ==================== RECEIVE PAGE ====================

    private void buildRecvPage() {
        pageRecv = new FrameLayout(this);
        pageRecv.setBackgroundColor(Color.BLACK);

        imgStream = new ImageView(this);
        imgStream.setScaleType(ImageView.ScaleType.FIT_CENTER);
        imgStream.setOnClickListener(v -> {
            if (recvStreaming) toggleFloatingMenu();
        });
        pageRecv.addView(imgStream, matchParent());

        recvWaitCard = new LinearLayout(this);
        recvWaitCard.setOrientation(LinearLayout.VERTICAL);
        recvWaitCard.setGravity(Gravity.CENTER_HORIZONTAL);
        recvWaitCard.setBackground(roundBg(C_CARD, C_TEAL_BORDER, 2, 18));
        recvWaitCard.setPadding(dp(26), dp(24), dp(26), dp(24));

        ImageView art = new ImageView(this);
        art.setImageResource(R.drawable.ui_cast_recv);
        recvWaitCard.addView(art, new LinearLayout.LayoutParams(dp(64), dp(64)));

        txtRecvWaitTitle = new TextView(this);
        txtRecvWaitTitle.setTextColor(C_TEAL_BORDER);
        txtRecvWaitTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
        txtRecvWaitTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtRecvWaitTitle.setGravity(Gravity.CENTER);
        txtRecvWaitTitle.setPadding(0, dp(10), 0, dp(8));
        recvWaitCard.addView(txtRecvWaitTitle);

        txtRecvWaitHint = new TextView(this);
        txtRecvWaitHint.setTextColor(C_MUTED);
        txtRecvWaitHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtRecvWaitHint.setGravity(Gravity.CENTER);
        txtRecvWaitHint.setPadding(0, 0, 0, dp(14));
        recvWaitCard.addView(txtRecvWaitHint);

        txtRecvIpBig = new TextView(this);
        txtRecvIpBig.setTextColor(C_BLUE_BORDER);
        txtRecvIpBig.setTextSize(TypedValue.COMPLEX_UNIT_SP, 28);
        txtRecvIpBig.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        txtRecvIpBig.setGravity(Gravity.CENTER);
        recvWaitCard.addView(txtRecvIpBig);

        txtRecvMeta = new TextView(this);
        txtRecvMeta.setTextColor(C_GOLD);
        txtRecvMeta.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtRecvMeta.setTypeface(Typeface.DEFAULT_BOLD);
        txtRecvMeta.setGravity(Gravity.CENTER);
        txtRecvMeta.setPadding(0, dp(8), 0, dp(6));
        recvWaitCard.addView(txtRecvMeta);

        txtOverlayHint = new TextView(this);
        txtOverlayHint.setTextColor(C_MUTED);
        txtOverlayHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtOverlayHint.setGravity(Gravity.CENTER);
        recvWaitCard.addView(txtOverlayHint);

        FrameLayout.LayoutParams wlp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        wlp.leftMargin = dp(20);
        wlp.rightMargin = dp(20);
        pageRecv.addView(recvWaitCard, wlp);

        btnFloatingHome = makeBtn(Color.parseColor("#CC121C30"), C_BLUE, C_TEAL_BORDER, C_TEXT, 12, 10);
        btnFloatingHome.setVisibility(View.GONE);
        btnFloatingHome.setOnClickListener(v -> showTab(TAB_HOME));
        FrameLayout.LayoutParams flp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.END);
        flp.topMargin = dp(16);
        flp.rightMargin = dp(16);
        pageRecv.addView(btnFloatingHome, flp);
    }

    // ==================== DEVICES PAGE ====================

    private void buildDevicesPage() {
        pageDevices = new ScrollView(this);
        pageDevices.setFillViewport(true);
        pageDevices.setBackgroundColor(C_BG);

        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(16), dp(16), dp(16), dp(16));

        LinearLayout hdr = new LinearLayout(this);
        hdr.setOrientation(LinearLayout.HORIZONTAL);
        hdr.setGravity(Gravity.CENTER_VERTICAL);
        txtDevPageTitle = new TextView(this);
        txtDevPageTitle.setTextColor(C_TEXT);
        txtDevPageTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        txtDevPageTitle.setTypeface(Typeface.DEFAULT_BOLD);
        hdr.addView(txtDevPageTitle, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        btnDevRefresh = makeBtn(C_BLUE, C_BLUE_BORDER, C_BLUE_BORDER, Color.WHITE, 12, 10);
        btnDevRefresh.setOnClickListener(v -> runDiscovery(false));
        hdr.addView(btnDevRefresh);
        wrap.addView(hdr);

        txtDevPageHint = new TextView(this);
        txtDevPageHint.setTextColor(C_MUTED);
        txtDevPageHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtDevPageHint.setPadding(0, dp(6), 0, dp(12));
        wrap.addView(txtDevPageHint);

        devListContainer = new LinearLayout(this);
        devListContainer.setOrientation(LinearLayout.VERTICAL);
        wrap.addView(devListContainer);
        pageDevices.addView(wrap);
    }

    // ==================== HOTSPOT PAGE ====================

    private void buildHotspotPage() {
        pageHotspot = new ScrollView(this);
        pageHotspot.setFillViewport(true);
        pageHotspot.setBackgroundColor(C_BG);

        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(16), dp(14), dp(16), dp(16));

        // Controls card
        LinearLayout ctrl = new LinearLayout(this);
        ctrl.setOrientation(LinearLayout.VERTICAL);
        ctrl.setBackground(roundBg(C_CARD, C_BLUE_BORDER, 2, 16));
        ctrl.setPadding(dp(18), dp(16), dp(18), dp(16));

        LinearLayout hdr = new LinearLayout(this);
        hdr.setOrientation(LinearLayout.HORIZONTAL);
        hdr.setGravity(Gravity.CENTER_VERTICAL);
        ImageView ic = new ImageView(this);
        ic.setImageResource(R.drawable.nav_hotspot_on);
        LinearLayout.LayoutParams iclp = new LinearLayout.LayoutParams(dp(24), dp(24));
        iclp.rightMargin = dp(8);
        hdr.addView(ic, iclp);
        txtHsTitle = new TextView(this);
        txtHsTitle.setTextColor(C_TEXT);
        txtHsTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        txtHsTitle.setTypeface(Typeface.DEFAULT_BOLD);
        hdr.addView(txtHsTitle, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        ctrl.addView(hdr);

        txtHsSub = new TextView(this);
        txtHsSub.setTextColor(C_MUTED);
        txtHsSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHsSub.setPadding(0, dp(6), 0, dp(4));
        ctrl.addView(txtHsSub);

        txtHsNote = new TextView(this);
        txtHsNote.setTextColor(C_GOLD);
        txtHsNote.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtHsNote.setBackground(roundBg(C_INPUT, C_BORDER, 1, 8));
        txtHsNote.setPadding(dp(10), dp(8), dp(10), dp(8));
        LinearLayout.LayoutParams noteLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        noteLp.bottomMargin = dp(10);
        ctrl.addView(txtHsNote, noteLp);

        txtHsSsidLbl = new TextView(this);
        txtHsSsidLbl.setTextColor(C_TEXT);
        txtHsSsidLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHsSsidLbl.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams ssidLblLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ssidLblLp.bottomMargin = dp(4);
        ctrl.addView(txtHsSsidLbl, ssidLblLp);

        editHsSsid = new EditText(this);
        editHsSsid.setSingleLine(true);
        editHsSsid.setHint("DIRECT-NS-ScrCast");
        editHsSsid.setTextColor(C_BLUE_BORDER);
        editHsSsid.setHintTextColor(C_MUTED);
        editHsSsid.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        editHsSsid.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        editHsSsid.setText(prefs.getString("hs_ssid", "DIRECT-NS-ScrCast"));
        editHsSsid.setBackground(roundBg(C_INPUT, C_BORDER, 1, 8));
        editHsSsid.setPadding(dp(12), dp(9), dp(12), dp(9));
        LinearLayout.LayoutParams ssidEdLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ssidEdLp.bottomMargin = dp(8);
        ctrl.addView(editHsSsid, ssidEdLp);

        txtHsPassLbl = new TextView(this);
        txtHsPassLbl.setTextColor(C_TEXT);
        txtHsPassLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHsPassLbl.setTypeface(Typeface.DEFAULT_BOLD);
        LinearLayout.LayoutParams passLblLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        passLblLp.bottomMargin = dp(4);
        ctrl.addView(txtHsPassLbl, passLblLp);

        editHsPass = new EditText(this);
        editHsPass.setSingleLine(true);
        editHsPass.setHint("12345678");
        editHsPass.setTextColor(C_GOLD);
        editHsPass.setHintTextColor(C_MUTED);
        editHsPass.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        editHsPass.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        editHsPass.setText(prefs.getString("hs_pass", "12345678"));
        editHsPass.setBackground(roundBg(C_INPUT, C_BORDER, 1, 8));
        editHsPass.setPadding(dp(12), dp(9), dp(12), dp(9));
        LinearLayout.LayoutParams passEdLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        passEdLp.bottomMargin = dp(12);
        ctrl.addView(editHsPass, passEdLp);

        btnHsToggle = makeIconBtn(R.drawable.ic_signal, C_TEAL, C_TEAL_BORDER, C_TEAL_BORDER, Color.WHITE, 14, 10, 18, 11);
        txtHsToggle = (TextView) btnHsToggle.getTag();
        btnHsToggle.setOnClickListener(v -> toggleHotspot());
        ctrl.addView(btnHsToggle, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        btnHsSys = makeBtn(C_BTN_DARK, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 10);
        btnHsSys.setOnClickListener(v -> applyCustomHotspot());
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        slp.topMargin = dp(8);
        ctrl.addView(btnHsSys, slp);

        txtHsStatus = new TextView(this);
        txtHsStatus.setTextColor(C_MUTED);
        txtHsStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHsStatus.setTypeface(Typeface.DEFAULT_BOLD);
        txtHsStatus.setGravity(Gravity.CENTER);
        txtHsStatus.setPadding(0, dp(10), 0, 0);
        ctrl.addView(txtHsStatus);

        wrap.addView(ctrl);

        // Credentials card (large & readable on X7 projector)
        LinearLayout cred = new LinearLayout(this);
        cred.setOrientation(LinearLayout.VERTICAL);
        cred.setGravity(Gravity.CENTER_HORIZONTAL);
        cred.setBackground(roundBg(C_CARD, C_TEAL_BORDER, 2, 16));
        cred.setPadding(dp(18), dp(16), dp(18), dp(16));
        LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        clp.topMargin = dp(12);

        txtHsCredTitle = new TextView(this);
        txtHsCredTitle.setTextColor(C_TEAL_BORDER);
        txtHsCredTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        txtHsCredTitle.setTypeface(Typeface.DEFAULT_BOLD);
        cred.addView(txtHsCredTitle);

        txtHsSsidVal = new TextView(this);
        txtHsSsidVal.setTextColor(C_TEXT);
        txtHsSsidVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        txtHsSsidVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        txtHsSsidVal.setGravity(Gravity.CENTER);
        txtHsSsidVal.setPadding(0, dp(10), 0, dp(4));
        cred.addView(txtHsSsidVal);

        txtHsPassVal = new TextView(this);
        txtHsPassVal.setTextColor(C_GOLD);
        txtHsPassVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        txtHsPassVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        txtHsPassVal.setGravity(Gravity.CENTER);
        txtHsPassVal.setPadding(0, 0, 0, dp(6));
        cred.addView(txtHsPassVal);

        txtHsIpVal = new TextView(this);
        txtHsIpVal.setTextColor(C_BLUE_BORDER);
        txtHsIpVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        txtHsIpVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        txtHsIpVal.setGravity(Gravity.CENTER);
        txtHsIpVal.setPadding(0, 0, 0, dp(8));
        cred.addView(txtHsIpVal);

        txtHsSteps = new TextView(this);
        txtHsSteps.setTextColor(C_MUTED);
        txtHsSteps.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHsSteps.setGravity(Gravity.CENTER);
        txtHsSteps.setPadding(0, 0, 0, dp(12));
        cred.addView(txtHsSteps);

        LinearLayout actRow = new LinearLayout(this);
        actRow.setOrientation(LinearLayout.HORIZONTAL);
        btnHsGoRecv = makeBtn(C_TEAL, C_TEAL_BORDER, C_TEAL_BORDER, Color.WHITE, 12, 9);
        btnHsGoRecv.setOnClickListener(v -> showTab(TAB_RECV));
        btnHsGoSend = makeBtn(C_BLUE, C_BLUE_BORDER, C_BLUE_BORDER, Color.WHITE, 12, 9);
        btnHsGoSend.setOnClickListener(v -> showTab(TAB_SEND));
        LinearLayout.LayoutParams a1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        a1.rightMargin = dp(6);
        LinearLayout.LayoutParams a2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        a2.leftMargin = dp(6);
        actRow.addView(btnHsGoRecv, a1);
        actRow.addView(btnHsGoSend, a2);
        cred.addView(actRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        wrap.addView(cred, clp);
        pageHotspot.addView(wrap);
    }

    private boolean validateHotspotInputs(String ssid, String pass) {
        if (ssid.isEmpty() || ssid.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 32) {
            Toast.makeText(this, I18n.get(lang, "hs_bad_ssid"), Toast.LENGTH_LONG).show();
            return false;
        }
        if (pass.length() < 8 || pass.length() > 63) {
            Toast.makeText(this, I18n.get(lang, "hs_bad_pass"), Toast.LENGTH_LONG).show();
            return false;
        }
        return true;
    }

    private void toggleHotspot() {
        if (hotspotManager.isActive() || hsStarting) {
            hsStarting = false;
            hsErrorKey = "";
            hsErrorDetail = "";
            ipUserChosen = false;
            hotspotManager.stop();
            refreshHotspotUi();
            refreshHeaderNetPill();
            return;
        }
        if (!HotspotManager.isSupported()) {
            hsErrorKey = "hotspot_err_api";
            hsErrorDetail = "";
            refreshHotspotUi();
            return;
        }
        String ssid = editHsSsid.getText().toString().trim();
        String pass = editHsPass.getText().toString();
        if (!validateHotspotInputs(ssid, pass)) {
            return;
        }
        prefs.edit().putString("hs_ssid", ssid).putString("hs_pass", pass).apply();
        if (Build.VERSION.SDK_INT >= 23) {
            String[] perms = HotspotManager.requiredPermissions();
            List<String> missing = new ArrayList<>();
            for (String p : perms) {
                if (checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED) {
                    missing.add(p);
                }
            }
            if (!missing.isEmpty()) {
                hsStarting = true;
                refreshHotspotUi();
                requestPermissions(missing.toArray(new String[0]), REQ_HOTSPOT_PERM);
                return;
            }
        }
        startHotspotNow();
    }

    private void applyCustomHotspot() {
        String ssid = editHsSsid.getText().toString().trim();
        String pass = editHsPass.getText().toString();
        if (!validateHotspotInputs(ssid, pass)) {
            return;
        }
        prefs.edit().putString("hs_ssid", ssid).putString("hs_pass", pass).apply();
        boolean ok = HotspotManager.tryApplyCustomConfig(this, ssid, pass);
        if (!ok) {
            try {
                android.content.ClipboardManager cm = (android.content.ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                if (cm != null) {
                    cm.setPrimaryClip(android.content.ClipData.newPlainText("pass", pass));
                }
            } catch (Exception ignored) {}
        }
        Toast.makeText(this, I18n.get(lang, ok ? "hs_applied" : "hs_manual") + "\n" + ssid + " / " + pass, Toast.LENGTH_LONG).show();
        HotspotManager.openSystemHotspotSettings(this);
    }

    private void startHotspotNow() {
        String ssid = editHsSsid.getText().toString().trim();
        String pass = editHsPass.getText().toString();
        if (!validateHotspotInputs(ssid, pass)) {
            hsStarting = false;
            refreshHotspotUi();
            return;
        }
        prefs.edit().putString("hs_ssid", ssid).putString("hs_pass", pass).apply();
        hsStarting = true;
        hsErrorKey = "";
        hsErrorDetail = "";
        refreshHotspotUi();
        hotspotManager.start(this, uiHandler, ssid, pass, (active, outSsid, outPass, errKey, detail) -> uiHandler.post(() -> {
            hsStarting = false;
            hsErrorKey = errKey != null ? errKey : "";
            hsErrorDetail = detail != null ? detail : "";
            ipUserChosen = false;
            refreshHotspotUi();
            refreshHeaderNetPill();
            if (active) {
                // SoftAP IP may take a moment to be assigned by Android
                uiHandler.postDelayed(() -> {
                    refreshHotspotUi();
                    refreshHeaderNetPill();
                }, 1200);
                uiHandler.postDelayed(() -> {
                    refreshHotspotUi();
                    refreshHeaderNetPill();
                }, 2600);
            }
        }));
    }

    private void refreshHotspotUi() {
        if (txtHsStatus == null) return;
        boolean active = hotspotManager.isActive();
        boolean editable = !(active || hsStarting);
        if (editHsSsid != null) editHsSsid.setEnabled(editable);
        if (editHsPass != null) editHsPass.setEnabled(editable);
        if (active || hsStarting) {
            txtHsToggle.setText(I18n.get(lang, "hotspot_stop"));
            btnHsToggle.setBackground(focusBg(C_STOP_ACTIVE, C_STOP_ACTIVE, C_STOP_ACTIVE, C_GOLD, 10, 1));
        } else {
            txtHsToggle.setText(I18n.get(lang, "hotspot_start"));
            btnHsToggle.setBackground(focusBg(C_TEAL, C_TEAL_BORDER, C_TEAL_BORDER, C_GOLD, 10, 1));
        }

        if (active) {
            if (!hotspotManager.isCustomApplied()) {
                txtHsStatus.setTextColor(C_GOLD);
                txtHsStatus.setText("● " + I18n.get(lang, "hotspot_status_active") + "\n" + I18n.get(lang, "hs_fallback_auto"));
            } else {
                txtHsStatus.setTextColor(C_NET_GREEN);
                txtHsStatus.setText("● " + I18n.get(lang, "hotspot_status_active"));
            }
        } else if (hsStarting) {
            txtHsStatus.setTextColor(C_GOLD);
            txtHsStatus.setText(I18n.get(lang, "hotspot_status_starting"));
        } else if (!hsErrorKey.isEmpty()) {
            txtHsStatus.setTextColor(C_STOP_FG);
            String msg = I18n.get(lang, hsErrorKey);
            if (!hsErrorDetail.isEmpty()) msg += " " + hsErrorDetail;
            txtHsStatus.setText(msg);
        } else {
            txtHsStatus.setTextColor(C_MUTED);
            txtHsStatus.setText(I18n.get(lang, "hotspot_status_idle"));
        }

        String ssid = active && !hotspotManager.getSsid().isEmpty() ? hotspotManager.getSsid() : "—";
        String pw = active && !hotspotManager.getPass().isEmpty() ? hotspotManager.getPass() : "—";
        if (txtHsSsidLbl != null) txtHsSsidLbl.setText(I18n.get(lang, "hotspot_ssid"));
        if (txtHsPassLbl != null) txtHsPassLbl.setText(I18n.get(lang, "hotspot_pass"));
        txtHsSsidVal.setText(I18n.get(lang, "hotspot_ssid") + ": " + ssid);
        txtHsPassVal.setText(I18n.get(lang, "hotspot_pass") + ": " + pw);
        txtHsIpVal.setText("IP: " + localIpsText() + "  •  " + I18n.get(lang, "port") + ": " + STREAM_PORT);
    }

    // ==================== ABOUT & SETTINGS PAGE ====================

    private void buildSettingsPage() {
        pageSettings = new ScrollView(this);
        pageSettings.setFillViewport(true);
        pageSettings.setBackgroundColor(C_BG);

        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(16), dp(16), dp(16), dp(16));

        // About Card FIRST so opening "حول البرنامج" immediately shows photo, text, icon, email, Facebook
        LinearLayout aboutCard = new LinearLayout(this);
        aboutCard.setOrientation(LinearLayout.VERTICAL);
        aboutCard.setGravity(Gravity.CENTER_HORIZONTAL);
        aboutCard.setBackground(roundBg(C_CARD, C_BLUE_BORDER, 1, 14));
        aboutCard.setPadding(dp(18), dp(18), dp(18), dp(18));

        txtAboutTitle = new TextView(this);
        txtAboutTitle.setTextColor(C_TEXT);
        txtAboutTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        txtAboutTitle.setTypeface(Typeface.DEFAULT_BOLD);
        aboutCard.addView(txtAboutTitle);

        ImageView abPhoto = new ImageView(this);
        abPhoto.setImageResource(R.drawable.about_photo);
        abPhoto.setScaleType(ImageView.ScaleType.FIT_CENTER);
        LinearLayout.LayoutParams aplp = new LinearLayout.LayoutParams(dp(116), dp(116));
        aplp.topMargin = dp(10);
        aplp.bottomMargin = dp(10);
        aboutCard.addView(abPhoto, aplp);

        txtAboutText = new TextView(this);
        txtAboutText.setTextColor(C_TEXT);
        txtAboutText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtAboutText.setGravity(Gravity.CENTER);
        txtAboutText.setLineSpacing(dp(3), 1f);
        aboutCard.addView(txtAboutText);

        ImageView abIcon = new ImageView(this);
        abIcon.setImageResource(R.mipmap.ic_launcher);
        LinearLayout.LayoutParams ailp = new LinearLayout.LayoutParams(dp(72), dp(72));
        ailp.topMargin = dp(14);
        ailp.bottomMargin = dp(6);
        aboutCard.addView(abIcon, ailp);

        TextView abEmail = new TextView(this);
        abEmail.setText(I18n.APP_EMAIL);
        abEmail.setTextColor(C_GOLD);
        abEmail.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        abEmail.setTypeface(Typeface.DEFAULT_BOLD);
        aboutCard.addView(abEmail);

        txtAboutFb = new TextView(this);
        txtAboutFb.setTextColor(C_BLUE_BORDER);
        txtAboutFb.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtAboutFb.setTypeface(Typeface.DEFAULT_BOLD);
        txtAboutFb.setPadding(0, dp(3), 0, dp(6));
        aboutCard.addView(txtAboutFb);

        txtAboutMeta = new TextView(this);
        txtAboutMeta.setTextColor(C_MUTED);
        txtAboutMeta.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtAboutMeta.setGravity(Gravity.CENTER);
        aboutCard.addView(txtAboutMeta);

        wrap.addView(aboutCard, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Settings Card BELOW About Card (language, resolution, FPS remain accessible)
        LinearLayout setCard = new LinearLayout(this);
        setCard.setOrientation(LinearLayout.VERTICAL);
        setCard.setBackground(roundBg(C_CARD, C_BORDER, 1, 14));
        setCard.setPadding(dp(18), dp(16), dp(18), dp(16));
        LinearLayout.LayoutParams scLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        scLp.topMargin = dp(14);

        txtSetTitle = new TextView(this);
        txtSetTitle.setTextColor(C_TEXT);
        txtSetTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        txtSetTitle.setTypeface(Typeface.DEFAULT_BOLD);
        setCard.addView(txtSetTitle);

        txtSetLangLbl = new TextView(this);
        txtSetLangLbl.setTextColor(C_MUTED);
        txtSetLangLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtSetLangLbl.setPadding(0, dp(10), 0, dp(6));
        setCard.addView(txtSetLangLbl);

        LinearLayout lr = new LinearLayout(this);
        lr.setOrientation(LinearLayout.HORIZONTAL);
        btnLangAr = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnLangAr.setText("العربية");
        btnLangAr.setOnClickListener(v -> setLanguage("ar"));
        btnLangEn = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnLangEn.setText("English");
        btnLangEn.setOnClickListener(v -> setLanguage("en"));
        btnLangFr = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnLangFr.setText("Français");
        btnLangFr.setOnClickListener(v -> setLanguage("fr"));
        LinearLayout.LayoutParams lbLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lbLp.rightMargin = dp(6);
        LinearLayout.LayoutParams lbLp2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lbLp2.leftMargin = dp(3);
        lbLp2.rightMargin = dp(3);
        LinearLayout.LayoutParams lbLp3 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lbLp3.leftMargin = dp(6);
        lr.addView(btnLangAr, lbLp);
        lr.addView(btnLangEn, lbLp2);
        lr.addView(btnLangFr, lbLp3);
        setCard.addView(lr, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        LinearLayout defRow = new LinearLayout(this);
        defRow.setOrientation(LinearLayout.HORIZONTAL);
        defRow.setGravity(Gravity.CENTER_VERTICAL);
        defRow.setPadding(0, dp(14), 0, 0);
        txtSetResLbl = new TextView(this);
        txtSetResLbl.setTextColor(C_MUTED);
        txtSetResLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        btnSetRes = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnSetRes.setOnClickListener(v -> cycleResolution());
        txtSetFpsLbl = new TextView(this);
        txtSetFpsLbl.setTextColor(C_MUTED);
        txtSetFpsLbl.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        btnSetFps = makeBtn(C_INPUT, C_NAV_ACTIVE, C_BORDER, C_TEXT, 12, 8);
        btnSetFps.setOnClickListener(v -> cycleFps());
        defRow.addView(txtSetResLbl);
        LinearLayout.LayoutParams srlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        srlp.leftMargin = dp(6);
        srlp.rightMargin = dp(14);
        defRow.addView(btnSetRes, srlp);
        defRow.addView(txtSetFpsLbl);
        LinearLayout.LayoutParams sflp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sflp.leftMargin = dp(6);
        defRow.addView(btnSetFps, sflp);
        setCard.addView(defRow);
        wrap.addView(setCard, scLp);

        pageSettings.addView(wrap);
    }

    // ==================== STATE & LANGUAGE ====================

    private void cycleResolution() {
        int cur = ScreenCaptureService.targetResHeight;
        int next = (cur == 720) ? 1080 : (cur == 1080 ? 0 : 720);
        ScreenCaptureService.targetResHeight = next;
        prefs.edit().putInt("res", next).apply();
        refreshStreamUi();
    }

    private void cycleFps() {
        int cur = ScreenCaptureService.targetFps;
        int next = (cur == 15) ? 20 : (cur == 20 ? 30 : 15);
        ScreenCaptureService.targetFps = next;
        prefs.edit().putInt("fps", next).apply();
        refreshStreamUi();
    }

    private String resLabel() {
        int r = ScreenCaptureService.targetResHeight;
        return r == 720 ? "720p HD" : (r == 1080 ? "1080p Full HD" : I18n.get(lang, "res_original"));
    }

    private void setLanguage(String newLang) {
        lang = newLang;
        prefs.edit().putString("lang", lang).apply();
        arrangeBodyLayout();
        applyLanguage();
    }

    private void refreshHeaderNetPill() {
        List<String> ips = getLocalIpv4List();
        String mainIp = ips.isEmpty() ? "—" : ips.get(0);
        if (hotspotManager.isActive()) {
            String ssid = hotspotManager.getSsid();
            txtNetPill.setText(I18n.get(lang, "hotspot_badge_active") + " • " + (ssid.isEmpty() ? mainIp : ssid));
        } else {
            txtNetPill.setText(I18n.get(lang, ips.isEmpty() ? "net_none" : "net_ok") + " • " + mainIp);
        }
    }

    private void applyLanguage() {
        txtSubtitle.setText(I18n.get(lang, "subtitle"));
        txtExitBtn.setText(I18n.get(lang, "exit"));
        txtQuickBtn.setText(I18n.get(lang, "quick_connect"));
        refreshHeaderNetPill();

        String[] navKeys = {"nav_home", "nav_send", "nav_recv", "nav_devices", "nav_hotspot", "nav_settings"};
        for (int i = 0; i < 6; i++) {
            navLabels[i].setText(I18n.get(lang, navKeys[i]));
        }
        refreshNavStyles();

        txtHomeSendTitle.setText(I18n.get(lang, "send_title"));
        txtHomeRecvTitle.setText(I18n.get(lang, "recv_title"));
        txtHomeDestLabel.setText(I18n.get(lang, "destination") + ": ");
        txtHomeRecv.setText(I18n.get(lang, "start_recv"));
        txtQSettingsLbl.setText(I18n.get(lang, "quick_settings") + ":");
        txtConnHdr.setText(I18n.get(lang, "connected_devices"));
        txtConnHdr.setGravity(I18n.isRtl(lang) ? Gravity.END : Gravity.START);

        txtSendPageTitle.setText(I18n.get(lang, "send_title"));
        txtSendDestLbl.setText(I18n.get(lang, "destination") + ":");
        editTargetIp.setHint(I18n.get(lang, "dest_hint"));
        btnSendDiscover.setText(I18n.get(lang, "discover_btn"));
        txtSendResLbl.setText(I18n.get(lang, "resolution") + ":");
        txtSendFpsLbl.setText(I18n.get(lang, "stream_speed") + ":");
        txtSendQualityLbl.setText(I18n.get(lang, "quality") + ":");

        txtRecvWaitTitle.setText(I18n.get(lang, "recv_waiting_title"));
        txtRecvWaitHint.setText(I18n.get(lang, "recv_waiting_hint"));
        txtRecvIpBig.setText(localIpsText());
        txtRecvMeta.setText(I18n.get(lang, "device_label") + ": " + deviceModel() + "  •  " + I18n.get(lang, "port") + ": " + STREAM_PORT);
        txtOverlayHint.setText(I18n.get(lang, "overlay_hint"));
        btnFloatingHome.setText(I18n.get(lang, "back_home"));

        txtDevPageTitle.setText(I18n.get(lang, "devices_title"));
        txtDevPageHint.setText(I18n.get(lang, "devices_hint"));
        btnDevRefresh.setText(I18n.get(lang, "refresh"));
        renderDevicesList();

        txtHsTitle.setText(I18n.get(lang, "hotspot_title"));
        txtHsSub.setText(I18n.get(lang, "hotspot_subtitle"));
        txtHsNote.setText(I18n.get(lang, "hotspot_note_android"));
        txtHsSsidLbl.setText(I18n.get(lang, "hotspot_ssid"));
        txtHsPassLbl.setText(I18n.get(lang, "hotspot_pass"));
        btnHsSys.setText(I18n.get(lang, "hotspot_sys_btn"));
        txtHsCredTitle.setText(I18n.get(lang, "hotspot_badge_active"));
        txtHsSteps.setText(I18n.get(lang, "hotspot_steps"));
        btnHsGoRecv.setText(I18n.get(lang, "nav_recv"));
        btnHsGoSend.setText(I18n.get(lang, "nav_send"));
        refreshHotspotUi();

        txtSetTitle.setText(I18n.get(lang, "settings_title"));
        txtSetLangLbl.setText(I18n.get(lang, "language"));
        txtSetResLbl.setText(I18n.get(lang, "resolution") + ":");
        txtSetFpsLbl.setText(I18n.get(lang, "stream_speed") + ":");
        txtAboutTitle.setText(I18n.get(lang, "about"));
        txtAboutText.setText(I18n.get(lang, "about_text"));
        txtAboutFb.setText(I18n.get(lang, "about_fb"));
        txtAboutMeta.setText(I18n.get(lang, "version") + ": " + I18n.APP_VERSION
                + "\n" + I18n.get(lang, "device_label") + ": " + deviceModel()
                + "\n" + I18n.get(lang, "ip_label") + ": " + localIpsText());

        styleLangBtn(btnLangAr, "ar".equals(lang));
        styleLangBtn(btnLangEn, "en".equals(lang));
        styleLangBtn(btnLangFr, "fr".equals(lang));

        txtFooter.setText(I18n.get(lang, "version") + " " + I18n.APP_VERSION + "  •  " + I18n.APP_NAME + "  •  " + I18n.get(lang, "footer_ready"));

        refreshStreamUi();
        refreshDeviceCards();
    }

    private void styleLangBtn(Button b, boolean active) {
        b.setBackground(focusBg(active ? C_BLUE : C_INPUT, C_NAV_ACTIVE, active ? C_BLUE_BORDER : C_BORDER, C_GOLD, 8, 1));
        b.setTextColor(active ? Color.WHITE : C_TEXT);
    }

    private void refreshNavStyles() {
        int[] on = {
                R.drawable.nav_home_on, R.drawable.nav_send_on, R.drawable.nav_recv_on,
                R.drawable.nav_devices_on, R.drawable.nav_hotspot_on, R.drawable.nav_settings_on
        };
        int[] off = {
                R.drawable.nav_home, R.drawable.nav_send, R.drawable.nav_recv,
                R.drawable.nav_devices, R.drawable.nav_hotspot, R.drawable.nav_settings
        };
        for (int i = 0; i < 6; i++) {
            boolean active = i == currentTab;
            navItems[i].setBackground(focusBg(active ? C_NAV_ACTIVE : C_SURFACE, C_NAV_ACTIVE, active ? C_BORDER : C_SURFACE, C_GOLD, 10, active ? 1 : 0));
            navIcons[i].setImageResource(active ? on[i] : off[i]);
            navLabels[i].setTextColor(active ? C_TEXT : C_MUTED);
        }
    }

    private void showTab(int tab) {
        if (currentTab == TAB_RECV && tab != TAB_RECV) {
            disconnectActiveClient();
            hideFloatingMenu();
        }
        currentTab = tab;
        pageHome.setVisibility(tab == TAB_HOME ? View.VISIBLE : View.GONE);
        pageSend.setVisibility(tab == TAB_SEND ? View.VISIBLE : View.GONE);
        pageRecv.setVisibility(tab == TAB_RECV ? View.VISIBLE : View.GONE);
        pageDevices.setVisibility(tab == TAB_DEVICES ? View.VISIBLE : View.GONE);
        pageHotspot.setVisibility(tab == TAB_HOTSPOT ? View.VISIBLE : View.GONE);
        pageSettings.setVisibility(tab == TAB_SETTINGS ? View.VISIBLE : View.GONE);

        boolean fullRecv = (tab == TAB_RECV && recvStreaming);
        setChromeVisibility(!fullRecv);
        refreshNavStyles();

        if (tab == TAB_RECV) {
            txtRecvIpBig.setText(localIpsText());
            txtRecvWaitTitle.setText(I18n.get(lang, "recv_waiting_title"));
            if (!recvStreaming) {
                recvWaitCard.setVisibility(View.VISIBLE);
                imgStream.setImageDrawable(null);
            }
            if (!recvRunning && !ScreenCaptureService.isRunning) {
                startReceiver();
            }
        } else if (tab == TAB_DEVICES) {
            runDiscovery(false);
        } else if (tab == TAB_SEND) {
            if (!ScreenCaptureService.isRunning) {
                runDiscovery(true);
            }
        } else if (tab == TAB_HOTSPOT) {
            refreshHotspotUi();
        }
        refreshStreamUi();
        refreshDeviceCards();
    }

    private void setChromeVisibility(boolean visible) {
        int v = visible ? View.VISIBLE : View.GONE;
        headerBar.setVisibility(v);
        headerLine.setVisibility(v);
        navBar.setVisibility(v);
        navLine.setVisibility(v);
        footerBar.setVisibility(v);
        footerLine.setVisibility(v);
    }

    private void refreshStreamUi() {
        boolean sending = ScreenCaptureService.isRunning;
        String rl = resLabel();
        String fl = ScreenCaptureService.targetFps + " FPS";
        txtQRes.setText(rl);
        txtQFps.setText(fl);
        btnSendRes.setText(rl);
        btnSendFps.setText(fl);
        btnSetRes.setText(rl);
        btnSetFps.setText(fl);

        String savedIp = editTargetIp.getText().toString().trim();
        txtHomeDestVal.setText(savedIp.isEmpty() ? "—" : savedIp);
        txtHomeSendMeta.setText(I18n.get(lang, "resolution") + ": " + rl);

        txtHomeStart.setText(I18n.get(lang, sending ? "state_sending" : "start_stream"));
        txtSendStartBtn.setText(I18n.get(lang, sending ? "state_sending" : "start_stream"));
        txtHomeStop.setText(I18n.get(lang, "stop_stream"));
        txtSendStopBtn.setText(I18n.get(lang, "stop_stream"));
        btnHomeStop.setBackground(focusBg(sending ? C_STOP_ACTIVE : C_STOP_BG, C_STOP_ACTIVE, C_STOP_ACTIVE, C_GOLD, 10, 1));
        btnSendStop.setBackground(focusBg(sending ? C_STOP_ACTIVE : C_STOP_BG, C_STOP_ACTIVE, C_STOP_ACTIVE, C_GOLD, 10, 1));
        txtHomeStop.setTextColor(sending ? Color.WHITE : C_STOP_FG);
        txtSendStopBtn.setTextColor(sending ? Color.WHITE : C_STOP_FG);

        txtHomeRecvMeta.setText(I18n.get(lang, "port") + ": " + STREAM_PORT + "  •  " + I18n.get(lang, "waiting_conn"));

        if ("connecting".equals(senderState)) {
            txtSendStatus.setTextColor(C_GOLD);
            txtSendStatus.setText(I18n.get(lang, "status_connecting"));
        } else if ("streaming".equals(senderState)) {
            txtSendStatus.setTextColor(C_NET_GREEN);
            txtSendStatus.setText(I18n.get(lang, "status_streaming") + " (" + senderDetail + ")");
        } else if ("stopped".equals(senderState)) {
            txtSendStatus.setTextColor(C_MUTED);
            txtSendStatus.setText(I18n.get(lang, "status_stopped"));
        } else if ("perm_denied".equals(senderState)) {
            txtSendStatus.setTextColor(C_STOP_FG);
            txtSendStatus.setText(I18n.get(lang, "status_perm_denied"));
        } else if ("missing_ip".equals(senderState)) {
            txtSendStatus.setTextColor(C_GOLD);
            txtSendStatus.setText(I18n.get(lang, "err_missing_ip"));
        } else if ("error".equals(senderState)) {
            txtSendStatus.setTextColor(C_STOP_FG);
            txtSendStatus.setText(I18n.get(lang, "status_error") + " " + senderDetail);
        } else {
            txtSendStatus.setTextColor(C_MUTED);
            txtSendStatus.setText(I18n.get(lang, "status_ready"));
        }
    }

    private void refreshDeviceCards() {
        List<String> ips = getLocalIpv4List();
        String myIp = ips.isEmpty() ? "—" : ips.get(0);
        txtDevPcTitle.setText(I18n.get(lang, "this_device"));
        txtDevPcSub.setText(deviceModel() + " • " + myIp);
        dotPc.setBackground(roundBg(C_NET_GREEN, 0, 0, 6));

        String phoneIp = null, projIp = null;
        for (Map.Entry<String, String> e : discovered.entrySet()) {
            String low = e.getValue().toLowerCase();
            if (projIp == null && (low.contains("x7") || low.contains("proj") || low.contains("tv") || low.contains("box"))) {
                projIp = e.getKey();
            } else if (phoneIp == null) {
                phoneIp = e.getKey();
            }
        }
        txtDevPhoneTitle.setText(I18n.get(lang, "smartphone"));
        txtDevPhoneSub.setText(phoneIp != null ? I18n.get(lang, "state_ready") + " • " + phoneIp : I18n.get(lang, "state_ready"));
        dotPhone.setBackground(roundBg(phoneIp != null ? C_BLUE_BORDER : C_MUTED, 0, 0, 6));

        txtDevProjTitle.setText(I18n.get(lang, "projector"));
        txtDevProjSub.setText(projIp != null ? I18n.get(lang, "state_ready") + " • " + projIp : I18n.get(lang, "state_ready"));
        dotProj.setBackground(roundBg(projIp != null ? C_BLUE_BORDER : C_MUTED, 0, 0, 6));
    }

    // ==================== RECEIVER ENGINE ====================

    private void startReceiver() {
        stopReceiver();
        recvRunning = true;
        recvStreaming = false;
        new Thread(this::serveTcp, "NourRecvTcp").start();
        new Thread(this::serveUdp, "NourRecvUdp").start();
    }

    private void stopReceiver() {
        recvRunning = false;
        recvStreaming = false;
        Socket cs = activeClientSocket;
        activeClientSocket = null;
        if (cs != null) try { cs.close(); } catch (Exception ignored) {}
        ServerSocket ss = activeServerSocket;
        activeServerSocket = null;
        if (ss != null) try { ss.close(); } catch (Exception ignored) {}
        DatagramSocket ds = activeUdpSocket;
        activeUdpSocket = null;
        if (ds != null) try { ds.close(); } catch (Exception ignored) {}
    }

    private void disconnectActiveClient() {
        recvStreaming = false;
        Socket cs = activeClientSocket;
        activeClientSocket = null;
        if (cs != null) try { cs.close(); } catch (Exception ignored) {}
    }

    private void serveTcp() {
        while (recvRunning) {
            ServerSocket ss = null;
            try {
                ss = new ServerSocket();
                ss.setReuseAddress(true);
                ss.bind(new InetSocketAddress(STREAM_PORT));
                activeServerSocket = ss;
                while (recvRunning) {
                    Socket s = ss.accept();
                    activeClientSocket = s;
                    try {
                        s.setTcpNoDelay(true);
                        DataInputStream in = new DataInputStream(new BufferedInputStream(s.getInputStream(), 1 << 16));
                        recvStreaming = true;
                        uiHandler.post(() -> {
                            if (currentTab != TAB_RECV) {
                                showTab(TAB_RECV);
                            }
                            setChromeVisibility(false);
                            recvWaitCard.setVisibility(View.GONE);
                            hideFloatingMenu();
                        });
                        while (recvRunning) {
                            int len = in.readInt();
                            if (len <= 0 || len > MAX_FRAME_BYTES) break;
                            byte[] data = new byte[len];
                            in.readFully(data);
                            final Bitmap bm = BitmapFactory.decodeByteArray(data, 0, len);
                            if (bm != null) uiHandler.post(() -> imgStream.setImageBitmap(bm));
                        }
                    } catch (IOException ignored) {
                    } finally {
                        try { s.close(); } catch (Exception ignored) {}
                        if (activeClientSocket == s) activeClientSocket = null;
                        recvStreaming = false;
                        if (recvRunning) {
                            uiHandler.post(() -> {
                                if (currentTab == TAB_RECV) {
                                    hideFloatingMenu();
                                    setChromeVisibility(true);
                                    imgStream.setImageDrawable(null);
                                    txtRecvWaitTitle.setText(I18n.get(lang, "recv_disconnected"));
                                    txtRecvIpBig.setText(localIpsText());
                                    recvWaitCard.setVisibility(View.VISIBLE);
                                }
                            });
                        }
                    }
                }
            } catch (IOException ignored) {
                if (!recvRunning) break;
                try { Thread.sleep(800); } catch (InterruptedException ie) { break; }
            } finally {
                if (ss != null) try { ss.close(); } catch (Exception ignored) {}
                if (activeServerSocket == ss) activeServerSocket = null;
            }
        }
    }

    private void serveUdp() {
        byte[] reply = ("X7RECEIVER|" + deviceModel()).getBytes();
        while (recvRunning) {
            DatagramSocket ds = null;
            try {
                ds = new DatagramSocket(null);
                ds.setReuseAddress(true);
                ds.bind(new InetSocketAddress(DISCOVERY_PORT));
                activeUdpSocket = ds;
                byte[] buf = new byte[128];
                while (recvRunning) {
                    DatagramPacket p = new DatagramPacket(buf, buf.length);
                    ds.receive(p);
                    String msg = new String(p.getData(), 0, p.getLength(), "UTF-8").trim();
                    if ("X7DISCOVER".equals(msg)) {
                        ds.send(new DatagramPacket(reply, reply.length, p.getAddress(), p.getPort()));
                    }
                }
            } catch (Exception ignored) {
                if (!recvRunning) break;
                try { Thread.sleep(800); } catch (InterruptedException ie) { break; }
            } finally {
                if (ds != null) try { ds.close(); } catch (Exception ignored) {}
                if (activeUdpSocket == ds) activeUdpSocket = null;
            }
        }
    }

    // ==================== SENDER & DISCOVERY ====================

    private void setTargetIpProgrammatically(String ip) {
        updatingIpText = true;
        editTargetIp.setText(ip);
        prefs.edit().putString("last_ip", ip).apply();
        updatingIpText = false;
    }

    private boolean isSameSubnetAny(String targetIp, List<String> localIps) {
        if (targetIp == null) return false;
        String[] tp = targetIp.trim().split("\\.");
        if (tp.length != 4) return false;
        String tPrefix = tp[0] + "." + tp[1] + "." + tp[2] + ".";
        for (String lip : localIps) {
            if (lip == null || lip.startsWith("127.")) continue;
            String[] lp = lip.trim().split("\\.");
            if (lp.length == 4 && (lp[0] + "." + lp[1] + "." + lp[2] + ".").equals(tPrefix)) {
                return true;
            }
        }
        return false;
    }

    private void quickConnect() {
        String ip = editTargetIp.getText().toString().trim();
        List<String> localIps = getLocalIpv4List();
        boolean validCurrent = !ip.isEmpty() && (discovered.containsKey(ip) || isSameSubnetAny(ip, localIps));
        if (validCurrent) {
            startAndroidSender();
        } else if (!discovered.isEmpty()) {
            String first = discovered.keySet().iterator().next();
            ipUserChosen = false;
            setTargetIpProgrammatically(first);
            renderSendChips();
            startAndroidSender();
        } else {
            quickConnectPending = true;
            runDiscovery(false);
        }
    }

    private void startOrGoSend() {
        String ip = editTargetIp.getText().toString().trim();
        if (ip.isEmpty()) {
            showTab(TAB_SEND);
            return;
        }
        startAndroidSender();
    }

    private void startAndroidSender() {
        if (ScreenCaptureService.isRunning) return;
        String ip = editTargetIp.getText().toString().trim();
        if (!ip.isEmpty() && !discovered.isEmpty()
                && !discovered.containsKey(ip)
                && !isSameSubnetAny(ip, getLocalIpv4List())) {
            ip = discovered.keySet().iterator().next();
            ipUserChosen = false;
            setTargetIpProgrammatically(ip);
            renderSendChips();
        }
        if (ip.isEmpty()) {
            senderState = "missing_ip";
            showTab(TAB_SEND);
            refreshStreamUi();
            return;
        }
        pendingTargetIp = ip;
        prefs.edit().putString("last_ip", ip).apply();
        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        if (mpm == null) {
            senderState = "error";
            senderDetail = "MediaProjection unavailable";
            refreshStreamUi();
            return;
        }
        startActivityForResult(mpm.createScreenCaptureIntent(), REQ_MEDIA_PROJECTION);
    }

    private void stopAndroidSender() {
        if (ScreenCaptureService.isRunning) {
            stopService(new Intent(this, ScreenCaptureService.class));
        }
        senderState = "stopped";
        senderDetail = "";
        if (!recvRunning) {
            startReceiver();
        }
        refreshStreamUi();
        refreshDeviceCards();
    }

    private void runDiscovery(boolean silent) {
        if (!silent) {
            txtSendDiscStatus.setTextColor(C_BLUE_BORDER);
            txtSendDiscStatus.setText(I18n.get(lang, "discovering"));
            txtDevPageHint.setText(I18n.get(lang, "discovering"));
        }
        new Thread(() -> {
            Map<String, String> found = new LinkedHashMap<>();
            List<String> myIps = getLocalIpv4List();
            List<String> targets = broadcastTargets();
            DatagramSocket u = null;
            try {
                u = new DatagramSocket();
                u.setBroadcast(true);
                u.setSoTimeout(350);
                byte[] probe = "X7DISCOVER".getBytes("UTF-8");
                byte[] buf = new byte[256];
                long end = System.currentTimeMillis() + 2200L;
                long nextSend = 0L;
                while (System.currentTimeMillis() < end) {
                    long now = System.currentTimeMillis();
                    if (now >= nextSend) {
                        for (String tgt : targets) {
                            try {
                                u.send(new DatagramPacket(probe, probe.length, InetAddress.getByName(tgt), DISCOVERY_PORT));
                            } catch (Exception ignored) {}
                        }
                        nextSend = now + 600L;
                    }
                    try {
                        DatagramPacket resp = new DatagramPacket(buf, buf.length);
                        u.receive(resp);
                        String text = new String(resp.getData(), 0, resp.getLength(), "UTF-8").trim();
                        if (text.startsWith("X7RECEIVER")) {
                            String name = "Receiver";
                            int idx = text.indexOf('|');
                            if (idx >= 0 && idx + 1 < text.length()) name = text.substring(idx + 1).trim();
                            String ip = resp.getAddress().getHostAddress();
                            if (!myIps.contains(ip) && !found.containsKey(ip)) found.put(ip, name);
                        }
                    } catch (SocketTimeoutException ignored) {}
                }
            } catch (Exception ignored) {
            } finally {
                if (u != null) try { u.close(); } catch (Exception ignored) {}
            }
            uiHandler.post(() -> onDiscoveryDone(found));
        }, "NourDiscover").start();
    }

    private void renderSendChips() {
        sendChipsRow.removeAllViews();
        String cur = editTargetIp.getText().toString().trim();
        for (Map.Entry<String, String> e : discovered.entrySet()) {
            final String ip = e.getKey();
            boolean selected = !cur.isEmpty() && cur.equals(ip);
            Button chip = makeBtn(
                    selected ? C_BLUE : C_INPUT,
                    C_BLUE,
                    selected ? C_BLUE_BORDER : C_BORDER,
                    C_TEXT,
                    11,
                    8
            );
            chip.setText((selected ? "✓ " : "") + e.getValue() + "  (" + ip + ")");
            chip.setOnClickListener(v -> {
                ipUserChosen = true;
                setTargetIpProgrammatically(ip);
                renderSendChips();
                refreshStreamUi();
            });
            LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            clp.topMargin = dp(6);
            sendChipsRow.addView(chip, clp);
        }
    }

    private void onDiscoveryDone(Map<String, String> found) {
        discovered.clear();
        discovered.putAll(found);

        if (found.isEmpty()) {
            txtSendDiscStatus.setTextColor(C_MUTED);
            txtSendDiscStatus.setText(I18n.get(lang, "no_devices"));
            txtDevPageHint.setText(I18n.get(lang, "no_devices"));
        } else {
            txtSendDiscStatus.setTextColor(C_NET_GREEN);
            txtSendDiscStatus.setText(I18n.get(lang, "found_devices"));
            txtDevPageHint.setText(I18n.get(lang, "devices_hint"));
            String cur = editTargetIp.getText().toString().trim();
            List<String> localIps = getLocalIpv4List();
            String first = found.keySet().iterator().next();
            if (cur.isEmpty() || (!found.containsKey(cur) && (!ipUserChosen || !isSameSubnetAny(cur, localIps)))) {
                ipUserChosen = false;
                setTargetIpProgrammatically(first);
            }
        }
        renderSendChips();
        renderDevicesList();
        refreshDeviceCards();
        refreshStreamUi();

        if (quickConnectPending) {
            quickConnectPending = false;
            if (!found.isEmpty()) {
                startAndroidSender();
            } else {
                showTab(TAB_SEND);
            }
        }
    }

    private void renderDevicesList() {
        devListContainer.removeAllViews();
        if (discovered.isEmpty()) {
            TextView empty = new TextView(this);
            empty.setText(I18n.get(lang, "no_devices"));
            empty.setTextColor(C_MUTED);
            empty.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
            empty.setGravity(Gravity.CENTER);
            empty.setPadding(0, dp(24), 0, dp(24));
            devListContainer.addView(empty);
            return;
        }
        for (Map.Entry<String, String> e : discovered.entrySet()) {
            final String ip = e.getKey();
            String name = e.getValue();
            boolean isProj = name.toLowerCase().contains("x7") || name.toLowerCase().contains("proj") || name.toLowerCase().contains("tv");

            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setBackground(roundBg(C_CARD, C_BORDER, 1, 12));
            row.setPadding(dp(12), dp(10), dp(12), dp(10));

            ImageView iv = new ImageView(this);
            iv.setImageResource(isProj ? R.drawable.ic_projector : R.drawable.ic_phone);
            row.addView(iv, new LinearLayout.LayoutParams(dp(28), dp(28)));

            LinearLayout col = new LinearLayout(this);
            col.setOrientation(LinearLayout.VERTICAL);
            TextView nt = new TextView(this);
            nt.setText(name);
            nt.setTextColor(C_TEXT);
            nt.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
            nt.setTypeface(Typeface.DEFAULT_BOLD);
            TextView it = new TextView(this);
            it.setText(ip);
            it.setTextColor(C_BLUE_BORDER);
            it.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
            it.setTypeface(Typeface.MONOSPACE);
            col.addView(nt);
            col.addView(it);
            LinearLayout.LayoutParams colp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            colp.leftMargin = dp(10);
            colp.rightMargin = dp(10);
            row.addView(col, colp);

            Button pick = makeBtn(C_BLUE, C_BLUE_BORDER, C_BLUE_BORDER, Color.WHITE, 11, 8);
            pick.setText(I18n.get(lang, "select_device"));
            pick.setOnClickListener(v -> {
                editTargetIp.setText(ip);
                prefs.edit().putString("last_ip", ip).apply();
                showTab(TAB_HOME);
            });
            row.addView(pick);

            LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            rlp.bottomMargin = dp(8);
            devListContainer.addView(row, rlp);
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_MEDIA_PROJECTION) {
            if (resultCode == RESULT_OK && data != null) {
                stopReceiver();
                Intent svc = new Intent(this, ScreenCaptureService.class);
                svc.putExtra(ScreenCaptureService.EXTRA_RESULT_CODE, resultCode);
                svc.putExtra(ScreenCaptureService.EXTRA_RESULT_DATA, data);
                svc.putExtra(ScreenCaptureService.EXTRA_TARGET_IP, pendingTargetIp);
                svc.putExtra(ScreenCaptureService.EXTRA_LANG, lang);
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(svc);
                else startService(svc);
                senderState = "connecting";
                senderDetail = pendingTargetIp;
            } else {
                senderState = "perm_denied";
                senderDetail = "";
            }
            refreshStreamUi();
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_HOTSPOT_PERM) {
            boolean granted = grantResults != null && grantResults.length > 0;
            if (granted) {
                for (int r : grantResults) {
                    if (r != PackageManager.PERMISSION_GRANTED) {
                        granted = false;
                        break;
                    }
                }
            }
            if (granted) {
                startHotspotNow();
            } else {
                hsErrorKey = "hotspot_err_perm";
                hsErrorDetail = "";
                hsStarting = false;
                refreshHotspotUi();
            }
        }
    }

    private void toggleFloatingMenu() {
        if (btnFloatingHome.getVisibility() == View.VISIBLE) hideFloatingMenu();
        else {
            btnFloatingHome.setVisibility(View.VISIBLE);
            btnFloatingHome.requestFocus();
            uiHandler.removeCallbacks(hideOverlayTask);
            uiHandler.postDelayed(hideOverlayTask, 4000);
        }
    }

    private void hideFloatingMenu() {
        uiHandler.removeCallbacks(hideOverlayTask);
        if (btnFloatingHome != null) btnFloatingHome.setVisibility(View.GONE);
    }

    // ==================== HELPERS ====================

    private String deviceModel() {
        String m = Build.MODEL;
        return (m != null && !m.trim().isEmpty()) ? m.trim() : "Android";
    }

    private int ipPriority(String ip) {
        if (ip.startsWith("192.168.43.") || ip.startsWith("192.168.49.") || ip.startsWith("192.168.137.")) {
            return 0;
        }
        if (ip.startsWith("192.168.")) return 1;
        if (ip.startsWith("10.")) return 2;
        if (ip.startsWith("172.")) return 3;
        if (ip.startsWith("169.254.")) return 5;
        return 4;
    }

    private List<String> getLocalIpv4List() {
        List<String> out = new ArrayList<>();
        try {
            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                for (InetAddress addr : Collections.list(nif.getInetAddresses())) {
                    if (!addr.isLoopbackAddress() && addr instanceof Inet4Address) {
                        String ip = addr.getHostAddress();
                        if (ip != null && !out.contains(ip)) out.add(ip);
                    }
                }
            }
        } catch (Exception ignored) {}
        Collections.sort(out, (a, b) -> Integer.compare(ipPriority(a), ipPriority(b)));
        return out;
    }

    private String localIpsText() {
        List<String> ips = getLocalIpv4List();
        if (ips.isEmpty()) return "—";
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < ips.size(); i++) {
            if (i > 0) sb.append("  |  ");
            sb.append(ips.get(i));
        }
        return sb.toString();
    }

    private List<String> broadcastTargets() {
        List<String> targets = new ArrayList<>();
        targets.add("255.255.255.255");
        for (String ip : getLocalIpv4List()) {
            String[] parts = ip.split("\\.");
            if (parts.length == 4) {
                String b = parts[0] + "." + parts[1] + "." + parts[2] + ".255";
                if (!targets.contains(b)) targets.add(b);
                if (ip.startsWith("192.168.137.") || ip.startsWith("192.168.43.") || ip.startsWith("192.168.49.")) {
                    String gw = parts[0] + "." + parts[1] + "." + parts[2] + ".1";
                    if (!gw.equals(ip) && !targets.contains(gw)) targets.add(gw);
                }
            }
        }
        return targets;
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        boolean land = newConfig.orientation == Configuration.ORIENTATION_LANDSCAPE;
        arrangeBodyLayout();
        layoutHomeTopCards(land);
        layoutHomeDevCards(land);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (currentTab == TAB_RECV && recvStreaming) {
            if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER) {
                toggleFloatingMenu();
                return true;
            }
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    public void onBackPressed() {
        if (currentTab != TAB_HOME) {
            showTab(TAB_HOME);
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        stopReceiver();
        hideFloatingMenu();
        hotspotManager.stop();
        ScreenCaptureService.listener = null;
        super.onDestroy();
    }
}
