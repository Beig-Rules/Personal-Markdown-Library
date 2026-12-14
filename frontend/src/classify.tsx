import { useCallback, useEffect, useState } from 'react';
import { api, post, put, del, Doc } from './api';
import { splitList } from './format';

type Lang = 'fa' | 'en';

export const DIMENSIONS = ['domain', 'type', 'purpose', 'intent', 'task', 'tools', 'platforms', 'status'] as const;

const STR = {
  fa: {
    browse: 'قفسه‌ها', taxonomy: 'مدیریت طبقه‌بندی', synonyms: 'مترادف‌ها',
    domain: 'حوزه', type: 'نوع', purpose: 'هدف', intent: 'قصد', task: 'کار',
    tools: 'ابزارها', platforms: 'پلتفرم‌ها', status: 'وضعیت', tags: 'تگ‌ها',
    add: 'افزودن', rename: 'تغییر نام', merge: 'ادغام در…', remove: 'حذف',
    newTerm: 'اصطلاح تازه', labelFa: 'برچسب فارسی', labelEn: 'برچسب انگلیسی',
    usedBy: 'سند', reassign: 'حذف با انتقال به', confirm: 'تأیید',
    synonymHint: 'هر مجموعه در یک خط، با ویرگول: docker, داکر',
    suggestions: 'پیشنهاد طبقه‌بندی ✨', accept: 'پذیرفتن', reject: 'رد کردن',
    confidence: 'اطمینان', classify: 'طبقه‌بندی و ذخیره', project: 'پروژه',
    listHint: 'با ویرگول جدا کن', empty: 'موردی نیست ✨', relatedWhy: 'دلیل ارتباط',
    intentOverride: 'قصد جستجو (دستی)', auto: 'خودکار', entities: 'شناخته‌شده',
    compareGroups: 'گروه‌های قابل مقایسه', category: 'دسته', topic: 'موضوع',
  },
  en: {
    browse: 'Shelves', taxonomy: 'Taxonomy manager', synonyms: 'Synonyms',
    domain: 'Domain', type: 'Type', purpose: 'Purpose', intent: 'Intent', task: 'Task',
    tools: 'Tools', platforms: 'Platforms', status: 'Status', tags: 'Tags',
    add: 'Add', rename: 'Rename', merge: 'Merge into…', remove: 'Delete',
    newTerm: 'New term', labelFa: 'Persian label', labelEn: 'English label',
    usedBy: 'docs', reassign: 'Delete & reassign to', confirm: 'Confirm',
    synonymHint: 'One set per line, comma separated: docker, داکر',
    suggestions: 'Classification suggestions ✨', accept: 'Accept', reject: 'Reject',
    confidence: 'confidence', classify: 'Classify & save', project: 'Project',
    listHint: 'comma separated', empty: 'Nothing here ✨', relatedWhy: 'Relation reason',
    intentOverride: 'Search intent (manual)', auto: 'Automatic', entities: 'Detected',
    compareGroups: 'Comparable groups', category: 'Category', topic: 'Topic',
  },
} as const;

export const classifyStrings = (lang: Lang) => STR[lang];

export interface Suggestion {
  dimension: string; value: string; confidence: number;
  reason_fa: string; reason_en: string;
}

export function SuggestionChips({ doc, lang, say, setError, onDone }: {
  doc: Doc; lang: Lang; say: (m: string) => void;
  setError: (m: string) => void; onDone?: () => void;
}) {
  const t = STR[lang];
  const [items, setItems] = useState<Suggestion[]>(doc.suggestions ?? []);
  useEffect(() => { setItems(doc.suggestions ?? []); }, [doc.id, doc.suggestions]);
  if (!items.length) return null;
  const decide = async (s: Suggestion, decision: string) => {
    try {
      const r = await post(`/api/v1/documents/${doc.id}/suggestions/decision`,
        { dimension: s.dimension, value: s.value, decision });
      setItems(r.suggestions);
      say(decision === 'accepted' ? `✨ ${s.value}` : `✕ ${s.value}`);
      onDone?.();
    } catch (e: any) { setError(e.detail?.error ?? e.message); }
  };
  return (
    <div style={{ marginTop: 14 }}>
      <div className="fl">{t.suggestions}</div>
      <div style={{ display: 'grid', gap: 8 }}>
        {items.map((s) => (
          <div className="rowline" key={`${s.dimension}:${s.value}`} style={{ alignItems: 'center' }}>
            <div className="grow">
              <b>{(t as any)[s.dimension] ?? s.dimension}: {s.value}</b>
              <span className="src">{Math.round(s.confidence * 100)}٪ {t.confidence}</span>
              <div className="sub">{lang === 'fa' ? s.reason_fa : s.reason_en}</div>
            </div>
            <button className="chip" onClick={() => decide(s, 'accepted')}>✓ {t.accept}</button>
            <button className="chip" onClick={() => decide(s, 'rejected')}>✕ {t.reject}</button>
          </div>
        ))}
      </div>
    </div>
  );
}

const SINGLE = ['type', 'domain', 'status', 'project', 'purpose'] as const;
const LISTS = ['tags', 'tools', 'intents', 'tasks', 'platforms'] as const;

export function ClassifyForm({ doc, lang, say, setError, onDone }: {
  doc: Doc; lang: Lang; say: (m: string) => void;
  setError: (m: string) => void; onDone?: () => void;
}) {
  const t = STR[lang];
  const eff = doc.effective ?? {};
  const [form, setForm] = useState<Record<string, string>>(() => {
    const f: Record<string, string> = {};
    for (const k of SINGLE) f[k] = eff[k] ?? '';
    for (const k of LISTS) f[k] = (eff[k] ?? []).join(', ');
    return f;
  });
  const label = (k: string) =>
    k === 'intents' ? t.intent : k === 'tasks' ? t.task : (t as any)[k] ?? k;
  return (
    <div>
      <div className="formgrid">
        {SINGLE.map((k) => (
          <div key={k}>
            <label className="fl">{label(k)}{eff._sources?.[k] === 'suggestion' ? ' ✨' : ''}</label>
            <input type="text" value={form[k]}
              onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
          </div>
        ))}
        {LISTS.map((k) => (
          <div key={k}>
            <label className="fl">{label(k)} ({t.listHint})</label>
            <input type="text" value={form[k]}
              onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
          </div>
        ))}
      </div>
      <div style={{ marginTop: 16 }}>
        <button className="btn" onClick={async () => {
          try {
            const body: any = {};
            for (const k of SINGLE) body[k] = form[k].trim() || null;
            for (const k of LISTS) body[k] = splitList(form[k]);
            await post(`/api/v1/documents/${doc.id}/classify`, body);
            say('✨ ' + doc.title); onDone?.();
          } catch (e: any) { setError(e.detail?.error ?? e.message); }
        }}>{t.classify}</button>
      </div>
    </div>
  );
}

export function BrowsePage({ lang, onOpen, say, setError }: {
  lang: Lang; onOpen: (d: Doc) => void; say: (m: string) => void;
  setError: (m: string) => void;
}) {
  const t = STR[lang];
  const dims = ['domain', 'tags', 'task', 'type', 'tools', 'intent', 'purpose', 'platforms'] as const;
  const [dim, setDim] = useState<string>('domain');
  const [terms, setTerms] = useState<any[]>([]);
  const [selected, setSelected] = useState('');
  const [docs, setDocs] = useState<Doc[]>([]);
  const loadTerms = useCallback(async (d: string) => {
    try { setTerms((await api(`/api/v1/browse/${d}`)).terms); }
    catch (e: any) { setError(e.message); }
  }, [setError]);
  useEffect(() => { loadTerms(dim); setSelected(''); setDocs([]); }, [dim, loadTerms]);
  const drill = async (value: string) => {
    setSelected(value);
    const param = { domain: 'domain', tags: 'tag', task: 'task', type: 'type',
      tools: 'tool', intent: 'intent', purpose: 'purpose', platforms: 'platform' }[dim];
    try {
      const r = await api(`/api/v1/documents?limit=120&${param}=${encodeURIComponent(value)}`);
      setDocs(r.documents); say(`📚 ${value}: ${r.total}`);
    } catch (e: any) { setError(e.message); }
  };
  const dimLabel = (d: string) => d === 'domain' ? t.category : d === 'tags' ? t.topic : (t as any)[d] ?? d;
  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3>{t.browse}</h3><div className="rule"></div></div>
      <div className="filters">
        {dims.map((d) => (
          <button key={d} className={`chip ${dim === d ? 'on' : ''}`}
            style={dim === d ? { borderColor: 'var(--gold)', color: 'var(--gold2)' } : undefined}
            onClick={() => setDim(d)}>{dimLabel(d)}</button>
        ))}
      </div>
      <div className="tags" style={{ margin: '18px 0' }}>
        {terms.map((term) => (
          <button key={term.value} className="tag" style={{ cursor: 'pointer', font: 'inherit' }}
            onClick={() => drill(term.value)}>
            {lang === 'fa' ? term.label_fa : term.label_en} · {term.count}
          </button>
        ))}
        {terms.length === 0 && <span style={{ color: 'var(--muted)' }}>{t.empty}</span>}
      </div>
      {selected && (
        <div className="panel"><h3>{dimLabel(dim)}: {selected} ({docs.length})</h3>
          {docs.map((d) => (
            <div className="rowline" key={d.id}>
              <div className="grow"><b>{d.title}</b><div className="sub">{d.abs_path}</div></div>
              <button className="chip" onClick={() => onOpen(d)}>📖</button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function TaxonomyManager({ lang, say, setError }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [dims, setDims] = useState<Record<string, any[]>>({});
  const [dim, setDim] = useState<string>('domain');
  const [form, setForm] = useState({ value: '', label_fa: '', label_en: '' });
  const [mergeTarget, setMergeTarget] = useState<Record<string, string>>({});
  const load = useCallback(async () => {
    try { setDims((await api('/api/v1/taxonomy')).dimensions); }
    catch (e: any) { setError(e.message); }
  }, [setError]);
  useEffect(() => { load(); }, [load]);
  const act = async (fn: () => Promise<any>, msg: string) => {
    try { await fn(); say(msg); load(); }
    catch (e: any) { setError(e.detail ?? e.message); }
  };
  const terms = dims[dim] ?? [];
  return (
    <div className="panel">
      <h3>🗂️ {t.taxonomy}</h3>
      <div className="filters">
        {DIMENSIONS.map((d) => (
          <button key={d} className="chip"
            style={dim === d ? { borderColor: 'var(--gold)', color: 'var(--gold2)' } : undefined}
            onClick={() => setDim(d)}>{(t as any)[d]}</button>
        ))}
      </div>
      {terms.map((term) => (
        <div className="rowline" key={term.value} style={{ alignItems: 'center' }}>
          <div className="grow"><b>{lang === 'fa' ? term.label_fa : term.label_en}</b>
            <span className="src">{term.value}</span>
            <div className="sub">{term.count} {t.usedBy}</div></div>
          <button className="chip" onClick={() => {
            const next = prompt(t.rename, term.value);
            if (next && next !== term.value)
              act(() => put(`/api/v1/taxonomy/${dim}/${encodeURIComponent(term.value)}`,
                { new_value: next }), `✨ ${next}`);
          }}>{t.rename}</button>
          <select value={mergeTarget[term.value] ?? ''}
            onChange={(e) => setMergeTarget({ ...mergeTarget, [term.value]: e.target.value })}>
            <option value="">{t.merge}</option>
            {terms.filter((x) => x.value !== term.value).map((x) => (
              <option key={x.value} value={x.value}>{x.value}</option>))}
          </select>
          <button className="chip" disabled={!mergeTarget[term.value]} onClick={() =>
            act(() => post(`/api/v1/taxonomy/${dim}/merge`,
              { source: term.value, target: mergeTarget[term.value] }), '✨')}>{t.confirm}</button>
          <button className="chip" onClick={() => {
            if (term.count > 0) {
              const target = mergeTarget[term.value];
              if (!target) { setError(`${t.reassign}: ${t.merge}`); return; }
              act(() => del(`/api/v1/taxonomy/${dim}/${encodeURIComponent(term.value)}?reassign_to=${encodeURIComponent(target)}`), '🗑️');
            } else {
              act(() => del(`/api/v1/taxonomy/${dim}/${encodeURIComponent(term.value)}`), '🗑️');
            }
          }}>{t.remove}</button>
        </div>
      ))}
      <div className="formgrid" style={{ marginTop: 16 }}>
        <div><label className="fl">{t.newTerm}</label>
          <input type="text" value={form.value} dir="ltr"
            onChange={(e) => setForm({ ...form, value: e.target.value })} /></div>
        <div><label className="fl">{t.labelFa}</label>
          <input type="text" value={form.label_fa}
            onChange={(e) => setForm({ ...form, label_fa: e.target.value })} /></div>
        <div><label className="fl">{t.labelEn}</label>
          <input type="text" value={form.label_en} dir="ltr"
            onChange={(e) => setForm({ ...form, label_en: e.target.value })} /></div>
      </div>
      <div style={{ marginTop: 14 }}>
        <button className="btn" onClick={() => act(async () => {
          await post(`/api/v1/taxonomy/${dim}`, form);
          setForm({ value: '', label_fa: '', label_en: '' });
        }, '✨')}>{t.add}</button>
      </div>
    </div>
  );
}

export function SynonymsManager({ lang, say, setError }: {
  lang: Lang; say: (m: string) => void; setError: (m: string) => void;
}) {
  const t = STR[lang];
  const [items, setItems] = useState<any[]>([]);
  const [draft, setDraft] = useState('');
  const load = useCallback(async () => {
    try { setItems((await api('/api/v1/synonyms')).synonyms); }
    catch (e: any) { setError(e.message); }
  }, [setError]);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="panel">
      <h3>🔤 {t.synonyms}</h3>
      <p className="sub" style={{ color: 'var(--muted)' }}>{t.synonymHint}</p>
      <div className="tags">
        {items.map((s) => (
          <span className="tag" key={s.id} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
            {s.terms.join(' = ')}
            <button className="chip" style={{ padding: '0 7px' }} title={t.remove}
              onClick={async () => {
                try { await del(`/api/v1/synonyms/${s.id}`); say('🗑️'); load(); }
                catch (e: any) { setError(e.message); }
              }}>✕</button>
          </span>
        ))}
      </div>
      <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
        <input type="text" value={draft} placeholder="docker, داکر" style={{ flex: 1 }}
          onChange={(e) => setDraft(e.target.value)} />
        <button className="btn" onClick={async () => {
          try {
            await post('/api/v1/synonyms', { terms: splitList(draft) });
            setDraft(''); say('✨'); load();
          } catch (e: any) { setError(e.detail ?? e.message); }
        }}>{t.add}</button>
      </div>
    </div>
  );
}
