import { useCallback, useEffect, useRef, useState } from 'react';
import { EditorView, basicSetup } from 'codemirror';
import { markdown } from '@codemirror/lang-markdown';
import { languages } from '@codemirror/language-data';
import { keymap } from '@codemirror/view';
import { Prec } from '@codemirror/state';
import { api, post, put, assetUrl, Doc } from './api';
import { strings, Lang } from './manage';
import { friendlyError } from './errors';

const S = { fa: strings('fa'), en: strings('en') } as const;

const editorTheme = EditorView.theme({
  '&': { backgroundColor: 'transparent', color: 'var(--ink)', height: '100%' },
  '.cm-content': { fontFamily: 'Vazirmatn, Tahoma, monospace', fontSize: '15.5px',
    lineHeight: '1.9', caretColor: 'var(--gold2)', unicodeBidi: 'plaintext' },
  '.cm-gutters': { backgroundColor: 'rgba(0,0,0,.25)', color: 'var(--muted)',
    borderInlineEnd: '1px solid var(--line)' },
  '.cm-activeLine': { backgroundColor: 'rgba(212,175,105,.08)' },
  '.cm-activeLineGutter': { backgroundColor: 'rgba(212,175,105,.14)' },
  '&.cm-focused': { outline: 'none' },
  '.cm-selectionBackground, &.cm-focused .cm-selectionBackground':
    { backgroundColor: 'rgba(212,175,105,.35) !important' },
});

export function EditorPage({ docId, lang, onBack, say, setError }: {
  docId: string; lang: Lang; onBack: () => void;
  say: (m: string) => void; setError: (m: string) => void;
}) {
  const s = S[lang];
  const hostRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const [doc, setDoc] = useState<Doc | null>(null);
  const [baseHash, setBaseHash] = useState('');
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [previewHtml, setPreviewHtml] = useState('');
  const [conflict, setConflict] = useState<any>(null);
  const [meta, setMeta] = useState('');
  const stateRef = useRef({ baseHash: '', dirty: false });
  stateRef.current = { baseHash, dirty };
  const previewTimer = useRef<number>(0);

  const requestPreview = useCallback((content: string) => {
    window.clearTimeout(previewTimer.current);
    previewTimer.current = window.setTimeout(async () => {
      try {
        const r = await post(`/api/v1/documents/${docId}/preview`, { content });
        setPreviewHtml(r.html);
      } catch { /* preview is best-effort */ }
    }, 350);
  }, [docId]);

  const save = useCallback(async (opts: { force?: boolean; saveAsCopy?: boolean } = {}) => {
    const view = viewRef.current;
    if (!view) return;
    setSaving(true);
    try {
      const r = await put(`/api/v1/documents/${docId}/content`, {
        content: view.state.doc.toString(),
        base_hash: stateRef.current.baseHash,
        force: !!opts.force, save_as_copy: !!opts.saveAsCopy,
      });
      if (r.base_hash) setBaseHash(r.base_hash);
      setDirty(false); setConflict(null); say(s.saved);
      if (r.document) setDoc(r.document);
    } catch (e: any) {
      if (e.status === 409 && e.detail?.error === 'external_change_conflict') {
        setConflict(e.detail);
      } else setError(friendlyError(e, lang));
    } finally { setSaving(false); }
  }, [docId, s.saved, say, setError]);
  const saveRef = useRef(save);
  saveRef.current = save;

  const load = useCallback(async () => {
    const ed = await api(`/api/v1/documents/${docId}/editor`);
    setDoc(ed.document); setBaseHash(ed.base_hash);
    setMeta(`${ed.encoding} · ${ed.newline}`);
    setDirty(false); setConflict(null);
    const view = viewRef.current;
    if (view) {
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: ed.content } });
      setDirty(false);
    }
    requestPreview(ed.content);
    return ed;
  }, [docId, requestPreview]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const ed = await api(`/api/v1/documents/${docId}/editor`);
        if (cancelled || !hostRef.current) return;
        setDoc(ed.document); setBaseHash(ed.base_hash);
        setMeta(`${ed.encoding} · ${ed.newline}`);
        const view = new EditorView({
          doc: ed.content,
          parent: hostRef.current,
          extensions: [
            basicSetup,
            markdown({ codeLanguages: languages }),
            EditorView.lineWrapping,
            editorTheme,
            Prec.highest(keymap.of([{
              key: 'Mod-s', preventDefault: true,
              run: () => { saveRef.current(); return true; },
            }])),
            EditorView.updateListener.of((u) => {
              if (u.docChanged) {
                setDirty(true);
                requestPreview(u.state.doc.toString());
              }
            }),
          ],
        });
        viewRef.current = view;
        requestPreview(ed.content);
      } catch (e: any) { setError(friendlyError(e, lang)); }
    })();
    return () => { cancelled = true; viewRef.current?.destroy(); viewRef.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [docId]);

  useEffect(() => {
    const guard = (e: BeforeUnloadEvent) => {
      if (stateRef.current.dirty) { e.preventDefault(); e.returnValue = ''; }
    };
    addEventListener('beforeunload', guard);
    return () => removeEventListener('beforeunload', guard);
  }, []);

  return (
    <div className="page">
      <div className="editor-bar">
        <button className="chip" onClick={() => {
          if (dirty && !confirm(s.unsaved)) return;
          onBack();
        }}>← {s.back}</button>
        <b className="grow">{doc?.title ?? s.loading}</b>
        <span className="src">{meta}</span>
        <span className={dirty ? 'dirty-dot on' : 'dirty-dot'} title={dirty ? s.dirty : s.clean}>
          {dirty ? `● ${s.dirty}` : `✓ ${s.clean}`}</span>
        <button className="btn" disabled={saving} onClick={() => save()}>
          {saving ? s.saving : `${s.save} (Ctrl+S)`}</button>
      </div>
      {conflict && (
        <div className="panel conflict">
          <h3>⚠️ {s.conflict}</h3>
          <p>{s.conflictSub}</p>
          <pre className="diff" dir="ltr">{conflict.diff}</pre>
          <div className="modal-actions">
            <button className="btn ghost" onClick={async () => { try { await load(); } catch (e: any) { setError(friendlyError(e, lang)); } }}>{s.reload}</button>
            <button className="btn ghost" onClick={() => save({ saveAsCopy: true })}>{s.saveCopy}</button>
            <button className="btn" onClick={() => save({ force: true })}>{s.overwrite}</button>
          </div>
        </div>
      )}
      <div className="editor-grid">
        <div className="panel editor-host" ref={hostRef} dir={lang === 'fa' ? 'rtl' : 'ltr'} />
        <div className="panel">
          <h3>{s.preview}</h3>
          <div className="docview" dangerouslySetInnerHTML={{ __html: assetUrl(previewHtml) }} />
        </div>
      </div>
    </div>
  );
}

