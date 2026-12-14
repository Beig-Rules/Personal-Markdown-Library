import { useCallback, useEffect, useRef, useState } from 'react';
import { api, post, put, del, Doc } from './api';
import { splitList } from './format';
import { friendlyError } from './errors';
import { Icon } from './icons';
import { Dropdown, DropdownOption } from './dropdown';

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
    synonymHint: 'واژه‌های هم‌معنی را با ویرگول بنویس، مثل docker, داکر؛ بعد در جستجو هر کدام را بنویسی، دیگری هم پیدا می‌شود.',
    taxonomyHint: 'اصطلاح‌های طبقه‌بندی را اینجا مدیریت کن: اضافه کن، تغییر نام بده، ادغام یا حذف کن. تغییر نام فقط در برنامه اعمال می‌شود و فایل‌ها دست نمی‌خورند.',
    browseGuide: 'سندها بر اساس دسته، موضوع، کار و ابزار چیده شده‌اند. یک مورد را انتخاب کن تا سندهایش را ببینی؛ روی هر سند کلیک کن تا باز شود.',
    suggestions: 'پیشنهاد طبقه‌بندی', accept: 'پذیرفتن', reject: 'رد کردن',
    acceptAll: 'پذیرفتن همه', rejectAll: 'رد کردن همه',
    suggestionsGuide: 'پیشنهادها برچسب‌هایی هستند که برنامه از متن سند حدس زده تا جستجو و فیلتر راحت‌تر شود. هر پیشنهادی را بپذیری یا رد کنی، دیگر نشان داده نمی‌شود.',
    confidence: 'اطمینان', classify: 'طبقه‌بندی و ذخیره', project: 'پروژه',
    listHint: 'با ویرگول جدا کن', empty: 'هنوز موردی نیست؛ اول چند سند اضافه و طبقه‌بندی کن.', relatedWhy: 'دلیل ارتباط',
    intentOverride: 'قصد جستجو (دستی)', auto: 'خودکار', entities: 'شناخته‌شده',
    compareGroups: 'گروه‌های قابل مقایسه', category: 'دسته', topic: 'موضوع',
    notSelected: '— انتخاب نشده —', addOption: '+ افزودن…',
    newOption: '+ افزودن گزینه‌ی تازه…', newTermPh: 'نام گزینه‌ی تازه (۱ تا ۸۰ نویسه)',
    recommended: 'پیشنهاد', classifyGuide: 'برای هر فیلد از فهرست انتخاب کن؛ گزینه‌های ✨ پیشنهاد برنامه‌اند. خالی گذاشتن هر فیلد اشکالی ندارد. در پایان «طبقه‌بندی و ذخیره» را بزن.',
  },
  en: {
    browse: 'Shelves', taxonomy: 'Taxonomy manager', synonyms: 'Synonyms',
    domain: 'Domain', type: 'Type', purpose: 'Purpose', intent: 'Intent', task: 'Task',
    tools: 'Tools', platforms: 'Platforms', status: 'Status', tags: 'Tags',
    add: 'Add', rename: 'Rename', merge: 'Merge into…', remove: 'Delete',
    newTerm: 'New term', labelFa: 'Persian label', labelEn: 'English label',
    usedBy: 'docs', reassign: 'Delete & reassign to', confirm: 'Confirm',
    synonymHint: 'Write equivalent words separated by commas, e.g. docker, داکر; searching either one then finds the other too.',
    taxonomyHint: 'Manage classification terms here: add, rename, merge or delete. Renaming applies inside the app only; your files are never touched.',
    browseGuide: 'Documents grouped by category, topic, task and tool. Pick one to see its documents; click a document to open it.',
    suggestions: 'Classification suggestions', accept: 'Accept', reject: 'Reject',
    acceptAll: 'Accept all', rejectAll: 'Reject all',
    suggestionsGuide: 'Suggestions are labels the app guessed from the document text so search and filters work better. Once you accept or reject one, it is never shown again.',
    confidence: 'confidence', classify: 'Classify & save', project: 'Project',
    listHint: 'comma separated', empty: 'Nothing yet — add and classify a few documents first.', relatedWhy: 'Relation reason',
    intentOverride: 'Search intent (manual)', auto: 'Automatic', entities: 'Detected',
    compareGroups: 'Comparable groups', category: 'Category', topic: 'Topic',
    notSelected: '— Not selected —', addOption: '+ Add…',
    newOption: '+ Add a new option…', newTermPh: 'New option name (1–80 characters)',
    recommended: 'suggested', classifyGuide: 'Pick from each dropdown; ✨ options are the app’s suggestions. Leaving any field empty is fine. Then press “Classify & save”.',
  },
} as const;

export const classifyStrings = (lang: Lang) => STR[lang];

const VALUE_FA: Record<string, string> = {
  guide: 'راهنما', tutorial: 'آموزش', reference: 'مرجع', standard: 'استاندارد',
  prompt: 'پرامپت', playbook: 'پلی‌بوک', research: 'پژوهش', template: 'قالب',
  checklist: 'چک‌لیست', programming: 'برنامه‌نویسی', devops: 'دواپس',
  cybersecurity: 'امنیت سایبری', security: 'امنیت', seo: 'سئو', design: 'طراحی',
  wordpress: 'وردپرس', networking: 'شبکه', marketing: 'بازاریابی',
  business: 'کسب‌وکار', docker: 'داکر', windows: 'ویندوز', linux: 'لینوکس',
  installation: 'نصب و راه‌اندازی', deployment: 'استقرار', debugging: 'اشکال‌زدایی',
  'logo-design': 'طراحی لوگو', backup: 'پشتیبان‌گیری', learning: 'یادگیری',
  implementation: 'پیاده‌سازی', troubleshooting: 'عیب‌یابی', comparison: 'مقایسه',
  documentation: 'مستندسازی', find: 'پیدا کردن', explain: 'توضیح', create: 'ساختن',
  fix: 'رفع اشکال', compare: 'مقایسه', summarize: 'خلاصه‌سازی', learn: 'یادگیری',
  implement: 'پیاده‌سازی', draft: 'پیش‌نویس', verified: 'تأییدشده',
  outdated: 'قدیمی', archived: 'بایگانی',
};
export const valueLabel = (v: string, lang: Lang) =>
  lang === 'fa' ? (VALUE_FA[v] ?? v) : v;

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
    } catch (e: any) { setError(friendlyError(e, lang)); }
  };
  const decideAll = async (decision: string) => {
    try {
      const r = await post(`/api/v1/documents/${doc.id}/suggestions/decision-all`,
        { decision });
      setItems(r.suggestions);
      say(decision === 'accepted' ? `✨ ${t.acceptAll}` : `✕ ${t.rejectAll}`);
      onDone?.();
    } catch (e: any) { setError(friendlyError(e, lang)); }
  };
  return (
    <div style={{ marginTop: 18 }}>
      <div className="suggest-head">
        <div className="fl" style={{ margin: 0 }}>{t.suggestions}</div>
        <div className="suggest-all">
          <button className="chip" onClick={() => decideAll('accepted')}>
            <Icon name="check" size={15} />{t.acceptAll}</button>
          <button className="chip" onClick={() => decideAll('rejected')}>
            <Icon name="x" size={15} />{t.rejectAll}</button>
        </div>
      </div>
      <div style={{ display: 'grid', gap: 8 }}>
        {items.map((s) => (
          <div className="rowline" key={`${s.dimension}:${s.value}`} style={{ alignItems: 'center' }}>
            <div className="grow">
              <div className="suggest-row">
                <b>{(t as any)[s.dimension] ?? s.dimension}: {valueLabel(s.value, lang)}</b>
                <span className="conf-chip">{lang === 'fa' ? `${Math.round(s.confidence * 100).toLocaleString('fa-IR')}٪` : `${Math.round(s.confidence * 100)}%`} {t.confidence}</span>
              </div>
              <div className="sub">{lang === 'fa' ? s.reason_fa : s.reason_en}</div>
            </div>
            <button className="chip" onClick={() => decide(s, 'accepted')}><Icon name="check" size={15} />{t.accept}</button>
            <button className="chip" onClick={() => decide(s, 'rejected')}><Icon name="x" size={15} />{t.reject}</button>
          </div>
        ))}
      </div>
    </div>
  );
}

const SINGLE = ['type', 'domain', 'status', 'project', 'purpose'] as const;
const LISTS = ['tags', 'tools', 'intents', 'tasks', 'platforms'] as const;
// form key -> taxonomy dimension
const KEY_DIM: Record<string, string> = {
  type: 'type', domain: 'domain', status: 'status', project: 'project',
  purpose: 'purpose', tags: 'tags', tools: 'tools', intents: 'intent',
  tasks: 'task', platforms: 'platforms',
};
const NEW_OPTION = '__new__';

// Shared taxonomy fetch: the inbox renders many forms at once.
let taxonomyCache: Promise<Record<string, any[]>> | null = null;
export function loadTaxonomy(): Promise<Record<string, any[]>> {
  if (!taxonomyCache) {
    taxonomyCache = api('/api/v1/taxonomy')
      .then((r) => r.dimensions as Record<string, any[]>)
      .catch(() => { taxonomyCache = null; return {}; });
  }
  return taxonomyCache;
}
export function invalidateTaxonomyCache() { taxonomyCache = null; }

/** Build dropdown options for one field: taxonomy terms first, then the
 * document's current values and suggestion-engine recommendations that
 * are not taxonomy terms yet (marked ✨). Pure + unit-tested. */
export function buildOptions(
  terms: any[], current: string[], suggested: string[], lang: Lang,
): DropdownOption[] {
  const seen = new Set<string>();
  const out: DropdownOption[] = [];
  const push = (value: string, label: string, recommended = false) => {
    const k = value.toLowerCase();
    if (!value || seen.has(k)) return;
    seen.add(k);
    out.push({ value, label, recommended });
  };
  const sugg = new Set(suggested.map((s) => s.toLowerCase()));
  for (const term of terms ?? []) {
    push(term.value,
      (lang === 'fa' ? term.label_fa : term.label_en) || valueLabel(term.value, lang),
      sugg.has(String(term.value).toLowerCase()));
  }
  for (const v of current) push(v, valueLabel(v, lang), sugg.has(v.toLowerCase()));
  for (const v of suggested) push(v, valueLabel(v, lang), true);
  // Recommended options first, stable within each group.
  return [...out.filter((o) => o.recommended), ...out.filter((o) => !o.recommended)];
}

function NewTermRow({ lang, onAdd, onCancel }: {
  lang: Lang; onAdd: (v: string) => void; onCancel: () => void;
}) {
  const t = STR[lang];
  const [draft, setDraft] = useState('');
  const valid = draft.trim().length >= 1 && draft.trim().length <= 80;
  return (
    <div className="new-term-row">
      <input type="text" autoFocus value={draft} maxLength={80}
        placeholder={t.newTermPh} aria-label={t.newTermPh}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && valid) { e.preventDefault(); onAdd(draft.trim()); }
          if (e.key === 'Escape') onCancel();
        }} />
      <button type="button" className="btn ghost" disabled={!valid}
        onClick={() => onAdd(draft.trim())}>{t.add}</button>
      <button type="button" className="chip" onClick={onCancel}>
        <Icon name="x" size={15} /></button>
    </div>
  );
}

export function ClassifyForm({ doc, lang, say, setError, onDone }: {
  doc: Doc; lang: Lang; say: (m: string) => void;
  setError: (m: string) => void; onDone?: () => void;
}) {
  const t = STR[lang];
  const eff = doc.effective ?? {};
  const [taxonomy, setTaxonomy] = useState<Record<string, any[]>>({});
  const [single, setSingle] = useState<Record<string, string>>(() => {
    const f: Record<string, string> = {};
    for (const k of SINGLE) f[k] = eff[k] ?? '';
    return f;
  });
  const [lists, setLists] = useState<Record<string, string[]>>(() => {
    const f: Record<string, string[]> = {};
    for (const k of LISTS) f[k] = [...(eff[k] ?? [])];
    return f;
  });
  // Locally added new terms (created in the taxonomy on save).
  const [extra, setExtra] = useState<Record<string, string[]>>({});
  const [addingNew, setAddingNew] = useState<string | null>(null);

  useEffect(() => { loadTaxonomy().then(setTaxonomy); }, []);

  // Merge-sync with the document's effective classification: when a
  // suggestion is accepted below, the refreshed doc carries new values
  // that must appear in these dropdowns — otherwise «طبقه‌بندی و ذخیره»
  // saved the stale form and wiped the accepted values, and the
  // suggestions came back (v1.0.4 bug). Additions/removals from the
  // server are merged in without clobbering unsaved local edits.
  const prevEff = useRef(eff);
  useEffect(() => {
    const prev = prevEff.current;
    if (prev === eff) return;
    prevEff.current = eff;
    setSingle((cur) => {
      const next = { ...cur };
      for (const k of SINGLE) {
        if ((eff[k] ?? '') !== (prev[k] ?? '') && cur[k] === (prev[k] ?? ''))
          next[k] = eff[k] ?? '';
      }
      return next;
    });
    setLists((cur) => {
      const next = { ...cur };
      for (const k of LISTS) {
        const before: string[] = prev[k] ?? [];
        const after: string[] = eff[k] ?? [];
        const added = after.filter((v) => !before.includes(v));
        const removed = before.filter((v) => !after.includes(v));
        if (added.length || removed.length) {
          next[k] = [...cur[k].filter((v) => !removed.includes(v)),
            ...added.filter((v) => !cur[k].includes(v))];
        }
      }
      return next;
    });
  }, [eff]);

  const suggestedFor = (key: string): string[] =>
    (doc.suggestions ?? [])
      .filter((s: Suggestion) => KEY_DIM[key] === s.dimension)
      .map((s: Suggestion) => s.value);

  const optionsFor = (key: string, current: string[]): DropdownOption[] =>
    buildOptions(taxonomy[KEY_DIM[key]] ?? [],
      [...current, ...(extra[key] ?? [])], suggestedFor(key), lang);

  const label = (k: string) =>
    k === 'intents' ? t.intent : k === 'tasks' ? t.task : (t as any)[k] ?? k;

  const addNewTerm = (key: string, value: string) => {
    setExtra({ ...extra, [key]: [...(extra[key] ?? []), value] });
    if ((SINGLE as readonly string[]).includes(key)) {
      setSingle({ ...single, [key]: value });
    } else if (!lists[key].some((v) => v.toLowerCase() === value.toLowerCase())) {
      setLists({ ...lists, [key]: [...lists[key], value] });
    }
    setAddingNew(null);
  };

  return (
    <div>
      <p className="panel-sub" style={{ marginBottom: 6 }}>{t.suggestionsGuide}</p>
      <p className="panel-sub">{t.classifyGuide}</p>
      <div className="classify-grid">
        {SINGLE.map((k) => (
          <div key={k} className="term-field">
            <label className="fl">{label(k)}{eff._sources?.[k] === 'suggestion' ? ' ✨' : ''}</label>
            <Dropdown ariaLabel={label(k)} value={single[k]}
              placeholder={t.notSelected}
              options={[
                { value: '', label: t.notSelected },
                ...optionsFor(k, single[k] ? [single[k]] : []),
                { value: NEW_OPTION, label: t.newOption },
              ]}
              onChange={(v) => {
                if (v === NEW_OPTION) setAddingNew(k);
                else setSingle({ ...single, [k]: v });
              }} />
            {addingNew === k && (
              <NewTermRow lang={lang} onAdd={(v) => addNewTerm(k, v)}
                onCancel={() => setAddingNew(null)} />)}
          </div>
        ))}
        {LISTS.map((k) => {
          const remaining = optionsFor(k, lists[k])
            .filter((o) => !lists[k].some((v) => v.toLowerCase() === o.value.toLowerCase()));
          return (
            <div key={k} className="term-field">
              <label className="fl">{label(k)}</label>
              <div className="term-chips">
                {lists[k].map((v) => (
                  <span className="term-chip" key={v}>
                    {suggestedFor(k).some((s) => s.toLowerCase() === v.toLowerCase()) ? '✨ ' : ''}
                    {valueLabel(v, lang)}
                    <button type="button" aria-label={`${t.remove} ${v}`}
                      onClick={() => setLists({
                        ...lists, [k]: lists[k].filter((x) => x !== v),
                      })}><Icon name="x" size={13} /></button>
                  </span>
                ))}
              </div>
              <Dropdown ariaLabel={label(k)} value="" placeholder={t.addOption}
                options={[...remaining, { value: NEW_OPTION, label: t.newOption }]}
                onChange={(v) => {
                  if (v === NEW_OPTION) setAddingNew(k);
                  else if (v) setLists({ ...lists, [k]: [...lists[k], v] });
                }} />
              {addingNew === k && (
                <NewTermRow lang={lang} onAdd={(v) => addNewTerm(k, v)}
                  onCancel={() => setAddingNew(null)} />)}
            </div>
          );
        })}
      </div>
      <div className="classify-actions">
        <button className="btn" onClick={async () => {
          try {
            const body: any = {};
            for (const k of SINGLE) body[k] = single[k] || null;
            for (const k of LISTS) body[k] = lists[k];
            await post(`/api/v1/documents/${doc.id}/classify`, body);
            invalidateTaxonomyCache();
            say('✨ ' + doc.title); onDone?.();
          } catch (e: any) { setError(friendlyError(e, lang)); }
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
    catch (e: any) { setError(friendlyError(e, lang)); }
  }, [setError]);
  useEffect(() => { loadTerms(dim); setSelected(''); setDocs([]); }, [dim, loadTerms]);
  const drill = async (value: string) => {
    setSelected(value);
    const param = { domain: 'domain', tags: 'tag', task: 'task', type: 'type',
      tools: 'tool', intent: 'intent', purpose: 'purpose', platforms: 'platform' }[dim];
    try {
      const r = await api(`/api/v1/documents?limit=120&${param}=${encodeURIComponent(value)}`);
      setDocs(r.documents); say(`📚 ${value}: ${r.total}`);
    } catch (e: any) { setError(friendlyError(e, lang)); }
  };
  const dimLabel = (d: string) => d === 'domain' ? t.category : d === 'tags' ? t.topic : (t as any)[d] ?? d;
  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3>{t.browse}</h3><div className="rule"></div></div>
      <p className="page-guide">{t.browseGuide}</p>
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
              <button className="chip" onClick={() => onOpen(d)}><Icon name="book" size={16} /></button>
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
    catch (e: any) { setError(friendlyError(e, lang)); }
  }, [setError]);
  useEffect(() => { load(); }, [load]);
  const act = async (fn: () => Promise<any>, msg: string) => {
    try { await fn(); say(msg); load(); }
    catch (e: any) { setError(friendlyError(e, lang)); }
  };
  const terms = dims[dim] ?? [];
  return (
    <div className="panel">
      <h3><Icon name="shelves" size={18} />{t.taxonomy}</h3>
      <p className="panel-sub">{t.taxonomyHint}</p>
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
            const next = prompt(t.rename, term.value)?.trim();
            if (next && next !== term.value)
              act(() => put(`/api/v1/taxonomy/${dim}/${encodeURIComponent(term.value)}`,
                { new_value: next }), `✨ ${next}`);
          }}>{t.rename}</button>
          <Dropdown ariaLabel={t.merge} value={mergeTarget[term.value] ?? ''}
            placeholder={t.merge}
            options={[{ value: '', label: t.merge },
              ...terms.filter((x) => x.value !== term.value)
                .map((x) => ({ value: x.value, label: x.value }))]}
            onChange={(v) => setMergeTarget({ ...mergeTarget, [term.value]: v })} />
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
        <button className="btn" disabled={!form.value.trim()} onClick={() => act(async () => {
          const body: any = { value: form.value.trim() };
          if (form.label_fa.trim()) body.label_fa = form.label_fa.trim();
          if (form.label_en.trim()) body.label_en = form.label_en.trim();
          await post(`/api/v1/taxonomy/${dim}`, body);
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
    catch (e: any) { setError(friendlyError(e, lang)); }
  }, [setError]);
  useEffect(() => { load(); }, [load]);
  return (
    <div className="panel">
      <h3><Icon name="type" size={18} />{t.synonyms}</h3>
      <p className="sub" style={{ color: 'var(--muted)' }}>{t.synonymHint}</p>
      <div className="tags">
        {items.map((s) => (
          <span className="tag" key={s.id} style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
            {s.terms.join(' = ')}
            <button className="chip" style={{ padding: '0 7px' }} title={t.remove}
              onClick={async () => {
                try { await del(`/api/v1/synonyms/${s.id}`); say('✨'); load(); }
                catch (e: any) { setError(friendlyError(e, lang)); }
              }}><Icon name="x" size={14} /></button>
          </span>
        ))}
      </div>
      <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
        <input type="text" value={draft} placeholder="docker, داکر" style={{ flex: 1 }}
          onChange={(e) => setDraft(e.target.value)} />
        <button className="btn" disabled={splitList(draft).length < 2} onClick={async () => {
          try {
            await post('/api/v1/synonyms', { terms: splitList(draft) });
            setDraft(''); say('✨'); load();
          } catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{t.add}</button>
      </div>
    </div>
  );
}
