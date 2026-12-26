package com.x7.receiver;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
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
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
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

    private static final int VIEW_HOME = 0;
    private static final int VIEW_RECEIVER = 1;
    private static final int VIEW_SENDER = 2;

    // Midnight-slate palette matching Windows app
    private static final int C_BG = Color.parseColor("#0B1120");
    private static final int C_HEADER = Color.parseColor("#0F172A");
    private static final int C_CARD = Color.parseColor("#151F32");
    private static final int C_BORDER = Color.parseColor("#23324E");
    private static final int C_ACCENT = Color.parseColor("#38BDF8");
    private static final int C_ACCENT_DARK = Color.parseColor("#0284C7");
    private static final int C_EMERALD = Color.parseColor("#10B981");
    private static final int C_EMERALD_DARK = Color.parseColor("#059669");
    private static final int C_DANGER = Color.parseColor("#EF4444");
    private static final int C_GOLD = Color.parseColor("#FBBF24");
    private static final int C_TEXT = Color.parseColor("#F8FAFC");
    private static final int C_MUTED = Color.parseColor("#94A3B8");
    private static final int C_PILL = Color.parseColor("#1E293B");

    private SharedPreferences prefs;
    private String lang = "ar";
    private int currentView = VIEW_HOME;
    private final Handler uiHandler = new Handler(Looper.getMainLooper());
    private final Runnable hideOverlayTask = this::hideFloatingMenu;

    // Root & persistent header
    private LinearLayout rootLayout;
    private LinearLayout headerBar;
    private TextView txtHeaderTitle;
    private TextView txtHeaderBrand;
    private Button btnHome;
    private Button btnLangAr, btnLangEn, btnLangFr;
    private FrameLayout contentFrame;

    // Home view
    private ScrollView viewHome;
    private TextView txtHomeHeading, txtHomeSub, txtHomeFooter;
    private TextView txtRecvCardTitle, txtRecvCardDesc;
    private Button btnOpenRecv;
    private TextView txtSendCardTitle, txtSendCardDesc;
    private Button btnOpenSend;
    private LinearLayout cardsContainer;

    // Receiver view
    private FrameLayout viewReceiver;
    private ImageView imgStream;
    private LinearLayout recvWaitCard;
    private TextView txtRecvWaitTitle, txtRecvWaitHint, txtRecvIpBig, txtRecvMeta, txtOverlayHint;
    private Button btnFloatingHome;
    private volatile boolean recvRunning = false;
    private volatile boolean recvStreaming = false;
    private volatile ServerSocket activeServerSocket;
    private volatile Socket activeClientSocket;
    private volatile DatagramSocket activeUdpSocket;
    private Thread recvTcpThread, recvUdpThread;

    // Sender view
    private ScrollView viewSender;
    private TextView txtSendHeading, txtTargetIpLabel, txtDiscStatus;
    private EditText editTargetIp;
    private Button btnDiscover, btnStartSend;
    private LinearLayout chipsRow;
    private TextView txtQualityLabel, txtQualityVal, txtScaleLabel, txtScaleVal, txtSendStatus;
    private SeekBar seekQuality, seekScale;
    private String senderState = "ready";
    private String senderDetail = "";
    private String pendingTargetIp = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        prefs = getSharedPreferences("x7_prefs", Context.MODE_PRIVATE);
        lang = prefs.getString("lang", "ar");
        if (!"ar".equals(lang) && !"en".equals(lang) && !"fr".equals(lang)) {
            lang = "ar";
        }
        ScreenCaptureService.quality = prefs.getInt("quality", 65);
        ScreenCaptureService.scalePercent = prefs.getInt("scale", 70);

        ScreenCaptureService.listener = (state, detail) -> uiHandler.post(() -> {
            senderState = state;
            senderDetail = detail != null ? detail : "";
            refreshSenderStatus();
        });

        buildUi();
        applyLanguage();
        showView(VIEW_HOME);
    }

    private int dp(int value) {
        return Math.round(TypedValue.applyDimension(
                TypedValue.COMPLEX_UNIT_DIP, value, getResources().getDisplayMetrics()));
    }

    private GradientDrawable roundBg(int fill, int stroke, int strokeDp, int radiusDp) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(fill);
        d.setCornerRadius(dp(radiusDp));
        if (strokeDp > 0) {
            d.setStroke(dp(strokeDp), stroke);
        }
        return d;
    }

    private StateListDrawable focusableBg(int normalFill, int pressedFill, int borderColor, int focusBorder, int radiusDp, int strokeDp) {
        StateListDrawable s = new StateListDrawable();
        s.addState(new int[]{android.R.attr.state_pressed}, roundBg(pressedFill, focusBorder, Math.max(2, strokeDp + 1), radiusDp));
        s.addState(new int[]{android.R.attr.state_focused}, roundBg(pressedFill, focusBorder, Math.max(3, strokeDp + 1), radiusDp));
        s.addState(new int[]{}, roundBg(normalFill, borderColor, strokeDp, radiusDp));
        return s;
    }

    private Button makeButton(int fill, int pressed, int border, int focusBorder, int textColor, int textSp, int radiusDp) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setTextColor(textColor);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, textSp);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setBackground(focusableBg(fill, pressed, border, focusBorder, radiusDp, 1));
        b.setPadding(dp(16), dp(10), dp(16), dp(10));
        b.setFocusable(true);
        return b;
    }

    private void buildUi() {
        rootLayout = new LinearLayout(this);
        rootLayout.setOrientation(LinearLayout.VERTICAL);
        rootLayout.setBackgroundColor(C_BG);

        buildHeader();
        rootLayout.addView(headerBar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        contentFrame = new FrameLayout(this);
        rootLayout.addView(contentFrame, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        buildHomeView();
        buildReceiverView();
        buildSenderView();

        contentFrame.addView(viewHome, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        contentFrame.addView(viewReceiver, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        contentFrame.addView(viewSender, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        setContentView(rootLayout);
    }

    private void buildHeader() {
        headerBar = new LinearLayout(this);
        headerBar.setOrientation(LinearLayout.HORIZONTAL);
        headerBar.setGravity(Gravity.CENTER_VERTICAL);
        headerBar.setBackgroundColor(C_HEADER);
        headerBar.setPadding(dp(14), dp(8), dp(14), dp(8));
        if (Build.VERSION.SDK_INT >= 17) {
            headerBar.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        }

        // Brand icon
        ImageView icon = new ImageView(this);
        icon.setImageResource(R.mipmap.ic_launcher);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(dp(42), dp(42));
        iconLp.rightMargin = dp(10);
        headerBar.addView(icon, iconLp);

        // Title + gold owner name
        LinearLayout titleCol = new LinearLayout(this);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        txtHeaderTitle = new TextView(this);
        txtHeaderTitle.setTextColor(C_TEXT);
        txtHeaderTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        txtHeaderTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtHeaderBrand = new TextView(this);
        txtHeaderBrand.setTextColor(C_GOLD);
        txtHeaderBrand.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHeaderBrand.setTypeface(Typeface.DEFAULT_BOLD);
        titleCol.addView(txtHeaderTitle);
        titleCol.addView(txtHeaderBrand);
        headerBar.addView(titleCol, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        // Main menu button (hidden on Home)
        btnHome = makeButton(C_PILL, C_BORDER, C_BORDER, C_GOLD, C_TEXT, 12, 8);
        btnHome.setPadding(dp(12), dp(6), dp(12), dp(6));
        btnHome.setOnClickListener(v -> showView(VIEW_HOME));
        LinearLayout.LayoutParams homeLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        homeLp.rightMargin = dp(8);
        headerBar.addView(btnHome, homeLp);

        // Language pill group
        LinearLayout langRow = new LinearLayout(this);
        langRow.setOrientation(LinearLayout.HORIZONTAL);
        btnLangAr = makeLangBtn("العربية", "ar");
        btnLangEn = makeLangBtn("EN", "en");
        btnLangFr = makeLangBtn("FR", "fr");
        langRow.addView(btnLangAr, langBtnParams());
        langRow.addView(btnLangEn, langBtnParams());
        langRow.addView(btnLangFr, langBtnParams());
        headerBar.addView(langRow);
    }

    private LinearLayout.LayoutParams langBtnParams() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.leftMargin = dp(4);
        return lp;
    }

    private Button makeLangBtn(String label, String code) {
        Button b = makeButton(C_PILL, C_ACCENT_DARK, C_BORDER, C_GOLD, C_TEXT, 11, 8);
        b.setText(label);
        b.setPadding(dp(10), dp(6), dp(10), dp(6));
        b.setOnClickListener(v -> setLanguage(code));
        return b;
    }

    private void buildHomeView() {
        viewHome = new ScrollView(this);
        viewHome.setFillViewport(true);
        viewHome.setBackgroundColor(C_BG);

        LinearLayout inner = new LinearLayout(this);
        inner.setOrientation(LinearLayout.VERTICAL);
        inner.setGravity(Gravity.CENTER_HORIZONTAL);
        inner.setPadding(dp(20), dp(18), dp(20), dp(18));

        txtHomeHeading = new TextView(this);
        txtHomeHeading.setTextColor(C_TEXT);
        txtHomeHeading.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        txtHomeHeading.setTypeface(Typeface.DEFAULT_BOLD);
        txtHomeHeading.setGravity(Gravity.CENTER);
        inner.addView(txtHomeHeading);

        txtHomeSub = new TextView(this);
        txtHomeSub.setTextColor(C_MUTED);
        txtHomeSub.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtHomeSub.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams subLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        subLp.topMargin = dp(6);
        subLp.bottomMargin = dp(18);
        inner.addView(txtHomeSub, subLp);

        boolean landscape = getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
        cardsContainer = new LinearLayout(this);
        cardsContainer.setOrientation(landscape ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        cardsContainer.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams ccLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        inner.addView(cardsContainer, ccLp);

        // Receiver Card (default primary on projector!)
        LinearLayout recvCard = makeModeCard(C_EMERALD);
        TextView recvIcon = new TextView(this);
        recvIcon.setText("📥");
        recvIcon.setTextSize(TypedValue.COMPLEX_UNIT_SP, 38);
        recvIcon.setGravity(Gravity.CENTER);
        recvCard.addView(recvIcon);

        txtRecvCardTitle = new TextView(this);
        txtRecvCardTitle.setTextColor(C_EMERALD);
        txtRecvCardTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        txtRecvCardTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtRecvCardTitle.setGravity(Gravity.CENTER);
        txtRecvCardTitle.setPadding(0, dp(8), 0, dp(6));
        recvCard.addView(txtRecvCardTitle);

        txtRecvCardDesc = new TextView(this);
        txtRecvCardDesc.setTextColor(C_MUTED);
        txtRecvCardDesc.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtRecvCardDesc.setGravity(Gravity.CENTER);
        txtRecvCardDesc.setPadding(dp(8), 0, dp(8), dp(14));
        recvCard.addView(txtRecvCardDesc);

        btnOpenRecv = makeButton(C_EMERALD_DARK, C_EMERALD, C_EMERALD, C_GOLD, Color.WHITE, 14, 10);
        btnOpenRecv.setOnClickListener(v -> showView(VIEW_RECEIVER));
        recvCard.addView(btnOpenRecv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Sender Card
        LinearLayout sendCard = makeModeCard(C_ACCENT);
        TextView sendIcon = new TextView(this);
        sendIcon.setText("📤");
        sendIcon.setTextSize(TypedValue.COMPLEX_UNIT_SP, 38);
        sendIcon.setGravity(Gravity.CENTER);
        sendCard.addView(sendIcon);

        txtSendCardTitle = new TextView(this);
        txtSendCardTitle.setTextColor(C_ACCENT);
        txtSendCardTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        txtSendCardTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtSendCardTitle.setGravity(Gravity.CENTER);
        txtSendCardTitle.setPadding(0, dp(8), 0, dp(6));
        sendCard.addView(txtSendCardTitle);

        txtSendCardDesc = new TextView(this);
        txtSendCardDesc.setTextColor(C_MUTED);
        txtSendCardDesc.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtSendCardDesc.setGravity(Gravity.CENTER);
        txtSendCardDesc.setPadding(dp(8), 0, dp(8), dp(14));
        sendCard.addView(txtSendCardDesc);

        btnOpenSend = makeButton(C_ACCENT_DARK, C_ACCENT, C_ACCENT, C_GOLD, Color.WHITE, 14, 10);
        btnOpenSend.setOnClickListener(v -> showView(VIEW_SENDER));
        sendCard.addView(btnOpenSend, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        cardsContainer.addView(recvCard);
        cardsContainer.addView(sendCard);
        applyCardLayoutParams(landscape, recvCard, sendCard);

        // Footer bar
        txtHomeFooter = new TextView(this);
        txtHomeFooter.setTextColor(C_MUTED);
        txtHomeFooter.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtHomeFooter.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams footLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        footLp.topMargin = dp(22);
        inner.addView(txtHomeFooter, footLp);

        viewHome.addView(inner);
    }

    private LinearLayout makeModeCard(int borderColor) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setGravity(Gravity.CENTER_HORIZONTAL);
        card.setBackground(roundBg(C_CARD, borderColor, 2, 16));
        card.setPadding(dp(18), dp(22), dp(18), dp(20));
        return card;
    }

    private void applyCardLayoutParams(boolean landscape, View recvCard, View sendCard) {
        cardsContainer.setOrientation(landscape ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        if (landscape) {
            LinearLayout.LayoutParams lp1 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp1.rightMargin = dp(10);
            LinearLayout.LayoutParams lp2 = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            lp2.leftMargin = dp(10);
            recvCard.setLayoutParams(lp1);
            sendCard.setLayoutParams(lp2);
        } else {
            LinearLayout.LayoutParams lp1 = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp1.bottomMargin = dp(14);
            LinearLayout.LayoutParams lp2 = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            recvCard.setLayoutParams(lp1);
            sendCard.setLayoutParams(lp2);
        }
    }

    private void buildReceiverView() {
        viewReceiver = new FrameLayout(this);
        viewReceiver.setBackgroundColor(Color.BLACK);

        imgStream = new ImageView(this);
        imgStream.setScaleType(ImageView.ScaleType.FIT_CENTER);
        imgStream.setOnClickListener(v -> {
            if (recvStreaming) toggleFloatingMenu();
        });
        viewReceiver.addView(imgStream, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Waiting card centered
        recvWaitCard = new LinearLayout(this);
        recvWaitCard.setOrientation(LinearLayout.VERTICAL);
        recvWaitCard.setGravity(Gravity.CENTER_HORIZONTAL);
        recvWaitCard.setBackground(roundBg(C_CARD, C_EMERALD, 2, 18));
        recvWaitCard.setPadding(dp(26), dp(26), dp(26), dp(26));

        txtRecvWaitTitle = new TextView(this);
        txtRecvWaitTitle.setTextColor(C_EMERALD);
        txtRecvWaitTitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 21);
        txtRecvWaitTitle.setTypeface(Typeface.DEFAULT_BOLD);
        txtRecvWaitTitle.setGravity(Gravity.CENTER);
        recvWaitCard.addView(txtRecvWaitTitle);

        txtRecvWaitHint = new TextView(this);
        txtRecvWaitHint.setTextColor(C_MUTED);
        txtRecvWaitHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        txtRecvWaitHint.setGravity(Gravity.CENTER);
        txtRecvWaitHint.setPadding(0, dp(10), 0, dp(18));
        recvWaitCard.addView(txtRecvWaitHint);

        txtRecvIpBig = new TextView(this);
        txtRecvIpBig.setTextColor(C_ACCENT);
        txtRecvIpBig.setTextSize(TypedValue.COMPLEX_UNIT_SP, 30);
        txtRecvIpBig.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        txtRecvIpBig.setGravity(Gravity.CENTER);
        recvWaitCard.addView(txtRecvIpBig);

        txtRecvMeta = new TextView(this);
        txtRecvMeta.setTextColor(C_GOLD);
        txtRecvMeta.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        txtRecvMeta.setTypeface(Typeface.DEFAULT_BOLD);
        txtRecvMeta.setGravity(Gravity.CENTER);
        txtRecvMeta.setPadding(0, dp(10), 0, dp(8));
        recvWaitCard.addView(txtRecvMeta);

        txtOverlayHint = new TextView(this);
        txtOverlayHint.setTextColor(C_MUTED);
        txtOverlayHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        txtOverlayHint.setGravity(Gravity.CENTER);
        recvWaitCard.addView(txtOverlayHint);

        FrameLayout.LayoutParams waitLp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        waitLp.leftMargin = dp(20);
        waitLp.rightMargin = dp(20);
        viewReceiver.addView(recvWaitCard, waitLp);

        // Floating main-menu button (shown briefly when tapping/OK during live stream)
        btnFloatingHome = makeButton(Color.parseColor("#CC0F172A"), C_ACCENT_DARK, C_ACCENT, C_GOLD, C_TEXT, 13, 12);
        btnFloatingHome.setVisibility(View.GONE);
        btnFloatingHome.setOnClickListener(v -> showView(VIEW_HOME));
        FrameLayout.LayoutParams flLp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.END);
        flLp.topMargin = dp(18);
        flLp.rightMargin = dp(18);
        viewReceiver.addView(btnFloatingHome, flLp);
    }

    private void buildSenderView() {
        viewSender = new ScrollView(this);
        viewSender.setFillViewport(true);
        viewSender.setBackgroundColor(C_BG);

        LinearLayout outer = new LinearLayout(this);
        outer.setOrientation(LinearLayout.VERTICAL);
        outer.setGravity(Gravity.CENTER_HORIZONTAL);
        outer.setPadding(dp(20), dp(18), dp(20), dp(18));

        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setGravity(Gravity.CENTER_HORIZONTAL);
        card.setBackground(roundBg(C_CARD, C_BORDER, 2, 16));
        card.setPadding(dp(22), dp(20), dp(22), dp(20));

        txtSendHeading = new TextView(this);
        txtSendHeading.setTextColor(C_ACCENT);
        txtSendHeading.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        txtSendHeading.setTypeface(Typeface.DEFAULT_BOLD);
        txtSendHeading.setGravity(Gravity.CENTER);
        card.addView(txtSendHeading);

        txtTargetIpLabel = new TextView(this);
        txtTargetIpLabel.setTextColor(C_TEXT);
        txtTargetIpLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        txtTargetIpLabel.setTypeface(Typeface.DEFAULT_BOLD);
        txtTargetIpLabel.setGravity(Gravity.CENTER);
        txtTargetIpLabel.setPadding(0, dp(14), 0, dp(6));
        card.addView(txtTargetIpLabel);

        // Input + Discover button row
        LinearLayout inputRow = new LinearLayout(this);
        inputRow.setOrientation(LinearLayout.HORIZONTAL);
        inputRow.setGravity(Gravity.CENTER);

        editTargetIp = new EditText(this);
        editTargetIp.setText(prefs.getString("last_ip", ""));
        editTargetIp.setTextColor(C_ACCENT);
        editTargetIp.setHintTextColor(C_MUTED);
        editTargetIp.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        editTargetIp.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        editTargetIp.setGravity(Gravity.CENTER);
        editTargetIp.setSingleLine(true);
        editTargetIp.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        editTargetIp.setBackground(focusableBg(C_HEADER, C_HEADER, C_BORDER, C_ACCENT, 10, 2));
        editTargetIp.setPadding(dp(12), dp(10), dp(12), dp(10));
        LinearLayout.LayoutParams etLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        etLp.rightMargin = dp(10);
        inputRow.addView(editTargetIp, etLp);

        btnDiscover = makeButton(C_ACCENT, C_ACCENT_DARK, C_ACCENT, C_GOLD, Color.parseColor("#0B1120"), 13, 10);
        btnDiscover.setOnClickListener(v -> runDiscovery());
        inputRow.addView(btnDiscover);
        card.addView(inputRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        txtDiscStatus = new TextView(this);
        txtDiscStatus.setTextColor(C_MUTED);
        txtDiscStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        txtDiscStatus.setGravity(Gravity.CENTER);
        txtDiscStatus.setPadding(0, dp(8), 0, dp(4));
        card.addView(txtDiscStatus);

        chipsRow = new LinearLayout(this);
        chipsRow.setOrientation(LinearLayout.VERTICAL);
        chipsRow.setGravity(Gravity.CENTER);
        card.addView(chipsRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Quality SeekBar
        LinearLayout qRow = new LinearLayout(this);
        qRow.setOrientation(LinearLayout.HORIZONTAL);
        qRow.setPadding(0, dp(12), 0, dp(4));
        txtQualityLabel = new TextView(this);
        txtQualityLabel.setTextColor(C_TEXT);
        txtQualityLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtQualityLabel.setTypeface(Typeface.DEFAULT_BOLD);
        txtQualityVal = new TextView(this);
        txtQualityVal.setTextColor(C_ACCENT);
        txtQualityVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtQualityVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        qRow.addView(txtQualityLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        qRow.addView(txtQualityVal);
        card.addView(qRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        seekQuality = new SeekBar(this);
        seekQuality.setMax(65); // 30..95
        seekQuality.setProgress(Math.max(0, Math.min(65, ScreenCaptureService.quality - 30)));
        txtQualityVal.setText((seekQuality.getProgress() + 30) + "%");
        seekQuality.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar sb, int p, boolean fromUser) {
                int q = p + 30;
                ScreenCaptureService.quality = q;
                txtQualityVal.setText(q + "%");
                prefs.edit().putInt("quality", q).apply();
            }
            @Override public void onStartTrackingTouch(SeekBar sb) {}
            @Override public void onStopTrackingTouch(SeekBar sb) {}
        });
        card.addView(seekQuality, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Scale SeekBar
        LinearLayout sRow = new LinearLayout(this);
        sRow.setOrientation(LinearLayout.HORIZONTAL);
        sRow.setPadding(0, dp(10), 0, dp(4));
        txtScaleLabel = new TextView(this);
        txtScaleLabel.setTextColor(C_TEXT);
        txtScaleLabel.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtScaleLabel.setTypeface(Typeface.DEFAULT_BOLD);
        txtScaleVal = new TextView(this);
        txtScaleVal.setTextColor(C_ACCENT);
        txtScaleVal.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtScaleVal.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
        sRow.addView(txtScaleLabel, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        sRow.addView(txtScaleVal);
        card.addView(sRow, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        seekScale = new SeekBar(this);
        seekScale.setMax(70); // 30..100
        seekScale.setProgress(Math.max(0, Math.min(70, ScreenCaptureService.scalePercent - 30)));
        txtScaleVal.setText((seekScale.getProgress() + 30) + "%");
        seekScale.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override
            public void onProgressChanged(SeekBar sb, int p, boolean fromUser) {
                int sc = p + 30;
                ScreenCaptureService.scalePercent = sc;
                txtScaleVal.setText(sc + "%");
                prefs.edit().putInt("scale", sc).apply();
            }
            @Override public void onStartTrackingTouch(SeekBar sb) {}
            @Override public void onStopTrackingTouch(SeekBar sb) {}
        });
        card.addView(seekScale, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        // Start/Stop button
        btnStartSend = makeButton(C_ACCENT_DARK, C_ACCENT, C_ACCENT, C_GOLD, Color.WHITE, 16, 12);
        btnStartSend.setPadding(dp(24), dp(12), dp(24), dp(12));
        btnStartSend.setOnClickListener(v -> toggleAndroidSender());
        LinearLayout.LayoutParams startLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        startLp.topMargin = dp(18);
        card.addView(btnStartSend, startLp);

        txtSendStatus = new TextView(this);
        txtSendStatus.setTextColor(C_MUTED);
        txtSendStatus.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        txtSendStatus.setTypeface(Typeface.DEFAULT_BOLD);
        txtSendStatus.setGravity(Gravity.CENTER);
        txtSendStatus.setPadding(0, dp(10), 0, 0);
        card.addView(txtSendStatus);

        outer.addView(card, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        viewSender.addView(outer);
    }

    private void setLanguage(String newLang) {
        lang = newLang;
        prefs.edit().putString("lang", lang).apply();
        applyLanguage();
    }

    private void styleLangPill(Button b, boolean active) {
        if (active) {
            b.setBackground(focusableBg(C_ACCENT, C_ACCENT_DARK, C_ACCENT, C_GOLD, 8, 1));
            b.setTextColor(Color.parseColor("#0B1120"));
        } else {
            b.setBackground(focusableBg(C_PILL, C_BORDER, C_BORDER, C_GOLD, 8, 1));
            b.setTextColor(C_TEXT);
        }
    }

    private void applyLanguage() {
        txtHeaderTitle.setText(I18n.get(lang, "app_title"));
        txtHeaderBrand.setText(I18n.get(lang, "brand_badge"));
        btnHome.setText(I18n.get(lang, "home_menu"));
        btnFloatingHome.setText(I18n.get(lang, "home_menu"));

        styleLangPill(btnLangAr, "ar".equals(lang));
        styleLangPill(btnLangEn, "en".equals(lang));
        styleLangPill(btnLangFr, "fr".equals(lang));

        // Home
        txtHomeHeading.setText(I18n.get(lang, "home_heading"));
        txtHomeSub.setText(I18n.get(lang, "home_subheading"));
        txtRecvCardTitle.setText(I18n.get(lang, "recv_card_title"));
        txtRecvCardDesc.setText(I18n.get(lang, "recv_card_desc"));
        btnOpenRecv.setText(I18n.get(lang, "recv_card_btn"));
        txtSendCardTitle.setText(I18n.get(lang, "send_card_title"));
        txtSendCardDesc.setText(I18n.get(lang, "send_card_desc"));
        btnOpenSend.setText(I18n.get(lang, "send_card_btn"));
        txtHomeFooter.setText(
                I18n.get(lang, "device_label") + ": " + deviceModel()
                        + "   •   " + I18n.get(lang, "ip_label") + ": " + localIpsText()
                        + "\n" + I18n.get(lang, "footer_tip")
        );

        // Receiver
        txtRecvWaitTitle.setText(I18n.get(lang, "waiting_title"));
        txtRecvWaitHint.setText(I18n.get(lang, "waiting_hint"));
        txtRecvIpBig.setText(localIpsText());
        txtRecvMeta.setText(I18n.get(lang, "device_label") + ": " + deviceModel()
                + "   •   " + I18n.get(lang, "port_label") + ": " + STREAM_PORT);
        txtOverlayHint.setText(I18n.get(lang, "overlay_hint"));

        // Sender
        txtSendHeading.setText(I18n.get(lang, "send_card_title"));
        txtTargetIpLabel.setText(I18n.get(lang, "target_ip_label"));
        editTargetIp.setHint(I18n.get(lang, "target_ip_hint"));
        btnDiscover.setText(I18n.get(lang, "discover_btn"));
        txtQualityLabel.setText(I18n.get(lang, "quality_label"));
        txtScaleLabel.setText(I18n.get(lang, "scale_label"));
        refreshSenderStatus();
    }

    private void showView(int target) {
        if (currentView == VIEW_RECEIVER && target != VIEW_RECEIVER) {
            stopReceiver();
            hideFloatingMenu();
        }
        currentView = target;
        viewHome.setVisibility(target == VIEW_HOME ? View.VISIBLE : View.GONE);
        viewReceiver.setVisibility(target == VIEW_RECEIVER ? View.VISIBLE : View.GONE);
        viewSender.setVisibility(target == VIEW_SENDER ? View.VISIBLE : View.GONE);

        headerBar.setVisibility(target == VIEW_RECEIVER && recvStreaming ? View.GONE : View.VISIBLE);
        btnHome.setVisibility(target == VIEW_HOME ? View.GONE : View.VISIBLE);

        if (target == VIEW_HOME) {
            btnOpenRecv.requestFocus();
        } else if (target == VIEW_RECEIVER) {
            txtRecvIpBig.setText(localIpsText());
            txtRecvWaitTitle.setText(I18n.get(lang, "waiting_title"));
            recvWaitCard.setVisibility(View.VISIBLE);
            imgStream.setImageDrawable(null);
            startReceiver();
        } else if (target == VIEW_SENDER) {
            refreshSenderStatus();
            runDiscovery();
        }
    }

    private void toggleFloatingMenu() {
        if (btnFloatingHome.getVisibility() == View.VISIBLE) {
            hideFloatingMenu();
        } else {
            btnFloatingHome.setVisibility(View.VISIBLE);
            btnFloatingHome.requestFocus();
            uiHandler.removeCallbacks(hideOverlayTask);
            uiHandler.postDelayed(hideOverlayTask, 4000);
        }
    }

    private void hideFloatingMenu() {
        uiHandler.removeCallbacks(hideOverlayTask);
        if (btnFloatingHome != null) {
            btnFloatingHome.setVisibility(View.GONE);
        }
    }

    // ==================== RECEIVER ENGINE ====================

    private void startReceiver() {
        stopReceiver();
        recvRunning = true;
        recvStreaming = false;

        recvTcpThread = new Thread(this::serveTcp, "X7RecvTcp");
        recvUdpThread = new Thread(this::serveUdp, "X7RecvUdp");
        recvTcpThread.start();
        recvUdpThread.start();
    }

    private void stopReceiver() {
        recvRunning = false;
        recvStreaming = false;
        Socket cs = activeClientSocket;
        activeClientSocket = null;
        if (cs != null) {
            try { cs.close(); } catch (Exception ignored) {}
        }
        ServerSocket ss = activeServerSocket;
        activeServerSocket = null;
        if (ss != null) {
            try { ss.close(); } catch (Exception ignored) {}
        }
        DatagramSocket ds = activeUdpSocket;
        activeUdpSocket = null;
        if (ds != null) {
            try { ds.close(); } catch (Exception ignored) {}
        }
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
                            if (currentView == VIEW_RECEIVER) {
                                headerBar.setVisibility(View.GONE);
                                recvWaitCard.setVisibility(View.GONE);
                                hideFloatingMenu();
                            }
                        });
                        while (recvRunning) {
                            int len = in.readInt();
                            if (len <= 0 || len > MAX_FRAME_BYTES) break;
                            byte[] data = new byte[len];
                            in.readFully(data);
                            final Bitmap bm = BitmapFactory.decodeByteArray(data, 0, len);
                            if (bm != null) {
                                uiHandler.post(() -> imgStream.setImageBitmap(bm));
                            }
                        }
                    } catch (IOException ignored) {
                    } finally {
                        try { s.close(); } catch (Exception ignored) {}
                        if (activeClientSocket == s) activeClientSocket = null;
                        recvStreaming = false;
                        if (recvRunning) {
                            uiHandler.post(() -> {
                                if (currentView == VIEW_RECEIVER) {
                                    hideFloatingMenu();
                                    headerBar.setVisibility(View.VISIBLE);
                                    imgStream.setImageDrawable(null);
                                    txtRecvWaitTitle.setText(I18n.get(lang, "disconnected_title"));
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
                if (ss != null) {
                    try { ss.close(); } catch (Exception ignored) {}
                }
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
                if (ds != null) {
                    try { ds.close(); } catch (Exception ignored) {}
                }
                if (activeUdpSocket == ds) activeUdpSocket = null;
            }
        }
    }

    // ==================== SENDER ENGINE ====================

    private void runDiscovery() {
        txtDiscStatus.setTextColor(C_ACCENT);
        txtDiscStatus.setText(I18n.get(lang, "discovering"));
        chipsRow.removeAllViews();

        new Thread(() -> {
            Map<String, String> found = new LinkedHashMap<>();
            List<String> targets = broadcastTargets();
            DatagramSocket u = null;
            try {
                u = new DatagramSocket();
                u.setBroadcast(true);
                u.setSoTimeout(350);
                byte[] probe = "X7DISCOVER".getBytes("UTF-8");
                byte[] buf = new byte[256];
                long end = System.currentTimeMillis() + 2400L;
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
                            if (idx >= 0 && idx + 1 < text.length()) {
                                name = text.substring(idx + 1).trim();
                            }
                            String ip = resp.getAddress().getHostAddress();
                            if (!found.containsKey(ip)) {
                                found.put(ip, name);
                            }
                        }
                    } catch (SocketTimeoutException ignored) {}
                }
            } catch (Exception ignored) {
            } finally {
                if (u != null) {
                    try { u.close(); } catch (Exception ignored) {}
                }
            }
            uiHandler.post(() -> onDiscoveryDone(found));
        }, "X7Discover").start();
    }

    private void onDiscoveryDone(Map<String, String> found) {
        chipsRow.removeAllViews();
        if (found.isEmpty()) {
            txtDiscStatus.setTextColor(C_MUTED);
            txtDiscStatus.setText(I18n.get(lang, "no_devices"));
            return;
        }
        txtDiscStatus.setTextColor(C_EMERALD);
        txtDiscStatus.setText(I18n.get(lang, "found_devices"));
        if (editTargetIp.getText().toString().trim().isEmpty()) {
            String firstIp = found.keySet().iterator().next();
            editTargetIp.setText(firstIp);
            prefs.edit().putString("last_ip", firstIp).apply();
        }
        for (Map.Entry<String, String> entry : found.entrySet()) {
            final String ip = entry.getKey();
            final String name = entry.getValue();
            Button chip = makeButton(C_PILL, C_ACCENT_DARK, C_BORDER, C_GOLD, C_TEXT, 12, 10);
            chip.setText(name + "  (" + ip + ")");
            chip.setOnClickListener(v -> {
                editTargetIp.setText(ip);
                prefs.edit().putString("last_ip", ip).apply();
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(6);
            chipsRow.addView(chip, lp);
        }
    }

    private void toggleAndroidSender() {
        if (ScreenCaptureService.isRunning) {
            stopService(new Intent(this, ScreenCaptureService.class));
            senderState = "stopped";
            senderDetail = "";
            refreshSenderStatus();
            return;
        }
        String ip = editTargetIp.getText().toString().trim();
        if (ip.isEmpty()) {
            senderState = "missing_ip";
            senderDetail = "";
            refreshSenderStatus();
            return;
        }
        pendingTargetIp = ip;
        prefs.edit().putString("last_ip", ip).apply();
        MediaProjectionManager mpm = (MediaProjectionManager) getSystemService(Context.MEDIA_PROJECTION_SERVICE);
        if (mpm == null) {
            senderState = "error";
            senderDetail = "MediaProjection unavailable";
            refreshSenderStatus();
            return;
        }
        startActivityForResult(mpm.createScreenCaptureIntent(), REQ_MEDIA_PROJECTION);
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_MEDIA_PROJECTION) {
            if (resultCode == RESULT_OK && data != null) {
                Intent svc = new Intent(this, ScreenCaptureService.class);
                svc.putExtra(ScreenCaptureService.EXTRA_RESULT_CODE, resultCode);
                svc.putExtra(ScreenCaptureService.EXTRA_RESULT_DATA, data);
                svc.putExtra(ScreenCaptureService.EXTRA_TARGET_IP, pendingTargetIp);
                svc.putExtra(ScreenCaptureService.EXTRA_LANG, lang);
                if (Build.VERSION.SDK_INT >= 26) {
                    startForegroundService(svc);
                } else {
                    startService(svc);
                }
                senderState = "connecting";
                senderDetail = pendingTargetIp;
            } else {
                senderState = "perm_denied";
                senderDetail = "";
            }
            refreshSenderStatus();
        }
    }

    private void refreshSenderStatus() {
        boolean running = ScreenCaptureService.isRunning;
        if (running) {
            btnStartSend.setText(I18n.get(lang, "stop_send"));
            btnStartSend.setBackground(focusableBg(C_DANGER, Color.parseColor("#B91C1C"), C_DANGER, C_GOLD, 12, 1));
        } else {
            btnStartSend.setText(I18n.get(lang, "start_send"));
            btnStartSend.setBackground(focusableBg(C_ACCENT_DARK, C_ACCENT, C_ACCENT, C_GOLD, 12, 1));
        }

        if ("connecting".equals(senderState)) {
            txtSendStatus.setTextColor(C_GOLD);
            txtSendStatus.setText(I18n.get(lang, "status_connecting"));
        } else if ("streaming".equals(senderState)) {
            txtSendStatus.setTextColor(C_EMERALD);
            txtSendStatus.setText(I18n.get(lang, "status_streaming") + " (" + senderDetail + ")");
        } else if ("stopped".equals(senderState)) {
            txtSendStatus.setTextColor(C_MUTED);
            txtSendStatus.setText(I18n.get(lang, "status_stopped"));
        } else if ("perm_denied".equals(senderState)) {
            txtSendStatus.setTextColor(C_DANGER);
            txtSendStatus.setText(I18n.get(lang, "status_perm_denied"));
        } else if ("missing_ip".equals(senderState)) {
            txtSendStatus.setTextColor(C_GOLD);
            txtSendStatus.setText(I18n.get(lang, "err_missing_ip"));
        } else if ("error".equals(senderState)) {
            txtSendStatus.setTextColor(C_DANGER);
            txtSendStatus.setText(I18n.get(lang, "status_error") + " " + senderDetail);
        } else {
            txtSendStatus.setTextColor(C_MUTED);
            txtSendStatus.setText(I18n.get(lang, "status_ready"));
        }
    }

    // ==================== HELPERS ====================

    private String deviceModel() {
        String m = Build.MODEL;
        return (m != null && !m.trim().isEmpty()) ? m.trim() : "Android";
    }

    private List<String> getLocalIpv4List() {
        List<String> out = new ArrayList<>();
        try {
            for (NetworkInterface nif : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                for (InetAddress addr : Collections.list(nif.getInetAddresses())) {
                    if (!addr.isLoopbackAddress() && addr instanceof Inet4Address) {
                        String ip = addr.getHostAddress();
                        if (ip != null && !out.contains(ip)) {
                            out.add(ip);
                        }
                    }
                }
            }
        } catch (Exception ignored) {}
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
            }
        }
        return targets;
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        if (cardsContainer != null && cardsContainer.getChildCount() == 2) {
            applyCardLayoutParams(
                    newConfig.orientation == Configuration.ORIENTATION_LANDSCAPE,
                    cardsContainer.getChildAt(0),
                    cardsContainer.getChildAt(1)
            );
        }
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (currentView == VIEW_RECEIVER && recvStreaming) {
            if (keyCode == KeyEvent.KEYCODE_DPAD_CENTER || keyCode == KeyEvent.KEYCODE_ENTER) {
                toggleFloatingMenu();
                return true;
            }
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    public void onBackPressed() {
        if (currentView != VIEW_HOME) {
            showView(VIEW_HOME);
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        stopReceiver();
        hideFloatingMenu();
        ScreenCaptureService.listener = null;
        super.onDestroy();
    }
}
