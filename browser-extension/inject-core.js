// Personal Markdown Library — injection core (v1.0.3).
// Runs inside the user-chosen tab only, at the user's explicit action.
// Order: file-upload input -> AI chat composer -> focused text field.
// NEVER submits/sends; the user reviews and sends manually.
(function () {
  'use strict';

  var CHAT_SELECTORS = [
    '#prompt-textarea',                       // ChatGPT
    'div.ProseMirror[contenteditable="true"]', // Claude
    'rich-textarea .ql-editor',               // Gemini
    'div[contenteditable="true"][role="textbox"]',
    'textarea[placeholder*="message" i]',
    'textarea[placeholder*="پیام"]',
    'div[contenteditable="true"]',
    'textarea',
  ];

  // Pure decision logic (unit-tested): candidates are
  // {kind: 'file'|'chat'|'focused', accept?: string, visible?: bool}.
  function acceptCompatible(accept) {
    var a = (accept || '').toLowerCase().trim();
    if (!a || a.indexOf('*/*') >= 0) return true;
    return /\.md|\.markdown|\.txt|markdown|text\//.test(a);
  }

  function chooseTarget(candidates, mode) {
    var usable = (candidates || []).filter(function (c) {
      if (!c || !c.kind || c.disabled) return false;
      // Never attach a .md to an input that only accepts e.g. images:
      // the site would reject it while we report success (audit v1.0.5).
      if (c.kind === 'file' && !acceptCompatible(c.accept)) return false;
      return true;
    });
    function first(kind) {
      return usable.filter(function (c) { return c.kind === kind; })[0] || null;
    }
    if (mode === 'file') return first('file');
    if (mode === 'chat') return first('chat') || first('focused');
    // auto: file-upload field first, then chat composer, then focused.
    return first('file') || first('chat') || first('focused');
  }

  function promptText(title, markdown) {
    return '# ' + title + '\n\n' + markdown;
  }

  function isVisible(el) {
    if (!el) return false;
    var r = el.getBoundingClientRect && el.getBoundingClientRect();
    var style = el.ownerDocument && el.ownerDocument.defaultView
      ? el.ownerDocument.defaultView.getComputedStyle(el) : null;
    if (style && (style.display === 'none' || style.visibility === 'hidden')) return false;
    return !r || (r.width > 0 && r.height > 0);
  }

  function collectCandidates(doc) {
    var out = [];
    // File inputs: prefer ones accepting markdown/text/anything.
    var inputs = Array.prototype.slice.call(
      doc.querySelectorAll('input[type="file"]'));
    inputs.sort(function (a, b) {
      function score(el) {
        var accept = (el.getAttribute('accept') || '').toLowerCase();
        if (!accept || accept.indexOf('*') >= 0) return 2;
        if (/\.md|markdown|text/.test(accept)) return 3;
        return 0;
      }
      return score(b) - score(a);
    });
    inputs.forEach(function (el) {
      if (!el.disabled)
        out.push({ kind: 'file', el: el, accept: el.getAttribute('accept') || '' });
    });
    for (var i = 0; i < CHAT_SELECTORS.length; i++) {
      var els = doc.querySelectorAll(CHAT_SELECTORS[i]);
      for (var j = 0; j < els.length; j++) {
        if (isVisible(els[j]) && !els[j].disabled && !els[j].readOnly) {
          out.push({ kind: 'chat', el: els[j], selector: CHAT_SELECTORS[i] });
          break;
        }
      }
      if (out.some(function (c) { return c.kind === 'chat'; })) break;
    }
    var active = doc.activeElement;
    if (active && (active.tagName === 'TEXTAREA' ||
        (active.tagName === 'INPUT' && /text|search|url/.test(active.type || 'text')) ||
        active.isContentEditable)) {
      out.push({ kind: 'focused', el: active });
    }
    return out;
  }

  function attachFile(input, filename, markdown) {
    var file = new File([markdown], filename || 'document.md',
      { type: 'text/markdown' });
    var dt = new DataTransfer();
    dt.items.add(file);
    input.files = dt.files;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
    return input.files && input.files.length === 1;
  }

  function insertText(el, text) {
    el.focus();
    if (el.tagName === 'TEXTAREA' || el.tagName === 'INPUT') {
      var proto = el.tagName === 'TEXTAREA'
        ? window.HTMLTextAreaElement.prototype
        : window.HTMLInputElement.prototype;
      var setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
      var next = el.value ? el.value.replace(/\s*$/, '') + '\n\n' + text : text;
      setter.call(el, next);
      el.dispatchEvent(new InputEvent('input',
        { bubbles: true, inputType: 'insertText', data: text }));
      el.dispatchEvent(new Event('change', { bubbles: true }));
      return el.value.indexOf(text.slice(0, 40)) >= 0;
    }
    // contenteditable (ChatGPT/Claude/Gemini composers)
    var sel = window.getSelection();
    if (sel) {
      sel.selectAllChildren(el);
      sel.collapseToEnd();
    }
    var ok = false;
    try { ok = document.execCommand('insertText', false, text); } catch (e) { ok = false; }
    if (!ok) {
      el.textContent = (el.textContent ? el.textContent + '\n\n' : '') + text;
      el.dispatchEvent(new InputEvent('input',
        { bubbles: true, inputType: 'insertText', data: text }));
    }
    // Contenteditable composers normalize newlines, so verify on
    // whitespace-collapsed text (v1.0.4: insert succeeded but the
    // exact-substring check reported failure).
    var squash = function (s) {
      return (s || '').replace(/[^\p{L}\p{N}]+/gu, '');
    };
    return squash(el.textContent).indexOf(squash(text).slice(0, 40)) >= 0;
  }

  function run(payload) {
    try {
      var candidates = collectCandidates(document);
      var target = chooseTarget(candidates, payload.mode || 'auto');
      if (!target) return { ok: false, reason: 'no-target' };
      if (target.kind === 'file') {
        var attached = attachFile(target.el, payload.filename, payload.markdown);
        return attached
          ? { ok: true, kind: 'file' }
          : { ok: false, reason: 'attach-failed' };
      }
      var inserted = insertText(target.el,
        promptText(payload.title || payload.filename || 'Document', payload.markdown));
      return inserted
        ? { ok: true, kind: target.kind }
        : { ok: false, reason: 'insert-failed' };
    } catch (e) {
      return { ok: false, reason: String(e && e.message || e) };
    }
  }

  var api = {
    CHAT_SELECTORS: CHAT_SELECTORS,
    chooseTarget: chooseTarget,
    promptText: promptText,
    collectCandidates: collectCandidates,
    run: run,
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (typeof window !== 'undefined') window.PMLInject = api;
})();
