import { useCallback, useEffect, useRef, useState } from 'react';
import { api, post, Doc, Library } from './api';
import { friendlyError } from './errors';
import { Icon, BrowseButton, relativeToLibrary } from './icons';
import { Dropdown } from './dropdown';

export type Lang = 'fa' | 'en';

const S = {
  fa: {
    create: 'سند تازه', library: 'کتابخانه', folder: 'پوشه‌ی داخل کتابخانه (خالی = ریشه)', filename: 'نام فایل، مثل یادداشت.md',
    createGuide: 'نام فایل را بنویس و «سند تازه» را بزن؛ سند ساخته می‌شود و ویرایشگر همان لحظه باز می‌شود تا متنش را بنویسی.',
    trashGuide: 'سند حذف‌شده اول به اینجا می‌آید و هنوز پاک نشده است. می‌توانی آن را برگردانی، یا با تأیید دوباره همیشگی حذفش کنی.',
    folderOutside: 'پوشه‌ی انتخاب‌شده داخل این کتابخانه نیست؛ پوشه‌ای داخل کتابخانه انتخاب کن یا مسیر نسبی را دستی بنویس.',
    title: 'عنوان', template: 'قالب', tplFm: 'با فرانت‌متر (شناسه و تاریخ)', tplBlank: 'خالی',
    cancel: 'انصراف', save: 'ذخیره', saving: 'در حال ذخیره…', saved: 'ذخیره شد ✨',
    dirty: 'تغییر ذخیره‌نشده', clean: 'همه‌چیز ذخیره است', preview: 'پیش‌نمایش زنده',
    conflict: 'فایل بیرون از برنامه تغییر کرده است', conflictSub: 'نسخه‌ی روی دیسک با نسخه‌ای که باز کردی فرق دارد. یکی را انتخاب کن:',
    reload: 'بارگذاری دوباره از دیسک', overwrite: 'بازنویسی با ویرایش من', saveCopy: 'ذخیره به‌صورت کپی',
    back: 'بازگشت', edit: 'ویرایش', move: 'جابه‌جایی / تغییر نام', archive: 'بایگانی',
    unarchive: 'بازگردانی از بایگانی', trash: 'سطل بازیابی', archived: 'بایگانی‌شده‌ها',
    toTrash: 'فرستادن به سطل بازیابی', restore: 'بازگردانی', permDelete: 'حذف همیشگی',
    permConfirm: 'مطمئنم؛ همیشگی حذف شود', originalPath: 'مسیر اصلی', trashedAt: 'زمان حذف',
    frontmatter: 'نوشتن طبقه‌بندی در فرانت‌متر', fmPreview: 'پیش‌نمایش تغییر فرانت‌متر',
    fmApply: 'اعمال روی فایل', fmNone: 'تغییری لازم نیست؛ فرانت‌متر به‌روز است.',
    history: 'تاریخچه‌ی نسخه‌ها', historyEmpty: 'هنوز نسخه‌ی پشتیبانی نیست؛ با اولین ذخیره ساخته می‌شود.',
    diff: 'تفاوت با نسخه‌ی فعلی', restoreVersion: 'بازگردانی این نسخه',
    movePreview: 'پیش‌نمایش اثر روی لینک‌ها', incoming: 'سندهایی که به این سند لینک داده‌اند',
    outgoing: 'لینک‌های داخلی این سند که می‌شکنند', updateLinks: 'لینک‌ها را هم به‌روز کن',
    destExists: 'مقصد از قبل وجود دارد؛ برای امنیت بازنویسی نمی‌شود. نام یا پوشه‌ی دیگری انتخاب کن.', applyMove: 'انجام جابه‌جایی',
    none: 'موردی نیست.', loading: 'در حال بارگذاری…', close: 'بستن',
    unsaved: 'تغییر ذخیره‌نشده داری؛ بدون ذخیره بروی؟',
  },
  en: {
    create: 'New document', library: 'Library', folder: 'Folder inside the library (empty = root)', filename: 'Filename, e.g. note.md',
    createGuide: 'Type a filename and press “New document”; the document is created and the editor opens immediately so you can write.',
    trashGuide: 'Deleted documents land here first and are not gone yet. Restore them, or confirm again to delete permanently.',
    folderOutside: 'The picked folder is not inside this library; pick a folder inside it or type the relative path.',
    title: 'Title', template: 'Template', tplFm: 'With frontmatter (id + dates)', tplBlank: 'Blank',
    cancel: 'Cancel', save: 'Save', saving: 'Saving…', saved: 'Saved ✨',
    dirty: 'Unsaved changes', clean: 'All saved', preview: 'Live preview',
    conflict: 'The file changed outside the app', conflictSub: 'The on-disk version differs from the one you opened. Choose:',
    reload: 'Reload from disk', overwrite: 'Overwrite with my edit', saveCopy: 'Save as copy',
    back: 'Back', edit: 'Edit', move: 'Move / rename', archive: 'Archive',
    unarchive: 'Unarchive', trash: 'Trash', archived: 'Archived',
    toTrash: 'Move to trash', restore: 'Restore', permDelete: 'Delete permanently',
    permConfirm: 'Yes, delete permanently', originalPath: 'Original path', trashedAt: 'Trashed at',
    frontmatter: 'Write classification to frontmatter', fmPreview: 'Frontmatter change preview',
    fmApply: 'Apply to file', fmNone: 'No change needed; frontmatter is up to date.',
    history: 'Version history', historyEmpty: 'No recovery copies yet; the first save creates one.',
    diff: 'Diff vs current', restoreVersion: 'Restore this version',
    movePreview: 'Link-impact preview', incoming: 'Documents linking to this one',
    outgoing: 'Internal links that would break', updateLinks: 'Update links too',
    destExists: 'Destination already exists and will not be overwritten. Choose another name or folder.', applyMove: 'Move',
    none: 'Nothing here.', loading: 'Loading…', close: 'Close',
    unsaved: 'You have unsaved changes; leave without saving?',
  },
} as const;

export const strings = (lang: Lang) => S[lang];

function Modal({ title, onClose, children }: any) {
  return (
    <div className="modal-back" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head"><h3>{title}</h3>
          <button className="chip" onClick={onClose} aria-label="بستن / Close">✕</button></div>
        {children}
      </div>
    </div>
  );
}

export function CreateDialog({ lang, libraries, onClose, onCreated, setError }: {
  lang: Lang; libraries: Library[]; onClose: () => void;
  onCreated: (d: Doc) => void; setError: (m: string) => void;
}) {
  const s = S[lang];
  const [libraryId, setLibraryId] = useState(libraries[0]?.id ?? '');
  const [folder, setFolder] = useState('');
  const [filename, setFilename] = useState('');
  const [title, setTitle] = useState('');
  const [template, setTemplate] = useState('frontmatter');
  return (
    <Modal title={s.create} onClose={onClose}>
      <p className="panel-sub">{s.createGuide}</p>
      {libraries.length > 0 && (<>
        <label className="fl">{s.library}</label>
        <Dropdown ariaLabel={s.library} value={libraryId}
          options={libraries.map((l) => ({ value: l.id, label: l.name }))}
          onChange={setLibraryId} />
      </>)}
      <label className="fl">{s.folder}</label>
      <div className="path-row">
        <input type="text" dir="ltr" value={folder} placeholder="guides"
          onChange={(e) => setFolder(e.target.value)} />
        <BrowseButton lang={lang} setError={setError} onPick={(picked) => {
          const lib = libraries.find((l) => l.id === libraryId);
          const rel = lib ? relativeToLibrary(picked, lib.root_path) : null;
          if (rel === null) setError(s.folderOutside); else setFolder(rel);
        }} />
      </div>
      <label className="fl">{s.filename}</label>
      <input type="text" dir="ltr" value={filename} placeholder="new-note.md"
        onChange={(e) => setFilename(e.target.value)} />
      <label className="fl">{s.title}</label>
      <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} />
      <label className="fl">{s.template}</label>
      <Dropdown ariaLabel={s.template} value={template}
        options={[{ value: 'frontmatter', label: s.tplFm },
          { value: 'blank', label: s.tplBlank }]}
        onChange={setTemplate} />
      <div className="modal-actions">
        <button className="btn ghost" onClick={onClose}>{s.cancel}</button>
        <button className="btn" disabled={!filename.trim()} onClick={async () => {
          try {
            const doc = await post('/api/v1/documents', {
              library_id: libraryId || null, folder: folder.trim(),
              filename: filename.trim(), template,
              title: title.trim() || null,
            });
            onCreated(doc);
          } catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{s.create}</button>
      </div>
    </Modal>
  );
}

export function MoveDialog({ doc, lang, libraries, onClose, onDone, say, setError }: {
  doc: Doc; lang: Lang; libraries: Library[]; onClose: () => void;
  onDone: () => void; say: (m: string) => void; setError: (m: string) => void;
}) {
  const s = S[lang];
  const [destLib, setDestLib] = useState(doc.library_id);
  const [folder, setFolder] = useState(() => {
    const parts = doc.rel_path.split('/'); parts.pop(); return parts.join('/');
  });
  const [filename, setFilename] = useState(doc.filename);
  const [updateLinks, setUpdateLinks] = useState(true);
  const [preview, setPreview] = useState<any>(null);
  const body = { dest_library_id: destLib, folder, filename, update_links: updateLinks };
  return (
    <Modal title={s.move} onClose={onClose}>
      <div className="sub" dir="ltr">{doc.abs_path}</div>
      <label className="fl">{s.library}</label>
      <Dropdown ariaLabel={s.library} value={destLib}
        options={libraries.map((l) => ({ value: l.id, label: l.name }))}
        onChange={(v) => { setDestLib(v); setPreview(null); }} />
      <label className="fl">{s.folder}</label>
      <div className="path-row">
        <input type="text" dir="ltr" value={folder}
          onChange={(e) => { setFolder(e.target.value); setPreview(null); }} />
        <BrowseButton lang={lang} setError={setError} onPick={(picked) => {
          const lib = libraries.find((l) => l.id === destLib);
          const rel = lib ? relativeToLibrary(picked, lib.root_path) : null;
          if (rel === null) setError(s.folderOutside);
          else { setFolder(rel); setPreview(null); }
        }} />
      </div>
      <label className="fl">{s.filename}</label>
      <input type="text" dir="ltr" value={filename}
        onChange={(e) => { setFilename(e.target.value); setPreview(null); }} />
      <label className="checkline">
        <input type="checkbox" checked={updateLinks}
          onChange={(e) => setUpdateLinks(e.target.checked)} /> {s.updateLinks}
      </label>
      {preview && (
        <div className="impact">
          {preview.destination_exists && <p className="warn">{s.destExists}</p>}
          <p><b>{s.incoming} ({preview.impact.incoming.length})</b></p>
          {preview.impact.incoming.map((i: any) => (
            <div className="sub" dir="ltr" key={i.id}>{i.rel_path} → {i.raw_target}</div>))}
          <p><b>{s.outgoing} ({preview.impact.outgoing_would_break.length})</b></p>
          {preview.impact.outgoing_would_break.map((o: any) => (
            <div className="sub" dir="ltr" key={o.raw_target}>{o.raw_target}</div>))}
        </div>
      )}
      <div className="modal-actions">
        <button className="btn ghost" onClick={onClose}>{s.cancel}</button>
        <button className="btn ghost" disabled={!filename.trim()} onClick={async () => {
          try { setPreview(await post(`/api/v1/documents/${doc.id}/move/preview`, body)); }
          catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{s.movePreview}</button>
        <button className="btn" disabled={!filename.trim() || preview?.destination_exists} onClick={async () => {
          try {
            await post(`/api/v1/documents/${doc.id}/move`, body);
            say('✨'); onClose(); onDone();
          } catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{s.applyMove}</button>
      </div>
    </Modal>
  );
}

export function FrontmatterDialog({ doc, lang, onClose, onDone, say, setError }: {
  doc: Doc; lang: Lang; onClose: () => void; onDone: () => void;
  say: (m: string) => void; setError: (m: string) => void;
}) {
  const s = S[lang];
  const [preview, setPreview] = useState<any>(null);
  useEffect(() => {
    post(`/api/v1/documents/${doc.id}/frontmatter/preview`)
      .then(setPreview)
      .catch((e: any) => setError(friendlyError(e, lang)));
  }, [doc.id, setError]);
  return (
    <Modal title={s.fmPreview} onClose={onClose}>
      {!preview && <p>{s.loading}</p>}
      {preview && !preview.changed && <p>{s.fmNone}</p>}
      {preview?.changed && <pre className="diff" dir="ltr">{preview.diff}</pre>}
      <div className="modal-actions">
        <button className="btn ghost" onClick={onClose}>{s.close}</button>
        {preview?.changed && (
          <button className="btn" onClick={async () => {
            try {
              await post(`/api/v1/documents/${doc.id}/frontmatter/apply`,
                { base_hash: preview.base_hash });
              say('✨'); onClose(); onDone();
            } catch (e: any) { setError(friendlyError(e, lang)); }
          }}>{s.fmApply}</button>)}
      </div>
    </Modal>
  );
}

export function HistoryPanel({ doc, lang, say, setError, onRestored }: {
  doc: Doc; lang: Lang; say: (m: string) => void;
  setError: (m: string) => void; onRestored: () => void;
}) {
  const s = S[lang];
  const [copies, setCopies] = useState<any[]>([]);
  const [diff, setDiff] = useState('');
  const load = useCallback(async () => {
    try { setCopies((await api(`/api/v1/documents/${doc.id}/history`)).copies); }
    catch (e: any) { setError(friendlyError(e, lang)); }
  }, [doc.id, setError]);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="panel">
      <h3>🕰️ {s.history} ({copies.length})</h3>
      {copies.length === 0 && <p style={{ color: 'var(--muted)' }}>{s.historyEmpty}</p>}
      {copies.map((c) => (
        <div className="rowline" key={c.id}>
          <div className="grow">
            <div dir="ltr" style={{ textAlign: 'left', fontFamily: 'Georgia,serif', fontSize: 13 }}>
              {c.created_at} · {c.reason} · {c.size} B</div>
          </div>
          <button className="chip" onClick={async () => {
            try {
              const r = await api(`/api/v1/documents/${doc.id}/history/${c.id}`);
              setDiff(r.diff || '—');
            } catch (e: any) { setError(friendlyError(e, lang)); }
          }}>{s.diff}</button>
          <button className="chip" onClick={async () => {
            try {
              const ed = await api(`/api/v1/documents/${doc.id}/editor`);
              await post(`/api/v1/documents/${doc.id}/history/${c.id}/restore`,
                { base_hash: ed.base_hash });
              say('✨'); load(); onRestored();
            } catch (e: any) { setError(friendlyError(e, lang)); }
          }}>{s.restoreVersion}</button>
        </div>
      ))}
      {diff && <pre className="diff" dir="ltr">{diff}</pre>}
    </div>
  );
}

export function TrashPage({ lang, say, setError, refresh, onOpen }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
  refresh: () => void; onOpen: (d: Doc) => void;
}) {
  const s = S[lang];
  const [items, setItems] = useState<any[]>([]);
  const [archived, setArchived] = useState<Doc[]>([]);
  const [confirmId, setConfirmId] = useState<number | null>(null);
  const load = useCallback(async () => {
    try {
      const [t, a] = await Promise.all([api('/api/v1/trash'), api('/api/v1/archive')]);
      setItems(t.items); setArchived(a.documents);
    } catch (e: any) { setError(friendlyError(e, lang)); }
  }, [setError]);
  useEffect(() => { load(); }, [load]);
  const act = async (fn: () => Promise<any>) => {
    try { await fn(); say('✨'); load(); refresh(); }
    catch (e: any) { setError(friendlyError(e, lang)); }
  };
  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3><Icon name="trash" size={18} />{s.trash} ({items.length})</h3><div className="rule"></div></div>
      <p className="page-guide">{s.trashGuide}</p>
      {items.length === 0 && <div className="empty" style={{ display: 'block' }}>{s.none}</div>}
      {items.map((it) => (
        <div className="panel" key={it.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow"><b>{it.title}</b>
              <div className="sub">{s.originalPath}: {it.original_rel_path}</div>
              <div className="sub">{s.trashedAt}: {it.trashed_at}</div>
            </div>
            <button className="chip" onClick={() =>
              act(() => post(`/api/v1/trash/${it.id}/restore`))}>{s.restore}</button>
            {confirmId === it.id ? (
              <button className="btn danger" onClick={() =>
                act(() => post(`/api/v1/trash/${it.id}/permanent-delete`, { confirm: true }))}>
                {s.permConfirm}</button>
            ) : (
              <button className="chip" onClick={() => setConfirmId(it.id)}>{s.permDelete}</button>
            )}
          </div>
        </div>
      ))}
      <div className="sec"><span className="orn">✦</span><h3><Icon name="archive" size={18} />{s.archived} ({archived.length})</h3><div className="rule"></div></div>
      {archived.length === 0 && <div className="empty" style={{ display: 'block' }}>{s.none}</div>}
      {archived.map((d) => (
        <div className="panel" key={d.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow"><b>{d.title}</b><div className="sub">{d.abs_path}</div></div>
            <button className="chip" onClick={() => onOpen(d)}><Icon name="book" size={16} /></button>
            <button className="chip" onClick={() =>
              act(() => post(`/api/v1/documents/${d.id}/unarchive`))}>{s.unarchive}</button>
          </div>
        </div>
      ))}
    </div>
  );
}
