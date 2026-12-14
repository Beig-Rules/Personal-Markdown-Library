# افزونه‌ی همراه اینجکت / Companion Inject Extension

## فارسی

این افزونه سند مارک‌داون را از کتابخانه‌ی شخصی‌ات مستقیم داخل تبی که
خودت انتخاب می‌کنی می‌گذارد: فیلد آپلود فایل یا باکس چت هوش مصنوعی
(ChatGPT / Claude / Gemini و باکس‌های مشابه). هرگز خودکار ارسال
نمی‌کند؛ خودت بررسی و ارسال می‌کنی.

### فعال‌سازی یک‌کلیکی (راه اصلی)

در داشبورد کتابخانه، پنل «اینجکت به تب مرورگر» یا تنظیمات، دکمه‌ی
«فعال‌سازی افزونه در کروم» را بزن؛ کروم با افزونه‌ی آماده باز می‌شود
و میانبر دسکتاپ «Personal Markdown Library — Chrome» ساخته می‌شود.
کروم اجازه نمی‌دهد برنامه‌ای افزونه را بی‌سروصدا و دائمی داخل
پروفایل نصب کند (آن روش فقط سازمانی است و کروم را «تحت مدیریت
سازمان» می‌کند)؛ این نزدیک‌ترین راه خودکار و قانونی است. اگر کروم
باز است و افزونه فعال نیست، اول کروم را کامل ببند و بعد دکمه را بزن.

### نصب دستی (راه جایگزین، Load unpacked)

1. در کروم یا اج، آدرس `chrome://extensions` را باز کن
   (در اج: `edge://extensions`).
2. «Developer mode / حالت توسعه‌دهنده» را روشن کن.
3. «Load unpacked / بارگذاری بدون بسته‌بندی» را بزن و همین پوشه‌ی
   `browser-extension` را انتخاب کن.
4. آیکون افزونه را به نوار ابزار پین کن.

### استفاده

1. در داشبورد کتابخانه سند را باز کن و «اینجکت به تب مرورگر» را بزن.
2. «ساخت کد اینجکت» را بزن و کد را کپی کن (۱۰ دقیقه اعتبار دارد و
   فقط به همان یک سند دسترسی می‌دهد).
3. روی آیکون افزونه کلیک کن، کد را بچسبان و «گرفتن سند» را بزن.
4. تب مقصد را از فهرست انتخاب کن؛ مرورگر برای همان سایت اجازه
   می‌خواهد، تأیید کن.
5. سند به فیلد آپلود پیوست یا در باکس چت گذاشته می‌شود. خودت بررسی
   و ارسال کن.

حریم خصوصی: همه‌چیز محلی است. افزونه فقط با کد کوتاه‌عمر تو یک سند
را از برنامه‌ی روی سیستم خودت (127.0.0.1) می‌گیرد و فقط داخل تبی که
انتخاب کرده‌ای می‌گذارد. هیچ داده‌ای به هیچ سروری فرستاده نمی‌شود و
پایش پس‌زمینه‌ای در کار نیست.

## English

This extension places a Markdown document from your Personal Markdown
Library directly into a tab you choose: a file-upload field or an AI
chat box (ChatGPT / Claude / Gemini and similar). It never auto-sends;
you review and send manually.

### One-click activation (main route)

In the library dashboard's Inject panel or Settings, press
**Activate extension in Chrome**; Chrome opens with the prepared
extension and a “Personal Markdown Library — Chrome” desktop shortcut
is created. Chrome does not allow an app to silently install a
permanent extension into your profile (that route is enterprise-only
and marks Chrome as “managed by your organization”); this is the
closest fully-automatic legitimate route. If Chrome is open without
the extension, close Chrome fully first, then press the button.

### Manual install (fallback, load unpacked)

1. Open `chrome://extensions` in Chrome (Edge: `edge://extensions`).
2. Turn on **Developer mode**.
3. Click **Load unpacked** and select this `browser-extension` folder.
4. Pin the extension icon to the toolbar.

### Use

1. Open a document in the library dashboard and press
   **Inject into browser tab**.
2. Press **Create inject code** and copy the code (valid 10 minutes,
   grants access to that one document only).
3. Click the extension icon, paste the code, press **Fetch document**.
4. Pick the target tab from the list; the browser asks permission for
   that site — approve it.
5. The document is attached to the upload field or placed in the chat
   box. Review and send it yourself.

Privacy: everything is local. With your short-lived code the extension
fetches one document from the app on your own machine (127.0.0.1) and
places it only into the tab you picked. Nothing is sent to any server
and there is no background scraping.
