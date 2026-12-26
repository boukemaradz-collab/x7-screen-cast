package com.x7.receiver;

import java.util.HashMap;
import java.util.Map;

public final class I18n {
    private static final Map<String, Map<String, String>> STRINGS = new HashMap<>();

    static {
        Map<String, String> ar = new HashMap<>();
        ar.put("app_title", "X7 Screen Cast");
        ar.put("brand_badge", "بوكمارة نورالدين");
        ar.put("home_menu", "← القائمة الرئيسية");
        ar.put("home_heading", "اختر وضع التشغيل");
        ar.put("home_subheading", "حوّل هذا الجهاز إلى مستقبل أو مرسل للشاشة لاسلكياً عبر الواي فاي");
        ar.put("recv_card_title", "استقبال الشاشة (مستقبل)");
        ar.put("recv_card_desc", "اعرض شاشة الحاسوب أو الهاتف على هذا البروجكتور أو الجهاز");
        ar.put("recv_card_btn", "فتح وضع الاستقبال");
        ar.put("send_card_title", "إرسال الشاشة (مرسل)");
        ar.put("send_card_desc", "ابث شاشة هذا الجهاز إلى حاسوب ويندوز أو بروجكتور أو هاتف آخر");
        ar.put("send_card_btn", "فتح وضع الإرسال");
        ar.put("device_label", "الجهاز");
        ar.put("ip_label", "IP المحلي");
        ar.put("port_label", "المنفذ");
        ar.put("footer_tip", "تأكد أن الجهازين على نفس شبكة الواي فاي");
        ar.put("waiting_title", "في انتظار الحاسوب أو جهاز مرسل...");
        ar.put("waiting_hint", "افتح التطبيق على الحاسوب أو الهاتف واختر «إرسال الشاشة» ثم اتصل بهذا العنوان:");
        ar.put("disconnected_title", "انتهى الاتصال — في انتظار جهاز مرسل...");
        ar.put("target_ip_label", "عنوان IP للجهاز المستقبل:");
        ar.put("target_ip_hint", "مثال: 192.168.1.50");
        ar.put("discover_btn", "بحث تلقائي");
        ar.put("discovering", "جاري البحث على الشبكة...");
        ar.put("found_devices", "تم العثور على أجهزة:");
        ar.put("no_devices", "لم يُعثر على جهاز، أدخل عنوان IP يدوياً");
        ar.put("quality_label", "جودة الصورة:");
        ar.put("scale_label", "نسبة الدقة:");
        ar.put("start_send", "ابدأ إرسال الشاشة");
        ar.put("stop_send", "إيقاف البث");
        ar.put("status_ready", "جاهز للاتصال");
        ar.put("status_connecting", "جاري الاتصال...");
        ar.put("status_streaming", "متصل — جاري البث المباشر");
        ar.put("status_stopped", "تم إيقاف البث");
        ar.put("status_error", "خطأ:");
        ar.put("status_perm_denied", "تم رفض إذن التقاط الشاشة");
        ar.put("err_missing_ip", "يرجى إدخال عنوان IP أولاً");
        ar.put("notif_title", "X7 Screen Cast — بوكمارة نورالدين");
        ar.put("notif_text", "جاري بث الشاشة لاسلكياً...");
        ar.put("overlay_hint", "اضغط موافق أو المس الشاشة لإظهار القائمة");
        STRINGS.put("ar", ar);

        Map<String, String> en = new HashMap<>();
        en.put("app_title", "X7 Screen Cast");
        en.put("brand_badge", "بوكمارة نورالدين");
        en.put("home_menu", "← Main Menu");
        en.put("home_heading", "Choose Operating Mode");
        en.put("home_subheading", "Use this device as a wireless screen receiver or sender over Wi-Fi");
        en.put("recv_card_title", "Receive Screen (Receiver)");
        en.put("recv_card_desc", "Display a PC, phone, or another device screen on this projector or screen");
        en.put("recv_card_btn", "Open Receiver Mode");
        en.put("send_card_title", "Send Screen (Sender)");
        en.put("send_card_desc", "Cast this device screen to a Windows PC, projector, or another phone");
        en.put("send_card_btn", "Open Sender Mode");
        en.put("device_label", "Device");
        en.put("ip_label", "Local IP");
        en.put("port_label", "Port");
        en.put("footer_tip", "Make sure both devices are on the same Wi-Fi network");
        en.put("waiting_title", "Waiting for sender device...");
        en.put("waiting_hint", "Open the app on your PC or phone, select Send Screen, and connect to:");
        en.put("disconnected_title", "Disconnected — Waiting for sender...");
        en.put("target_ip_label", "Receiver IP Address:");
        en.put("target_ip_hint", "e.g. 192.168.1.50");
        en.put("discover_btn", "Auto-Discover");
        en.put("discovering", "Searching on the network...");
        en.put("found_devices", "Devices found:");
        en.put("no_devices", "No device found. Enter the IP address manually.");
        en.put("quality_label", "Image Quality:");
        en.put("scale_label", "Resolution Scale:");
        en.put("start_send", "Start Screen Cast");
        en.put("stop_send", "Stop Casting");
        en.put("status_ready", "Ready to connect");
        en.put("status_connecting", "Connecting...");
        en.put("status_streaming", "Connected — Streaming live");
        en.put("status_stopped", "Stream stopped");
        en.put("status_error", "Error:");
        en.put("status_perm_denied", "Screen capture permission denied");
        en.put("err_missing_ip", "Please enter a receiver IP address first");
        en.put("notif_title", "X7 Screen Cast — بوكمارة نورالدين");
        en.put("notif_text", "Wireless screen casting is active...");
        en.put("overlay_hint", "Press OK or tap screen for menu");
        STRINGS.put("en", en);

        Map<String, String> fr = new HashMap<>();
        fr.put("app_title", "X7 Screen Cast");
        fr.put("brand_badge", "بوكمارة نورالدين");
        fr.put("home_menu", "← Menu principal");
        fr.put("home_heading", "Choisissez le mode");
        fr.put("home_subheading", "Utilisez cet appareil comme récepteur ou émetteur d'écran via Wi-Fi");
        fr.put("recv_card_title", "Recevoir l'écran (Récepteur)");
        fr.put("recv_card_desc", "Affichez l'écran d'un PC, téléphone ou autre appareil sur ce projecteur");
        fr.put("recv_card_btn", "Ouvrir le récepteur");
        fr.put("send_card_title", "Envoyer l'écran (Émetteur)");
        fr.put("send_card_desc", "Diffusez cet écran vers un PC Windows, un projecteur ou un téléphone");
        fr.put("send_card_btn", "Ouvrir l'émetteur");
        fr.put("device_label", "Appareil");
        fr.put("ip_label", "IP locale");
        fr.put("port_label", "Port");
        fr.put("footer_tip", "Les deux appareils doivent être sur le même réseau Wi-Fi");
        fr.put("waiting_title", "En attente d'un émetteur...");
        fr.put("waiting_hint", "Ouvrez l'application sur PC ou téléphone, choisissez Envoyer et connectez-vous à :");
        fr.put("disconnected_title", "Déconnecté — En attente d'un émetteur...");
        fr.put("target_ip_label", "Adresse IP du récepteur :");
        fr.put("target_ip_hint", "ex. 192.168.1.50");
        fr.put("discover_btn", "Recherche auto");
        fr.put("discovering", "Recherche sur le réseau...");
        fr.put("found_devices", "Appareils trouvés :");
        fr.put("no_devices", "Aucun appareil trouvé. Saisissez l'IP manuellement.");
        fr.put("quality_label", "Qualité d'image :");
        fr.put("scale_label", "Échelle de résolution :");
        fr.put("start_send", "Démarrer la diffusion");
        fr.put("stop_send", "Arrêter la diffusion");
        fr.put("status_ready", "Prêt à se connecter");
        fr.put("status_connecting", "Connexion en cours...");
        fr.put("status_streaming", "Connecté — Diffusion en direct");
        fr.put("status_stopped", "Diffusion arrêtée");
        fr.put("status_error", "Erreur :");
        fr.put("status_perm_denied", "Autorisation de capture refusée");
        fr.put("err_missing_ip", "Veuillez d'abord saisir l'adresse IP");
        fr.put("notif_title", "X7 Screen Cast — بوكمارة نورالدين");
        fr.put("notif_text", "Diffusion d'écran sans fil active...");
        fr.put("overlay_hint", "Appuyez sur OK ou touchez l'écran pour le menu");
        STRINGS.put("fr", fr);
    }

    private I18n() {}

    public static String get(String lang, String key) {
        Map<String, String> map = STRINGS.get(lang);
        if (map == null) {
            map = STRINGS.get("ar");
        }
        String val = map.get(key);
        return val != null ? val : key;
    }

    public static boolean isRtl(String lang) {
        return "ar".equals(lang);
    }
}
