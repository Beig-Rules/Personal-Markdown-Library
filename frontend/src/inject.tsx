// Inject panel (v1.0.7 redesign): two clean states, nothing else.
//  - Extension not installed: one small card, one sentence, three
//    short steps with buttons. Installs on the user's SAME Chrome.
//  - Extension active: ONE row — tab dropdown + Inject button.
// The extension bridge (bridge.js ↔ background.js) hides the inject
// code and every intermediate step. Copy/download live in a small
// «راه‌های دیگر» menu only.
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, post, downloadFile, Doc } from './api';
import { friendlyError } from './errors';
import { Icon } from './icons';
import { Dropdown } from './dropdown';

type Lang = 'fa' | 'en';

const STR = {
  fa: {
    title: 'اینجکت به تب مرورگر',
    installLine: 'برای اینجکت، افزونه‌ی کتابخانه را یک بار روی همین کروم نصب کن.',
    step1: 'افزونه را دانلود و استخراج کن.',
    downloadExt: 'دانلود افزونه',
    step2: 'در صفحه‌ی افزونه‌ها Developer mode را روشن کن و Load unpacked را بزن.',
    openExtPage: 'باز کردن صفحه‌ی افزونه‌های کروم',
    step3: 'پوشه‌ی استخراج‌شده‌ی افزونه را انتخاب کن.',
    copyPath: 'کپی مسیر پوشه',
    pathCopied: 'مسیر پوشه کپی شد ✨',
    checking: 'در حال بررسی افزونه…',
    pickTab: 'تب مقصد را انتخاب کن',
    noTabs: 'تب بازی پیدا نشد؛ یک تب چت یا آپلود باز کن و تازه‌سازی کن.',
    refreshTabs: 'تازه‌سازی تب‌ها',
    inject: 'اینجکت',
    injecting: 'در حال اینجکت…',
    okFile: 'فایل به فیلد آپلود آن تب پیوست شد ✨ خودت بررسی و ارسال کن.',
    okChat: 'متن سند در باکس چت آن تب گذاشته شد ✨ خودت بررسی و ارسال کن.',
    permissionPending: 'در تب تازه‌ای که باز شد «اجازه و اینجکت» را بزن؛ فقط بار اول برای هر سایت لازم است.',
    noTarget: 'در آن تب فیلد آپلود یا باکس چتی پیدا نشد؛ تب دیگری را انتخاب کن.',
    tabGone: 'آن تب دیگر باز نیست؛ تب دیگری را انتخاب کن.',
    injectFail: 'اینجکت انجام نشد؛ دوباره تلاش کن.',
    extActive: 'افزونه فعال است ✨',
    otherWays: 'راه‌های دیگر',
    copyMd: 'کپی متن مارک‌داون',
    copyPrompt: 'کپی به‌صورت پرامپت آماده',
    downloadMd: 'دانلود فایل MD',
    copied: 'کپی شد ✨',
    separateWindow: 'باز کردن پنجره‌ی کروم جدا با افزونه',
    separateDone: 'پنجره‌ی کروم جدا با افزونه‌ی فعال باز شد ✨',
    separateFail: 'پنجره‌ی جدا باز نشد؛ کروم را نصب یا به‌روز کن.',
  },
  en: {
    title: 'Inject into browser tab',
    installLine: 'To inject, install the library extension once on this Chrome.',
    step1: 'Download and extract the extension.',
    downloadExt: 'Download extension',
    step2: 'On the extensions page, turn on Developer mode and press Load unpacked.',
    openExtPage: 'Open Chrome extensions page',
    step3: 'Select the extracted extension folder.',
    copyPath: 'Copy folder path',
    pathCopied: 'Folder path copied ✨',
    checking: 'Checking the extension…',
    pickTab: 'Pick the target tab',
    noTabs: 'No open tab found; open a chat or upload tab and refresh.',
    refreshTabs: 'Refresh tabs',
    inject: 'Inject',
    injecting: 'Injecting…',
    okFile: 'File attached to that tab’s upload field ✨ Review and send it yourself.',
    okChat: 'Document text placed in that tab’s chat box ✨ Review and send it yourself.',
    permissionPending: 'Press “Allow & inject” in the new tab that opened; needed only the first time per site.',
    noTarget: 'No upload field or chat box in that tab; pick another tab.',
    tabGone: 'That tab is no longer open; pick another tab.',
    injectFail: 'Injection failed; try again.',
    extActive: 'Extension is active ✨',
    otherWays: 'Other ways',
    copyMd: 'Copy Markdown text',
    copyPrompt: 'Copy as ready prompt',
    downloadMd: 'Download .md file',
    copied: 'Copied ✨',
    separateWindow: 'Open a separate Chrome window with the extension',
    separateDone: 'Separate Chrome window opened with the extension active ✨',
    separateFail: 'The separate window did not open; install or update Chrome.',
  },
} as const;

export const injectStrings = (lang: Lang) => STR[lang];

interface BridgeTab { id: number; title: string; host: string; favIconUrl?: string }

/** postMessage bridge to the extension content script on this origin. */
function bridge(type: string, payload?: any, timeoutMs = 2500): Promise<any> {
  return new Promise((resolve) => {
    const id = `pml-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const timer = setTimeout(() => {
      window.removeEventListener('message', onMsg);
      resolve({ ok: false, reason: 'no-extension' });
    }, timeoutMs);
    const onMsg = (e: MessageEvent) => {
      if (e.source !== window || e.data?.source !== 'pml-extension'
          || e.data?.id !== id) return;
      clearTimeout(timer);
      window.removeEventListener('message', onMsg);
      resolve(e.data.result ?? { ok: false, reason: 'no-extension' });
    };
    window.addEventListener('message', onMsg);
    window.postMessage({ source: 'pml-dashboard', id, type, payload },
      window.location.origin);
  });
}

/** Live extension state: ping now, then keep pinging while mounted
 * so installing the extension flips the panel without a reload. */
function useExtension() {
  const [active, setActive] = useState<boolean | null>(null);
  useEffect(() => {
    let alive = true;
    const check = async () => {
      const dom = !!(document.documentElement.dataset as any).pmlExtension;
      const r = await bridge('ping', undefined, 900);
      if (alive) setActive(!!(r?.ok || dom));
    };
    check();
    const iv = setInterval(check, 3000);
    return () => { alive = false; clearInterval(iv); };
  }, []);
  return active;
}

function InstallCard({ lang, say, setError }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [extPath, setExtPath] = useState('');
  useEffect(() => {
    api('/api/v1/extension/status')
      .then((s) => setExtPath(s?.extension_path ?? ''))
      .catch(() => setExtPath(''));
  }, []);
  const steps = [
    {
      text: t.step1,
      btn: t.downloadExt,
      act: async () => {
        try {
          await downloadFile('/api/v1/extension.zip',
            'PersonalMarkdownLibrary-Extension.zip');
        } catch (e: any) { setError(friendlyError(e, lang)); }
      },
    },
    {
      text: t.step2,
      btn: t.openExtPage,
      act: async () => {
        try { await post('/api/v1/extension/open-extensions-page'); }
        catch (e: any) { setError(friendlyError(e, lang)); }
      },
    },
    {
      text: t.step3,
      btn: t.copyPath,
      act: async () => {
        if (!extPath) return;
        try {
          await navigator.clipboard.writeText(extPath);
          say(t.pathCopied);
        } catch { setError(extPath); }
      },
    },
  ];
  return (
    <div className="inject-install">
      <p className="inject-line">{t.installLine}</p>
      {steps.map((s, i) => (
        <div className="inject-step" key={i}>
          <span className="inject-num">{(i + 1).toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')}</span>
          <span className="inject-step-text">{s.text}</span>
          <button className="btn ghost inject-step-btn" onClick={s.act}>
            {s.btn}</button>
        </div>
      ))}
    </div>
  );
}

function OtherWays({ doc, markdown, lang, say, setError }: {
  doc: Doc; markdown: string; lang: Lang;
  say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [open, setOpen] = useState(false);
  const copy = async (text: string) => {
    try { await navigator.clipboard.writeText(text); say(t.copied); }
    catch { setError(t.copyMd); }
  };
  return (
    <div className="inject-other">
      <button className="inject-other-btn" aria-expanded={open}
        onClick={() => setOpen(!open)}>{t.otherWays} ▾</button>
      {open && (
        <div className="inject-other-menu">
          <button className="chip" onClick={() => copy(markdown)}>
            {t.copyMd}</button>
          <button className="chip"
            onClick={() => copy(`# ${doc.title}\n\n${markdown}`)}>
            {t.copyPrompt}</button>
          <button className="chip" onClick={() => {
            const url = URL.createObjectURL(
              new Blob([markdown], { type: 'text/markdown' }));
            const a = document.createElement('a');
            a.href = url; a.download = doc.filename; a.click();
            URL.revokeObjectURL(url);
          }}>{t.downloadMd}</button>
          <button className="chip" onClick={async () => {
            try {
              await post('/api/v1/extension/activate');
              say(t.separateDone);
            } catch { setError(t.separateFail); }
          }}>{t.separateWindow}</button>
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
  const active = useExtension();
  const [tabs, setTabs] = useState<BridgeTab[]>([]);
  const [tabId, setTabId] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const loadedFor = useRef(false);

  const loadTabs = useCallback(async () => {
    const r = await bridge('list-tabs');
    if (r?.ok && Array.isArray(r.tabs)) {
      setTabs(r.tabs);
      setTabId((cur) =>
        r.tabs.some((x: BridgeTab) => String(x.id) === cur)
          ? cur : String(r.tabs[0]?.id ?? ''));
    }
  }, []);

  useEffect(() => {
    if (active && !loadedFor.current) {
      loadedFor.current = true;
      loadTabs();
    }
    if (!active) loadedFor.current = false;
  }, [active, loadTabs]);

  const inject = async () => {
    if (!tabId || busy) return;
    setBusy(true);
    setStatus(t.injecting);
    const r = await bridge('inject', {
      tabId: Number(tabId), title: doc.title,
      filename: doc.filename, markdown,
    }, 15000);
    setBusy(false);
    if (r?.ok) {
      const msg = r.kind === 'file' ? t.okFile : t.okChat;
      setStatus(msg);
      say(msg);
    } else if (r?.reason === 'permission-pending') {
      setStatus(t.permissionPending);
    } else if (r?.reason === 'no-target') {
      setStatus(t.noTarget);
    } else if (r?.reason === 'tab-gone') {
      setStatus(t.tabGone);
      loadTabs();
    } else {
      setStatus(t.injectFail);
    }
  };

  return (
    <div className="panel inject-panel">
      <h3><Icon name="spark" size={18} />{t.title}</h3>
      {active === null && <p className="inject-line">{t.checking}</p>}
      {active === false && (
        <InstallCard lang={lang} say={say} setError={setError} />)}
      {active === true && (
        <>
          <div className="inject-row">
            <Dropdown value={tabId} ariaLabel={t.pickTab}
              placeholder={t.pickTab}
              options={tabs.map((x) => ({
                value: String(x.id),
                label: x.host ? `${x.title} — ${x.host}` : x.title,
              }))}
              onChange={setTabId} />
            <button className="btn inject-go" disabled={!tabId || busy}
              onClick={inject}>
              <Icon name="spark" size={16} />{t.inject}</button>
            <button className="chip inject-refresh" title={t.refreshTabs}
              aria-label={t.refreshTabs} onClick={loadTabs}>
              <Icon name="refresh" size={15} /></button>
          </div>
          {tabs.length === 0 && <p className="inject-line">{t.noTabs}</p>}
          {status && <p className="inject-status" role="status">{status}</p>}
        </>
      )}
      <OtherWays doc={doc} markdown={markdown} lang={lang}
        say={say} setError={setError} />
    </div>
  );
}

/** Settings section: same two states, compact. */
export function ExtensionActivate({ lang, say, setError }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const active = useExtension();
  if (active === null) return <p className="inject-line">{t.checking}</p>;
  if (active) return <p className="inject-line ok">{t.extActive}</p>;
  return <InstallCard lang={lang} say={say} setError={setError} />;
}
