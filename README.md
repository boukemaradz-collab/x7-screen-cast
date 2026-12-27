# Noursoftdz Scr Cast v3.3

**Contact:** `noursoftdz@gmail.com`

برنامج لاسلكي ثنائي الاتجاه (مرسل + مستقبل) لربط الحاسوب بالبروجكتور **X7** وأجهزة أندرويد عبر شبكة الواي فاي — **أو عبر شبكة مباشرة (بدون راوتر ولا إنترنت)**.

## المميزات (Features / Fonctionnalités)
- **إنشاء شبكة مباشرة بدون راوتر (Direct Network / Hotspot):**
  - **Windows:** إنشاء نقطة اتصال محلية عبر **PyWinRT Wi-Fi Direct Legacy AP** مع قبول تلقائي لطلبات الاتصال (`WiFiDirectConnectionListener` + `WiFiDirectDevice.from_id_async`)، وعرض اسم الشبكة (SSID)، كلمة المرور، عنوان IP (`iphlpapi.dll`)، الأجهزة المتصلة، و**رمز QR** للاتصال السريع — بالإضافة إلى زر احتياطي لفتح إعدادات Mobile Hotspot في ويندوز. *(ملاحظة: الحاسوب هو المضيف للشبكة، لذلك لا تظهر في قائمة شبكات الواي فاي الخاصة به نفسه — اربط البروجكتور X7 أو الهاتف بها فقط.)*
  - **Android / X7 Projector:** إنشاء نقطة اتصال محلية عبر **`LocalOnlyHotspot`** (أندرويد 8+) مع عرض البيانات بخط واضح على الشاشة وزر احتياطي لفتح إعدادات نقطة الاتصال في النظام.
- **التبديل التلقائي الذكي للعنوان (جديد في v3.3):** استبدال عنوان IP القديم تلقائياً عند تغيير الشبكة (مثل الانتقال من الراوتر إلى الشبكة المباشرة) مع تمييز الجهاز المختار بعلامة `✓` لمنع خطأ `WinError 10065`.
- **استقبال جاهز دائماً في أندرويد/X7 (جديد في v3.3):** يبدأ الاستقبال في الخلفية فور فتح التطبيق من الشاشة الرئيسية وينتقل تلقائياً لوضع ملء الشاشة عند بدء البث من الحاسوب.
- **تصميم حديث متكامل (Dashboard UI):** بطاقتان متقابلتان لإرسال الشاشة (أزرق) واستقبال الشاشة (أخضر فيروزي)، شريط إعدادات سريعة، قسم الأجهزة المتصلة، وزر اتصال سريع وخروج.
- **وضعان في كل نسخة (Sender + Receiver):** عبر TCP (`5000`) وUDP (`5001`) مع اكتشاف متعدد الواجهات + فحص ARP/unicast لعناوين الشبكة المباشرة لتجاوز تصفية البث في جدار حماية ويندوز.
- **ثلاث لغات فورية:** العربية — English — Français.
- **دعم ريموت البروجكتور (D-Pad):** مؤشر تركيز ذهبي واضح للتنقل عبر ريموت X7.

## روابط التحميل المباشرة (Downloads / Téléchargements)
- **Windows (`.exe`):** https://github.com/boukemaradz-collab/x7-screen-cast/releases/download/latest/NoursoftdzScrCast.exe
- **Android / X7 Projector (`.apk`):** https://github.com/boukemaradz-collab/x7-screen-cast/releases/download/latest/NoursoftdzScrCast.apk
- **صفحة الإصدارات (Releases):** https://github.com/boukemaradz-collab/x7-screen-cast/releases/tag/latest

> الروابط السابقة (`X7ScreenCast.exe` / `X7ScreenCast.apk` / `X7Sender.exe` / `X7Receiver.apk`) تتحدث تلقائياً إلى الإصدار v3.3 أيضاً.
