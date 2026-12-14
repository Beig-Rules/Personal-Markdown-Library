// Announces the companion extension to the local dashboard so the
// Inject panel can show real active/not-active status. Runs only on
// the local app origin (127.0.0.1); sends no document content.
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
})();
