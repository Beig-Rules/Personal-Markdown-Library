// One-button permission page (v1.0.7): shown only the first time
// the user injects into a site, because Chrome permission prompts
// need a click in an extension page. After granting, injection runs
// immediately and this tab closes itself.
'use strict';

const $ = (id) => document.getElementById(id);
let pending = null;

(async () => {
  try {
    const saved = await chrome.storage.session.get('pmlPendingInject');
    pending = saved.pmlPendingInject || null;
  } catch (e) { pending = null; }
  if (!pending) {
    $('guide').textContent =
      'درخواست اینجکتی در انتظار نیست. این تب را ببند و از داشبورد دوباره تلاش کن.';
    $('allow').disabled = true;
    return;
  }
  let host = pending.origin;
  try { host = new URL(pending.origin).hostname; } catch (e) { /* noop */ }
  $('guide').textContent =
    `برای گذاشتن سند در تب ${host}، یک بار اجازه بده. ` +
    'سند هرگز خودکار ارسال نمی‌شود؛ خودت بررسی و ارسال می‌کنی.';
})();

$('allow').addEventListener('click', async () => {
  if (!pending) return;
  $('allow').disabled = true;
  try {
    const granted = await chrome.permissions.request({
      origins: [pending.origin],
    });
    if (!granted) {
      $('status').textContent = 'اجازه داده نشد؛ اینجکت انجام نشد.';
      $('allow').disabled = false;
      return;
    }
    await chrome.scripting.executeScript({
      target: { tabId: pending.tabId }, files: ['inject-core.js'],
    });
    const [res] = await chrome.scripting.executeScript({
      target: { tabId: pending.tabId },
      func: (p) => window.PMLInject.run(p),
      args: [pending.payload],
    });
    const out = res && res.result;
    await chrome.storage.session.remove('pmlPendingInject');
    if (out && out.ok) {
      $('status').textContent = 'انجام شد ✨';
      await chrome.tabs.update(pending.tabId, { active: true })
        .catch(() => {});
      const me = await chrome.tabs.getCurrent().catch(() => null);
      if (me) setTimeout(() => chrome.tabs.remove(me.id), 600);
    } else {
      $('status').textContent =
        'در آن تب فیلد آپلود یا باکس چتی پیدا نشد.';
      $('allow').disabled = false;
    }
  } catch (e) {
    $('status').textContent = 'اینجکت انجام نشد؛ دوباره تلاش کن.';
    $('allow').disabled = false;
  }
});
