// Personal Markdown Library — Inject popup (v1.0.3).
// Local only: fetches ONE user-selected document from the local app
// with a short-lived code, then injects it into the tab the user
// picks. Never auto-submits; the user reviews and sends manually.
'use strict';

const STR = {
  fa: {
    title: 'اینجکت سند به تب مرورگر',
    guide: 'کد اینجکت را از پنل «اینجکت» در داشبورد کتابخانه بگیر و اینجا بچسبان؛ بعد تب مقصد را انتخاب کن. سند فقط وارد همان تب می‌شود و هرگز خودکار ارسال نمی‌شود.',
    code: 'کد اینجکت', port: 'پورت برنامه', mode: 'مقصد',
    auto: 'خودکار (آپلود فایل، بعد چت)', file: 'فقط آپلود فایل', chat: 'فقط باکس چت',
    fetch: 'گرفتن سند از کتابخانه', tabs: 'تب مقصد را انتخاب کن',
    needCode: 'اول کد اینجکت را بچسبان.',
    fetching: 'در حال گرفتن سند…',
    fetched: (t) => `سند آماده است: ${t} — حالا تب مقصد را انتخاب کن.`,
    fetchFail: 'سند گرفته نشد؛ کد منقضی شده یا برنامه اجرا نیست. از داشبورد کد تازه بگیر.',
    injecting: 'در حال اینجکت…',
    okFile: 'فایل به فیلد آپلود آن تب پیوست شد ✨ خودت بررسی و ارسال کن.',
    okChat: 'متن سند در باکس چت آن تب گذاشته شد ✨ خودت بررسی و ارسال کن.',
    okFocused: 'متن سند در فیلد انتخاب‌شده گذاشته شد ✨ خودت بررسی و ارسال کن.',
    noTarget: 'در آن تب فیلد آپلود یا باکس چتی پیدا نشد. تب دیگری را امتحان کن یا از کپی/دانلود در داشبورد استفاده کن.',
    denied: 'اجازه‌ی دسترسی به آن تب داده نشد؛ اینجکت انجام نشد.',
    fail: 'اینجکت انجام نشد؛ تب دیگری را امتحان کن یا از کپی/دانلود در داشبورد استفاده کن.',
    langBtn: 'English',
  },
  en: {
    title: 'Inject document into a browser tab',
    guide: 'Get the inject code from the Inject panel in the library dashboard, paste it here, then pick the target tab. The document goes only into that tab and is never auto-sent.',
    code: 'Inject code', port: 'App port', mode: 'Target',
    auto: 'Automatic (file upload, then chat)', file: 'File upload only', chat: 'Chat box only',
    fetch: 'Fetch document from library', tabs: 'Pick the target tab',
    needCode: 'Paste the inject code first.',
    fetching: 'Fetching document…',
    fetched: (t) => `Document ready: ${t} — now pick the target tab.`,
    fetchFail: 'Could not fetch the document; the code expired or the app is not running. Get a fresh code from the dashboard.',
    injecting: 'Injecting…',
    okFile: 'File attached to that tab’s upload field ✨ Review and send it yourself.',
    okChat: 'Document text placed in that tab’s chat box ✨ Review and send it yourself.',
    okFocused: 'Document text placed in the focused field ✨ Review and send it yourself.',
    noTarget: 'No upload field or chat box found in that tab. Try another tab, or use copy/download in the dashboard.',
    denied: 'Permission for that tab was not granted; nothing was injected.',
    fail: 'Injection failed; try another tab, or use copy/download in the dashboard.',
    langBtn: 'فارسی',
  },
};

let lang = 'fa';
let docPayload = null;
const $ = (id) => document.getElementById(id);

function setStatus(msg, kind) {
  const el = $('status');
  el.textContent = msg;
  el.className = kind || '';
}

function applyLang() {
  const t = STR[lang];
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
  $('title').textContent = t.title;
  $('guide').textContent = t.guide;
  $('codeLabel').textContent = t.code;
  $('portLabel').textContent = t.port;
  $('modeLabel').textContent = t.mode;
  $('mode').options[0].textContent = t.auto;
  $('mode').options[1].textContent = t.file;
  $('mode').options[2].textContent = t.chat;
  $('fetchBtn').textContent = t.fetch;
  $('tabsLabel').textContent = t.tabs;
  $('langBtn').textContent = t.langBtn;
}

$('langBtn').addEventListener('click', () => {
  lang = lang === 'fa' ? 'en' : 'fa';
  chrome.storage?.local?.set({ pmlLang: lang })?.catch?.(() => undefined);
  applyLang();
});

async function fetchDocument() {
  const t = STR[lang];
  const code = $('code').value.trim();
  const port = parseInt($('port').value, 10) || 8766;
  if (!code) { setStatus(t.needCode, 'err'); return; }
  setStatus(t.fetching);
  try {
    const r = await fetch(`http://127.0.0.1:${port}/api/v1/inject/${encodeURIComponent(code)}`);
    if (!r.ok) throw new Error(String(r.status));
    docPayload = await r.json();
    const info = $('docInfo');
    info.style.display = 'block';
    info.textContent = `📄 ${docPayload.title} (${docPayload.filename})`;
    setStatus(t.fetched(docPayload.title), 'ok');
    chrome.storage?.local?.set({ pmlPort: port })?.catch?.(() => undefined);
  } catch (e) {
    docPayload = null;
    setStatus(t.fetchFail, 'err');
  }
}
$('fetchBtn').addEventListener('click', fetchDocument);
// Editing code/port after fetching invalidates the fetched document so
// a stale doc can never be injected (audit v1.0.5).
for (const id of ['code', 'port']) {
  $(id).addEventListener('input', () => {
    if (docPayload) { docPayload = null; $('docInfo').style.display = 'none'; }
  });
}

async function injectIntoTab(tab) {
  const t = STR[lang];
  if (!docPayload) { setStatus(t.needCode, 'err'); return; }
  setStatus(t.injecting);
  try {
    // Per-site permission, requested only for the chosen tab's origin.
    const origin = new URL(tab.url).origin + '/*';
    const granted = await chrome.permissions.request({ origins: [origin] });
    if (!granted) { setStatus(t.denied, 'err'); return; }
    await chrome.scripting.executeScript({
      target: { tabId: tab.id }, files: ['inject-core.js'],
    });
    const payload = { ...docPayload, mode: $('mode').value };
    const [res] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (p) => window.PMLInject.run(p),
      args: [payload],
    });
    const out = res && res.result;
    if (out && out.ok) {
      setStatus(out.kind === 'file' ? t.okFile
        : out.kind === 'chat' ? t.okChat : t.okFocused, 'ok');
      chrome.tabs.update(tab.id, { active: true });
    } else if (out && out.reason === 'no-target') {
      setStatus(t.noTarget, 'err');
    } else {
      setStatus(t.fail, 'err');
    }
  } catch (e) {
    setStatus(t.fail, 'err');
  }
}

async function listTabs() {
  let tabs = [];
  try { tabs = await chrome.tabs.query({}); }
  catch (e) { setStatus(STR[lang].fail, 'err'); return; }
  const box = $('tabs');
  box.innerHTML = '';
  tabs
    .filter((tab) => /^https?:/.test(tab.url || ''))
    .forEach((tab) => {
      const btn = document.createElement('button');
      btn.className = 'tab';
      const img = document.createElement('img');
      img.src = tab.favIconUrl || 'icon-48.png';
      img.alt = '';
      const span = document.createElement('span');
      span.textContent = tab.title || tab.url;
      const small = document.createElement('small');
      try { small.textContent = new URL(tab.url).hostname; } catch (e) { /* noop */ }
      btn.append(img, span, small);
      btn.addEventListener('click', () => injectIntoTab(tab));
      box.appendChild(btn);
    });
}

(async () => {
  try {
    const saved = await chrome.storage.local.get(['pmlLang', 'pmlPort']);
    if (saved.pmlLang === 'en' || saved.pmlLang === 'fa') lang = saved.pmlLang;
    if (saved.pmlPort) $('port').value = saved.pmlPort;
  } catch (e) { /* storage unavailable */ }
  applyLang();
  listTabs();
})();
