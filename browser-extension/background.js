// Personal Markdown Library — Inject background worker (v1.0.7).
// Bridges the local dashboard (via bridge.js content script on
// 127.0.0.1 only) to the user's own Chrome tabs: list tabs, inject
// ONE user-selected document into ONE user-selected tab. Never
// auto-sends; document content goes only into the chosen tab, only
// on the user's explicit click in the dashboard.
'use strict';

function isDashboardSender(sender) {
  try {
    const u = new URL(sender && sender.url || '');
    return u.protocol === 'http:' && u.hostname === '127.0.0.1';
  } catch (e) { return false; }
}

async function listTabs(excludeTabId) {
  const tabs = await chrome.tabs.query({});
  return tabs
    .filter((t) => /^https?:/.test(t.url || '') && t.id !== excludeTabId)
    .sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0))
    .map((t) => {
      let host = '';
      try { host = new URL(t.url).hostname; } catch (e) { /* noop */ }
      return {
        id: t.id, title: t.title || t.url, url: t.url, host,
        favIconUrl: t.favIconUrl || '', active: !!t.active,
      };
    });
}

async function runInject(tabId, payload) {
  await chrome.scripting.executeScript({
    target: { tabId }, files: ['inject-core.js'],
  });
  const [res] = await chrome.scripting.executeScript({
    target: { tabId },
    func: (p) => window.PMLInject.run(p),
    args: [payload],
  });
  return (res && res.result) || { ok: false, reason: 'no-result' };
}

async function inject(tabId, payload) {
  const tab = await chrome.tabs.get(tabId).catch(() => null);
  if (!tab || !/^https?:/.test(tab.url || '')) {
    return { ok: false, reason: 'tab-gone' };
  }
  const origin = new URL(tab.url).origin + '/*';
  const granted = await chrome.permissions.contains({ origins: [origin] });
  if (!granted) {
    // Permission prompts need a user gesture in an extension page;
    // a service worker cannot show one. Open our one-button page:
    // the user clicks «اجازه و اینجکت» once per site, then injection
    // runs there. Payload waits in session storage only.
    await chrome.storage.session.set({
      pmlPendingInject: { tabId, payload, origin, at: Date.now() },
    });
    await chrome.tabs.create({
      url: chrome.runtime.getURL('permission.html'),
    });
    return { ok: false, reason: 'permission-pending' };
  }
  try {
    const out = await runInject(tabId, payload);
    if (out.ok) {
      await chrome.tabs.update(tabId, { active: true }).catch(() => {});
      if (tab.windowId != null) {
        await chrome.windows.update(tab.windowId, { focused: true })
          .catch(() => {});
      }
    }
    return out;
  } catch (e) {
    return { ok: false, reason: 'inject-failed' };
  }
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || msg.source !== 'pml-bridge' || !isDashboardSender(sender)) {
    return false;
  }
  (async () => {
    try {
      if (msg.type === 'ping') {
        sendResponse({
          ok: true, version: chrome.runtime.getManifest().version,
        });
      } else if (msg.type === 'list-tabs') {
        sendResponse({
          ok: true,
          tabs: await listTabs(sender.tab && sender.tab.id),
        });
      } else if (msg.type === 'inject') {
        const p = msg.payload || {};
        if (typeof p.tabId !== 'number' || !p.markdown) {
          sendResponse({ ok: false, reason: 'bad-payload' });
          return;
        }
        sendResponse(await inject(p.tabId, {
          title: String(p.title || ''), filename: String(p.filename || 'document.md'),
          markdown: String(p.markdown), mode: 'auto',
        }));
      } else {
        sendResponse({ ok: false, reason: 'unknown' });
      }
    } catch (e) {
      sendResponse({ ok: false, reason: 'error' });
    }
  })();
  return true; // async sendResponse
});
