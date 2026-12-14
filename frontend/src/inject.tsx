// Inject panel (v1.0.3): send this document into a browser tab the
// user chooses, via the companion extension. The dashboard itself
// cannot touch other tabs (browser security), so the panel mints a
// short-lived code for the extension and offers copy/download
// fallbacks that need no extension.
import { useEffect, useState } from 'react';
import { api, post, downloadFile, Doc } from './api';
import { friendlyError } from './errors';
import { Icon } from './icons';

type Lang = 'fa' | 'en';

const STR = {
  fa: {
    title: 'اینجکت به تب مرورگر',
    guide: 'سند را مستقیم داخل تبی که خودت انتخاب می‌کنی بگذار: فیلد آپلود فایل یا باکس چت هوش مصنوعی. داشبورد به‌تنهایی به تب‌های دیگر دسترسی ندارد، پس یک افزونه‌ی همراه کوچک لازم است (یک بار نصب می‌شود). سند هرگز خودکار ارسال نمی‌شود؛ خودت بررسی و ارسال می‌کنی.',
    steps: [
      'دکمه‌ی «باز کردن پنجره‌ی کروم کتابخانه» را بزن؛ یک پنجره‌ی کروم جدا با افزونه‌ی آماده باز می‌شود و داشبورد کتابخانه داخلش است. تب‌های هوش مصنوعی و چت را در همان پنجره باز کن (بار اول شاید لازم باشد آنجا وارد حسابت شوی).',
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
    activate: 'باز کردن پنجره‌ی کروم کتابخانه',
    retry: 'تلاش دوباره',
    activateFail: 'پنجره‌ی کروم کتابخانه باز نشد. دوباره تلاش کن؛ اگر باز هم نشد، کروم را نصب یا به‌روز کن.',
    extActive: 'افزونه در این مرورگر فعال است ✨',
    extInactive: 'افزونه هنوز در این مرورگر فعال نیست.',
    extWhy: 'چرا پنجره‌ی جدا؟ کروم اجازه نمی‌دهد برنامه‌ای افزونه را داخل پروفایل اصلی‌ات نصب کند و وقتی کروم اصلی باز است، دستور بارگذاری افزونه را نادیده می‌گیرد. برای همین برنامه یک پنجره‌ی کروم جدا با پروفایل خودش باز می‌کند که افزونه همیشه داخلش فعال است؛ کروم اصلی‌ات دست نمی‌خورد. میانبر دسکتاپ هم همین پنجره را باز می‌کند.',
    activated: 'پنجره‌ی کروم کتابخانه با افزونه‌ی فعال باز شد ✨ تب هوش مصنوعی را همان‌جا باز کن.',
    chromeNotFound: 'کروم روی این سیستم پیدا نشد؛ افزونه را دستی با Load unpacked نصب کن (پوشه‌ی browser-extension داخل بسته).',
    manualTitle: 'راه دستی نصب افزونه:',
    manualSteps: 'فایل PersonalMarkdownLibrary-Extension را از داخل بسته استخراج کن، بعد در کروم به chrome://extensions برو، Developer mode را روشن کن، Load unpacked را بزن و پوشه‌ی استخراج‌شده را انتخاب کن. یا مسیر پوشه‌ی آماده‌ی افزونه را با دکمه‌ی زیر کپی کن و همان را انتخاب کن.',
    openExtPage: 'باز کردن صفحه‌ی افزونه‌های کروم',
    copyPath: 'کپی مسیر پوشه‌ی افزونه',
    pathCopied: 'مسیر پوشه‌ی افزونه کپی شد ✨',
  },
  en: {
    title: 'Inject into browser tab',
    guide: 'Place this document directly into a tab you choose: a file-upload field or an AI chat box. The dashboard alone cannot access other tabs, so a small companion extension is needed (installed once). The document is never auto-sent; you review and send it yourself.',
    steps: [
      'Press “Open the library Chrome window”; a separate Chrome window opens with the extension ready and the library dashboard inside it. Open your AI/chat tabs in that same window (the first time you may need to sign in there).',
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
    activate: 'Open the library Chrome window',
    retry: 'Try again',
    activateFail: 'The library Chrome window did not open. Try again; if it still fails, install or update Chrome.',
    extActive: 'Extension is active in this browser ✨',
    extInactive: 'Extension is not active in this browser yet.',
    extWhy: 'Why a separate window? Chrome does not allow an app to install an extension into your main profile, and while your main Chrome is open it ignores the load-extension command. So the app opens a separate Chrome window with its own profile where the extension is always active; your main Chrome is untouched. The desktop shortcut opens this same window.',
    activated: 'The library Chrome window opened with the extension active ✨ Open your AI tab there.',
    chromeNotFound: 'Chrome was not found on this computer; install the extension manually with Load unpacked (browser-extension folder in the bundle).',
    manualTitle: 'Manual extension install:',
    manualSteps: 'Extract the PersonalMarkdownLibrary-Extension file from the bundle, then in Chrome go to chrome://extensions, turn on Developer mode, press Load unpacked and select the extracted folder. Or copy the prepared extension folder path with the button below and select that.',
    openExtPage: 'Open Chrome extensions page',
    copyPath: 'Copy extension folder path',
    pathCopied: 'Extension folder path copied ✨',
  },
} as const;

export const injectStrings = (lang: Lang) => STR[lang];

export function ExtensionActivate({ lang, say, setError }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [status, setStatus] = useState<any>(null);
  const [failed, setFailed] = useState('');
  const [attempted, setAttempted] = useState(false);
  const [settled, setSettled] = useState(false);
  const domActive = typeof document !== 'undefined'
    && !!(document.documentElement.dataset as any).pmlExtension;
  const refresh = () => {
    api('/api/v1/extension/status').then(setStatus).catch(() => setStatus(null));
  };
  useEffect(refresh, []);
  const active = domActive || status?.active;
  const activate = async () => {
    setFailed('');
    setAttempted(true);
    setSettled(false);
    try {
      await post('/api/v1/extension/activate');
      say(t.activated);
      // Poll briefly: the library window's announce flips status live.
      [1500, 3500, 6000].forEach((ms) => setTimeout(refresh, ms));
      setTimeout(() => setSettled(true), 7000);
    } catch (e: any) {
      const msg = String(e?.message ?? e);
      const shown = msg.includes('chrome not found')
        ? t.chromeNotFound : t.activateFail;
      setFailed(shown);
      setError(shown);
    }
  };
  return (
    <div>
      <div className="classify-actions" style={{ marginTop: 8 }}>
        <button className="btn" onClick={activate}>
          <Icon name="spark" size={16} />{failed ? t.retry : t.activate}</button>
        <span className={active ? 'ok' : 'sub'}
          style={active ? { margin: 0, padding: '8px 14px' } : undefined}>
          {active ? t.extActive : t.extInactive}</span>
      </div>
      {failed && <p className="panel-sub" role="alert"
        style={{ marginTop: 10, color: 'var(--danger, #e07a6a)' }}>{failed}</p>}
      <p className="panel-sub" style={{ marginTop: 10 }}>{t.extWhy}</p>
      {(failed || (attempted && settled && !active)) && (
        <div style={{ marginTop: 6 }}>
          <div className="fl">{t.manualTitle}</div>
          <p className="panel-sub">{t.manualSteps}</p>
          <div className="classify-actions" style={{ marginTop: 4 }}>
            <button className="chip" onClick={async () => {
              try {
                await post('/api/v1/extension/open-extensions-page');
              } catch (e: any) { setError(t.activateFail); }
            }}>{t.openExtPage}</button>
            <button className="chip" disabled={!status?.extension_path}
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(status.extension_path);
                  say(t.pathCopied);
                } catch { setError(status?.extension_path ?? ''); }
              }}>{t.copyPath}</button>
            <button className="chip" onClick={async () => {
              try { await downloadFile('/api/v1/extension.zip', 'PersonalMarkdownLibrary-Extension.zip'); }
              catch (e: any) { setError(friendlyError(e, lang)); }
            }}>{t.downloadExt}</button>
          </div>
        </div>
      )}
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
        <button className="btn ghost" onClick={async () => {
          try { await downloadFile('/api/v1/extension.zip', 'PersonalMarkdownLibrary-Extension.zip'); }
          catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{t.downloadExt}</button>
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
