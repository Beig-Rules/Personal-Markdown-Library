// Inject panel (v1.0.3): send this document into a browser tab the
// user chooses, via the companion extension. The dashboard itself
// cannot touch other tabs (browser security), so the panel mints a
// short-lived code for the extension and offers copy/download
// fallbacks that need no extension.
import { useEffect, useState } from 'react';
import { api, post, Doc } from './api';
import { friendlyError } from './errors';
import { Icon } from './icons';

type Lang = 'fa' | 'en';

const STR = {
  fa: {
    title: 'اینجکت به تب مرورگر',
    guide: 'سند را مستقیم داخل تبی که خودت انتخاب می‌کنی بگذار: فیلد آپلود فایل یا باکس چت هوش مصنوعی. داشبورد به‌تنهایی به تب‌های دیگر دسترسی ندارد، پس یک افزونه‌ی همراه کوچک لازم است (یک بار نصب می‌شود). سند هرگز خودکار ارسال نمی‌شود؛ خودت بررسی و ارسال می‌کنی.',
    steps: [
      'دکمه‌ی «فعال‌سازی افزونه در کروم» را بزن؛ کروم با افزونه‌ی آماده باز می‌شود و میانبر دسکتاپ هم ساخته می‌شود. (راه جایگزین دستی: chrome://extensions ← Developer mode ← Load unpacked ← پوشه‌ی browser-extension داخل بسته.)',
      'اینجا «ساخت کد اینجکت» را بزن و کد را کپی کن؛ ۱۰ دقیقه اعتبار دارد و فقط به همین سند دسترسی می‌دهد.',
      'روی آیکون افزونه در نوار ابزار کلیک کن، کد را بچسبان و «گرفتن سند» را بزن.',
      'تب مقصد را انتخاب کن؛ سند به فیلد آپلود پیوست یا در باکس چت گذاشته می‌شود.',
    ],
    makeCode: 'ساخت کد اینجکت', codeReady: 'کد اینجکت (۱۰ دقیقه معتبر):',
    copyCode: 'کپی کد', copied: 'کپی شد ✨',
    downloadExt: 'دانلود زیپ افزونه',
    fallback: 'بدون افزونه:',
    copyMd: 'کپی متن مارک‌داون', copyPrompt: 'کپی به‌صورت پرامپت آماده',
    downloadMd: 'دانلود فایل MD',
    activate: 'فعال‌سازی افزونه در کروم',
    extActive: 'افزونه در این مرورگر فعال است ✨',
    extInactive: 'افزونه هنوز در این مرورگر فعال نیست.',
    extWhy: 'کروم اجازه نمی‌دهد برنامه‌ای افزونه را بی‌سروصدا و دائمی داخل پروفایلت نصب کند؛ آن روش فقط سازمانی است و کروم را «تحت مدیریت سازمان» می‌کند. به‌جای آن، این دکمه کروم خودت را با افزونه‌ی آماده باز می‌کند و یک میانبر دسکتاپ هم می‌سازد تا استفاده‌ی روزمره یک دوبارکلیک باشد. اگر کروم همین حالا باز است و افزونه فعال نیست، اول کروم را کامل ببند و بعد این دکمه را بزن. نصب دائمی یک‌کلیکی در آینده از راه Chrome Web Store ممکن است.',
    activated: 'کروم با افزونه باز شد ✨ میانبر دسکتاپ هم ساخته شد.',
    chromeNotFound: 'کروم روی این سیستم پیدا نشد؛ افزونه را دستی با Load unpacked نصب کن (پوشه‌ی browser-extension داخل بسته).',
  },
  en: {
    title: 'Inject into browser tab',
    guide: 'Place this document directly into a tab you choose: a file-upload field or an AI chat box. The dashboard alone cannot access other tabs, so a small companion extension is needed (installed once). The document is never auto-sent; you review and send it yourself.',
    steps: [
      'Press “Activate extension in Chrome”; Chrome opens with the prepared extension and a desktop shortcut is created. (Manual fallback: chrome://extensions → Developer mode → Load unpacked → the browser-extension folder in the bundle.)',
      'Press “Create inject code” here and copy the code; it is valid for 10 minutes and grants access to this document only.',
      'Click the extension icon in the toolbar, paste the code and press “Fetch document”.',
      'Pick the target tab; the document is attached to its upload field or placed in its chat box.',
    ],
    makeCode: 'Create inject code', codeReady: 'Inject code (valid 10 minutes):',
    copyCode: 'Copy code', copied: 'Copied ✨',
    downloadExt: 'Download extension zip',
    fallback: 'Without the extension:',
    copyMd: 'Copy Markdown text', copyPrompt: 'Copy as ready prompt',
    downloadMd: 'Download .md file',
    activate: 'Activate extension in Chrome',
    extActive: 'Extension is active in this browser ✨',
    extInactive: 'Extension is not active in this browser yet.',
    extWhy: 'Chrome does not allow an app to silently install a permanent extension into your profile; that route is enterprise-only and marks Chrome as “managed by your organization”. Instead, this button opens your Chrome with the prepared extension loaded and creates a desktop shortcut, so day-to-day use is one double-click. If Chrome is already open without the extension, close Chrome fully first, then press this button. Permanent one-click install may come later via the Chrome Web Store.',
    activated: 'Chrome opened with the extension ✨ A desktop shortcut was created too.',
    chromeNotFound: 'Chrome was not found on this computer; install the extension manually with Load unpacked (browser-extension folder in the bundle).',
  },
} as const;

export const injectStrings = (lang: Lang) => STR[lang];

export function ExtensionActivate({ lang, say, setError }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [status, setStatus] = useState<any>(null);
  const domActive = typeof document !== 'undefined'
    && !!(document.documentElement.dataset as any).pmlExtension;
  useEffect(() => {
    api('/api/v1/extension/status').then(setStatus).catch(() => setStatus(null));
  }, []);
  const active = domActive || status?.active;
  return (
    <div>
      <div className="classify-actions" style={{ marginTop: 8 }}>
        <button className="btn" onClick={async () => {
          try {
            await post('/api/v1/extension/activate');
            say(t.activated);
          } catch (e: any) {
            const msg = String(e?.message ?? e);
            if (msg.includes('chrome not found')) setError(t.chromeNotFound);
            else setError(friendlyError(e, lang));
          }
        }}><Icon name="spark" size={16} />{t.activate}</button>
        <span className={active ? 'ok' : 'sub'}
          style={active ? { margin: 0, padding: '8px 14px' } : undefined}>
          {active ? t.extActive : t.extInactive}</span>
      </div>
      <p className="panel-sub" style={{ marginTop: 10 }}>{t.extWhy}</p>
    </div>
  );
}

export function InjectPanel({ doc, markdown, lang, say, setError }: {
  doc: Doc; markdown: string; lang: Lang;
  say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [code, setCode] = useState('');
  const copy = async (text: string) => {
    try { await navigator.clipboard.writeText(text); say(t.copied); }
    catch { setError(t.copyMd); }
  };
  return (
    <div className="panel">
      <h3><Icon name="spark" size={18} />{t.title}</h3>
      <p className="panel-sub">{t.guide}</p>
      <ol className="inject-steps">
        {t.steps.map((s, i) => <li key={i}>{s}</li>)}
      </ol>
      <ExtensionActivate lang={lang} say={say} setError={setError} />
      <div className="classify-actions">
        <button className="btn" onClick={async () => {
          try {
            const r = await post(`/api/v1/documents/${doc.id}/inject-token`);
            setCode(r.code);
          } catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{t.makeCode}</button>
        <a className="btn ghost" href="/api/v1/extension.zip" download>
          {t.downloadExt}</a>
      </div>
      {code && (
        <div className="new-term-row" style={{ marginTop: 14 }}>
          <label className="fl" style={{ margin: 0 }}>{t.codeReady}</label>
          <input type="text" readOnly dir="ltr" value={code}
            onFocus={(e) => e.target.select()} aria-label={t.codeReady} />
          <button className="btn ghost" onClick={() => copy(code)}>{t.copyCode}</button>
        </div>
      )}
      <div className="form-sep">{t.fallback}</div>
      <div className="classify-actions" style={{ marginTop: 8 }}>
        <button className="chip" onClick={() => copy(markdown)}>{t.copyMd}</button>
        <button className="chip"
          onClick={() => copy(`# ${doc.title}\n\n${markdown}`)}>{t.copyPrompt}</button>
        <button className="chip" onClick={() => {
          const url = URL.createObjectURL(
            new Blob([markdown], { type: 'text/markdown' }));
          const a = document.createElement('a');
          a.href = url; a.download = doc.filename; a.click();
          URL.revokeObjectURL(url);
        }}>{t.downloadMd}</button>
      </div>
    </div>
  );
}
