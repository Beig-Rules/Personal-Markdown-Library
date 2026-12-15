// Personal Markdown Library — dashboard bridge (v1.0.7).
// Content script on the local dashboard origin only (127.0.0.1).
// Announces the extension and relays dashboard requests
// (ping / list-tabs / inject) to the background worker via
// postMessage, so the panel is one dropdown + one button and the
// inject code never appears in the main flow.
(function () {
  'use strict';
  try {
    var version = chrome.runtime.getManifest().version;
    document.documentElement.dataset.pmlExtension = version;
    fetch('/api/v1/extension/announce', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ version: version }),
    }).catch(function () { /* app may be an older version */ });
  } catch (e) { /* never break the dashboard */ }

  window.addEventListener('message', function (event) {
    if (event.source !== window || !event.data ||
        event.data.source !== 'pml-dashboard' ||
        typeof event.data.id !== 'string') return;
    var id = event.data.id;
    function reply(result) {
      window.postMessage(
        { source: 'pml-extension', id: id, result: result },
        window.location.origin);
    }
    try {
      chrome.runtime.sendMessage(
        { source: 'pml-bridge', type: event.data.type,
          payload: event.data.payload },
        function (response) {
          if (chrome.runtime.lastError || !response) {
            reply({ ok: false, reason: 'no-extension' });
          } else {
            reply(response);
          }
        });
    } catch (e) {
      reply({ ok: false, reason: 'no-extension' });
    }
  });
})();
