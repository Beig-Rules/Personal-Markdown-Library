# افزونه‌ی همراه اینجکت / Companion Inject Extension

## فارسی

این افزونه سند مارک‌داون را از کتابخانه‌ی شخصی‌ات مستقیم داخل تبی که
خودت انتخاب می‌کنی می‌گذارد: فیلد آپلود فایل یا باکس چت هوش مصنوعی
(ChatGPT / Claude / Gemini و باکس‌های مشابه). هرگز خودکار ارسال
نمی‌کند؛ خودت بررسی و ارسال می‌کنی.

### فعال‌سازی یک‌کلیکی (راه اصلی)

در داشبورد کتابخانه، پنل «اینجکت به تب مرورگر» یا تنظیمات، دکمه‌ی
«باز کردن پنجره‌ی کروم کتابخانه» را بزن؛ یک پنجره‌ی کروم جدا با
پروفایل خودش و افزونه‌ی فعال باز می‌شود و میانبر دسکتاپ
«Personal Markdown Library — Chrome» هم همان پنجره را باز می‌کند.
تب‌های هوش مصنوعی و چت را در همان پنجره باز کن (بار اول شاید لازم
باشد آنجا وارد حسابت شوی). چرا پنجره‌ی جدا؟ کروم اجازه نمی‌دهد
برنامه‌ای افزونه را داخل پروفایل اصلی نصب کند و وقتی کروم اصلی باز
است دستور بارگذاری افزونه را نادیده می‌گیرد؛ پنجره‌ی جدا همیشه کار
می‌کند و کروم اصلی‌ات دست نمی‌خورد.

### نصب دستی (راه جایگزین، Load unpacked)

1. در کروم یا اج، آدرس `chrome://extensions` را باز کن
   (در اج: `edge://extensions`).
2. «Developer mode / حالت توسعه‌دهنده» را روشن کن.
3. «Load unpacked / بارگذاری بدون بسته‌بندی» را بزن و پوشه‌ی
   استخراج‌شده‌ی `PersonalMarkdownLibrary-Extension` (فایل زیپ
   داخل بسته را اول استخراج کن) یا همین پوشه‌ی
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
**Open the library Chrome window**; a separate Chrome window with its
own profile and the extension active opens, and the
“Personal Markdown Library — Chrome” desktop shortcut opens the same
window. Open your AI/chat tabs in that window (the first time you may
need to sign in there). Why a separate window? Chrome does not allow
an app to install an extension into your main profile, and while your
main Chrome is open it ignores the load-extension command; the
separate window always works and your main Chrome is untouched.

### Manual install (fallback, load unpacked)

1. Open `chrome://extensions` in Chrome (Edge: `edge://extensions`).
2. Turn on **Developer mode**.
3. Click **Load unpacked** and select the extracted
   `PersonalMarkdownLibrary-Extension` folder (extract the zip from
   the bundle first) or this `browser-extension` folder.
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
