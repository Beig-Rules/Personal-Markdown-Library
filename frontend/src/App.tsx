import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, post, put, del, uploadFiles, Doc, Library } from './api';
import { CreateDialog, MoveDialog, FrontmatterDialog, HistoryPanel, TrashPage, strings } from './manage';
import { BrowsePage, ClassifyForm, SuggestionChips, SynonymsManager, TaxonomyManager, classifyStrings } from './classify';
import { BackupPage, DiagnosticsPanel, FirstRunWizard, releaseStrings } from './release';
const EditorPage = lazy(() => import('./editor').then((m) => ({ default: m.EditorPage })));

type Lang = 'fa' | 'en';
type Page = 'dashboard' | 'search' | 'documents' | 'browse' | 'inbox' | 'health' | 'settings' | 'document' | 'editor' | 'trash' | 'backups';

const T = {
  fa: {
    app: 'کتابخانه‌ی شخصی', sub: 'تالار اسناد تو', dashboard: 'داشبورد', search: 'جستجوی هوشمند',
    documents: 'همه‌ی اسناد', inbox: 'صندوق ورودی', health: 'سلامت کتابخانه', settings: 'تنظیمات و پوشه‌ها',
    kicker: 'کتابخانه‌ی بزرگ اسناد', hero: 'دنبال کدام کتاب می‌گردی؟',
    heroSub: 'به زبان خودت بپرس؛ فارسی، انگلیسی یا مخلوط. کتاب درست را با دلیل انتخابش از قفسه بیرون می‌کشم.',
    placeholder: 'مثلاً: راهنمای نصب داکر کجاست؟ یا docker networking',
    intent: 'قصد جستجو', found: 'کتاب پیدا شد', docs: 'سند در کتابخانه', indexed: 'کتابخانه‌ی ثبت‌شده',
    inboxN: 'در صندوق ورودی', dup: 'کاندید تکراری', recent: 'از قفسه‌ی اخیرها', add: 'افزودن به کتابخانه',
    dropT: 'فایل‌های مارک‌داون را اینجا رها کن',
    dropS: 'با چک تکراری و بدون بازنویسی ساکت، امن به پوشه‌ی مدیریت‌شده کپی و همان لحظه ایندکس می‌شوند.',
    pickFile: 'انتخاب فایل', pickFolder: 'ثبت پوشه‌ی موجود', shelf: 'قفسه‌ی امروز — روی کتاب‌ها نگه دار',
    light: '☀️ تالار روشن', night: '🌙 تالار شب', palette: 'فرمان سریع',
    reason: 'دلیل تطابق', openExt: 'باز کردن در ویرایشگر', reveal: 'نمایش در فایل‌منیجر',
    related: 'کتاب‌های مرتبط', meta: 'متادیتا', sections: 'بخش‌های سند', back: 'بازگشت',
    classify: 'طبقه‌بندی و ذخیره', type: 'نوع', domain: 'حوزه', status: 'وضعیت', project: 'پروژه',
    tags: 'تگ‌ها (با ویرگول)', tools: 'ابزارها (با ویرگول)',
    addLib: 'ثبت پوشه‌ی جدید', libPath: 'مسیر کامل پوشه روی ویندوز', libName: 'نام کتابخانه (اختیاری)',
    nativePick: 'انتخاب با پنجره‌ی ویندوز', scan: 'اسکن دوباره', removeLib: 'حذف از رجیستری',
    rebuild: 'بازسازی کامل ایندکس', shutdown: 'بستن برنامه', lang: 'زبان رابط',
    duplicates: 'تکراری‌ها (فقط گزارش)', missing: 'سندهای گمشده', broken: 'لینک‌های شکسته',
    warnings: 'هشدارهای ایندکس', events: 'رویدادهای سلامت', none: 'موردی نیست ✨',
    all: 'همه', loading: 'در حال گشتن در قفسه‌ها…', empty: 'در این قفسه کتابی نیست 🕯️',
    firstRun: 'هنوز پوشه‌ای ثبت نشده؛ از تنظیمات اولین پوشه‌ی اسنادت را ثبت کن تا تالار روشن شود.',
    goSettings: 'رفتن به تنظیمات', fav: 'علاقه‌مندی', viewed: 'اخیراً دیده‌شده',
    intents: { find: 'پیدا کردن سند', explain: 'توضیح موضوع', filter: 'فیلتر اسناد', compare: 'مقایسه‌ی اسناد', find_prompt: 'پیدا کردن پرامپت', related: 'اسناد مرتبط', create: 'ساختن', fix: 'رفع اشکال', summarize: 'خلاصه‌سازی', learn: 'یادگیری', implement: 'پیاده‌سازی' } as Record<string, string>,
  },
  en: {
    app: 'Personal Library', sub: 'Your hall of documents', dashboard: 'Dashboard', search: 'Smart Search',
    documents: 'All Documents', inbox: 'Inbox', health: 'Library Health', settings: 'Settings & Folders',
    kicker: 'The Great Library of Documents', hero: 'Which book are you looking for?',
    heroSub: 'Ask in your own words — Persian, English, or mixed. I will pull the right book off the shelf, with its reasons.',
    placeholder: 'e.g. where is my Docker install guide? or راهنمای داکر',
    intent: 'Search intent', found: 'books found', docs: 'documents in library', indexed: 'registered libraries',
    inboxN: 'in inbox', dup: 'duplicate candidates', recent: 'From the recent shelf', add: 'Add to the library',
    dropT: 'Drop Markdown files here',
    dropS: 'Copied safely into the managed folder with duplicate checks — never silently overwritten — and indexed instantly.',
    pickFile: 'Choose files', pickFolder: 'Register existing folder', shelf: "Today's shelf — hover the books",
    light: '☀️ Light hall', night: '🌙 Night hall', palette: 'Quick command',
    reason: 'Match reason', openExt: 'Open in editor', reveal: 'Show in file manager',
    related: 'Related books', meta: 'Metadata', sections: 'Sections', back: 'Back',
    classify: 'Classify & save', type: 'Type', domain: 'Domain', status: 'Status', project: 'Project',
    tags: 'Tags (comma separated)', tools: 'Tools (comma separated)',
    addLib: 'Register a new folder', libPath: 'Full folder path on Windows', libName: 'Library name (optional)',
    nativePick: 'Pick with Windows dialog', scan: 'Rescan', removeLib: 'Remove from registry',
    rebuild: 'Rebuild index', shutdown: 'Shut down app', lang: 'Interface language',
    duplicates: 'Duplicates (report only)', missing: 'Missing documents', broken: 'Broken links',
    warnings: 'Indexing warnings', events: 'Health events', none: 'Nothing here ✨',
    all: 'All', loading: 'Searching the shelves…', empty: 'No book on this shelf 🕯️',
    firstRun: 'No folder registered yet — register your first document folder in Settings to light the hall.',
    goSettings: 'Go to Settings', fav: 'Favorite', viewed: 'Recently viewed',
    intents: { find: 'Find document', explain: 'Explain topic', filter: 'Filter documents', compare: 'Compare documents', find_prompt: 'Find prompt', related: 'Related documents', create: 'Create', fix: 'Fix / troubleshoot', summarize: 'Summarize', learn: 'Learn', implement: 'Implement' } as Record<string, string>,
  },
} as const;

const COVERS: [string, string][] = [
  ['#274b3f', '#12271f'], ['#5c2434', '#2c1019'], ['#2c3560', '#141a33'],
  ['#5a3d16', '#2e1e09'], ['#3d2c56', '#1d1430'], ['#274b57', '#10242b'],
];
const SPINE_COLORS = ['#6e2434', '#2e6b57', '#27355c', '#7a5514', '#4a2c5a', '#274b57', '#8a3b2e', '#3d4a1f'];

function useCounter(target: number) {
  const [v, setV] = useState(0);
  useEffect(() => {
    let raf = 0; const t0 = performance.now();
    const tick = (t: number) => {
      const p = Math.min(1, (t - t0) / 1300);
      setV(Math.round(target * (1 - Math.pow(1 - p, 3))));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return v;
}

function Stat({ n, label, sub, lang }: { n: number; label: string; sub: string; lang: Lang }) {
  const v = useCounter(n);
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div className="stat" ref={ref} onPointerMove={(e) => {
      const r = ref.current!.getBoundingClientRect();
      ref.current!.style.setProperty('--mx', `${((e.clientX - r.left) / r.width) * 100}%`);
    }}>
      <div className="num">{v.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')}</div>
      <div className="lbl">{label}</div><div className="sub">{sub}</div>
    </div>
  );
}

function BookCard({ doc, lang, i, onOpen, onFav }: {
  doc: Doc; lang: Lang; i: number; onOpen: (d: Doc) => void; onFav: (d: Doc) => void;
}) {
  const t = T[lang];
  const [c1, c2] = COVERS[i % COVERS.length];
  const eff = doc.effective ?? {};
  const tags: string[] = [...(eff.tags ?? []), ...(eff.tools ?? [])];
  return (
    <article className="book" tabIndex={0} role="button" aria-label={doc.title}
      style={{ ['--c1' as any]: c1, ['--c2' as any]: c2, animationDelay: `${i * 60}ms` }}
      onClick={() => onOpen(doc)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen(doc); }
      }}>
      <div className="type">✦ {eff.type ?? doc.classification}
        <button className={`star ${doc.favorite ? 'on' : ''}`} title={t.fav} aria-label={t.fav} aria-pressed={doc.favorite}
          style={{ float: lang === 'fa' ? 'left' : 'right' }}
          onClick={(e) => { e.stopPropagation(); onFav(doc); }}>{doc.favorite ? '★' : '☆'}</button>
      </div>
      <h4>{doc.title}</h4>
      <p>{doc.snippet ?? ''}</p>
      {doc.reasons && doc.reasons.length > 0 && (
        <div className="why">{t.reason}: {doc.reasons.map((r) => lang === 'fa' ? r.fa : r.en).join('، ')}</div>)}
      {doc.relation && (
        <div className="why">{classifyStrings(lang).relatedWhy}: {doc.relation.reasons.map((r: any) => lang === 'fa' ? r.fa : r.en).join('، ')}</div>)}
      {tags.length > 0 && <div className="tags">{tags.map((x) => <span className="tag" key={x}>{x}</span>)}</div>}
      <div className="path">{doc.abs_path}</div>
    </article>
  );
}

export default function App() {
  const [lang, setLang] = useState<Lang>('fa');
  const [theme, setTheme] = useState<'night' | 'light'>('night');
  const [page, setPage] = useState<Page>('dashboard');
  const [toast, setToast] = useState('');
  const [error, setError] = useState('');
  const [dash, setDash] = useState<any>(null);
  const [libraries, setLibraries] = useState<Library[]>([]);
  const [query, setQuery] = useState('');
  const [intent, setIntent] = useState('find');
  const [intentOverride, setIntentOverride] = useState('');
  const [intentDetail, setIntentDetail] = useState<any>(null);
  const [groups, setGroups] = useState<any[] | null>(null);
  const [results, setResults] = useState<Doc[]>([]);
  const [suggests, setSuggests] = useState<string[]>([]);
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [docs, setDocs] = useState<Doc[]>([]);
  const [inbox, setInbox] = useState<Doc[]>([]);
  const [health, setHealth] = useState<any>(null);
  const [current, setCurrent] = useState<Doc | null>(null);
  const [content, setContent] = useState<any>(null);
  const [palette, setPalette] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [editorDocId, setEditorDocId] = useState<string | null>(null);
  const [over, setOver] = useState(false);
  const [wizard, setWizard] = useState(false);
  const [busy, setBusy] = useState(false);
  const t = T[lang];
  const toastTimer = useRef<number>(0);
  const searchTimer = useRef<number>(0);

  const say = useCallback((msg: string) => {
    setToast(msg);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(''), 3200);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const [d, s, fr] = await Promise.all([api('/api/v1/dashboard'), api('/api/v1/settings'),
        api('/api/v1/first-run').catch(() => ({ needed: false }))]);
      if (fr.needed) setWizard(true);
      setDash(d); setLibraries(d.libraries);
      if (s.language === 'en' || s.language === 'fa') setLang(s.language);
      if (s.theme === 'light' || s.theme === 'night') setTheme(s.theme);
    } catch (e: any) { setError(e.message); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
  }, [lang]);
  useEffect(() => { document.body.classList.toggle('light', theme === 'light'); }, [theme]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette(true); }
      if (e.key === 'Escape') setPalette(false);
    };
    addEventListener('keydown', onKey);
    return () => removeEventListener('keydown', onKey);
  }, []);

  // floating candle-dust
  const canvasRef = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = canvasRef.current; if (!cv) return;
    const ctx = cv.getContext('2d')!;
    let W = 0, H = 0, raf = 0;
    const resize = () => { W = cv.width = innerWidth; H = cv.height = innerHeight; };
    resize(); addEventListener('resize', resize);
    const parts = Array.from({ length: 70 }, () => ({
      x: Math.random() * innerWidth, y: Math.random() * innerHeight,
      r: 0.6 + Math.random() * 1.9, s: 0.12 + Math.random() * 0.4, ph: Math.random() * 6.28,
    }));
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const draw = (time: number) => {
      ctx.clearRect(0, 0, W, H);
      for (const p of parts) {
        if (!reduced) { p.y -= p.s; p.x += Math.sin(time / 1600 + p.ph) * 0.18; }
        if (p.y < -6) { p.y = H + 6; p.x = Math.random() * W; }
        const a = 0.25 + 0.55 * Math.abs(Math.sin(time / 900 + p.ph));
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.29);
        ctx.fillStyle = `rgba(255,214,140,${a})`;
        ctx.shadowColor = 'rgba(255,190,90,.9)'; ctx.shadowBlur = 8; ctx.fill();
      }
      if (!reduced) raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => { cancelAnimationFrame(raf); removeEventListener('resize', resize); };
  }, []);

  const doSearch = useCallback(async (q: string, f: Record<string, string>, override?: string) => {
    setBusy(true);
    try {
      const clean: Record<string, any> = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
      for (const k of ['tasks', 'intents', 'platforms', 'tools', 'tags'])
        if (clean[k]) clean[k] = [clean[k]];
      const r = await post('/api/v1/search',
        { query: q, filters: clean, limit: 60, intent: override || null });
      setResults(r.results); setIntent(r.intent);
      setIntentDetail(r.intent_detail); setGroups(r.groups);
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  }, []);

  const onQuery = (q: string) => {
    setQuery(q);
    window.clearTimeout(searchTimer.current);
    searchTimer.current = window.setTimeout(async () => {
      doSearch(q, filters);
      if (q.trim()) {
        try { setSuggests((await api(`/api/v1/search/suggestions?q=${encodeURIComponent(q)}`)).suggestions); }
        catch { setSuggests([]); }
      } else setSuggests([]);
    }, 280);
  };

  const openDoc = async (doc: Doc) => {
    try {
      const [full, c, sugg] = await Promise.all([
        api(`/api/v1/documents/${doc.id}`), api(`/api/v1/documents/${doc.id}/content`),
        api(`/api/v1/documents/${doc.id}/suggestions`).catch(() => ({ suggestions: [] })),
      ]);
      full.suggestions = sugg.suggestions;
      setCurrent(full); setContent(c); setPage('document');
      post(`/api/v1/documents/${doc.id}/view`).catch(() => undefined);
    } catch (e: any) { setError(e.message); }
  };

  const toggleFav = async (doc: Doc) => {
    try {
      const r = await post(`/api/v1/documents/${doc.id}/favorite`);
      const flip = (list: Doc[]) => list.map((d) => d.id === doc.id ? { ...d, favorite: r.favorite } : d);
      setResults(flip); setDocs(flip);
      if (current?.id === doc.id) setCurrent({ ...current, favorite: r.favorite });
      refresh();
    } catch (e: any) { setError(e.message); }
  };

  const goto = async (p: Page) => {
    setPage(p); setError('');
    try {
      if (p === 'documents') setDocs((await api('/api/v1/documents?limit=120')).documents);
      if (p === 'inbox') setInbox((await api('/api/v1/inbox?limit=120')).documents);
      if (p === 'health') setHealth(await api('/api/v1/health-report'));
      if (p === 'search' && results.length === 0) doSearch(query, filters);
      if (p === 'dashboard') refresh();
    } catch (e: any) { setError(e.message); }
  };

  const handleFiles = async (files: File[]) => {
    if (!libraries.length) { say(t.firstRun); goto('settings'); return; }
    try {
      const r = await uploadFiles(libraries[0].id, files);
      const summary = r.results.map((x: any) => `${x.filename}: ${x.status}`).join(' | ');
      say(summary); refresh();
    } catch (e: any) { setError(e.message); }
  };

  const stats = dash?.stats ?? { documents: 0, inbox: 0, duplicates: 0, libraries: 0, trashed: 0, archived: 0 };
  const navItems: [Page, string, string, number?][] = [
    ['dashboard', '🏰', t.dashboard], ['search', '🔮', t.search],
    ['documents', '📜', t.documents, stats.documents], ['browse', '🗂️', classifyStrings(lang).browse],
    ['inbox', '📥', t.inbox, stats.inbox],
    ['health', '🕯️', t.health], ['backups', '🛡️', releaseStrings(lang).backups],
    ['trash', '🗑️', strings(lang).trash, stats.trashed],
    ['settings', '⚙️', t.settings],
  ];
  const filterValues = useMemo(() => {
    const collect = (key: string) => Array.from(new Set(
      [...results, ...docs].map((d) => d.effective?.[key]).filter(Boolean))) as string[];
    const collectList = (key: string) => Array.from(new Set(
      [...results, ...docs].flatMap((d) => d.effective?.[key] ?? []))) as string[];
    return { type: collect('type'), domain: collect('domain'), status: collect('status'),
      purpose: collect('purpose'), tasks: collectList('tasks'),
      intents: collectList('intents'), platforms: collectList('platforms'),
      tools: collectList('tools') };
  }, [results, docs]);

  return (
    <>
      <canvas id="dust" ref={canvasRef}></canvas>
      <div className="glow a"></div><div className="glow b"></div>
      <div className="app">
        <aside className="side">
          <div className="brand">
            <div className="crest">📚</div>
            <div><h1>{t.app}</h1><small>{t.sub}</small></div>
          </div>
          <nav>
            {navItems.map(([p, ic, label, badge]) => (
              <button key={p} className={page === p || (page === 'document' && p === 'documents') ? 'on' : ''}
                onClick={() => goto(p)}>
                <span className="ic">{ic}</span>{label}
                {badge !== undefined && <span className="badge">{badge.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')}</span>}
              </button>
            ))}
          </nav>
          <div className="shelf">
            <div className="spines">
              {Array.from({ length: 26 }, (_, i) => (
                <div className="spine" key={i} aria-hidden="true"
                  style={{ height: `${58 + ((i * 37) % 30)}px`, background: `linear-gradient(180deg,${SPINE_COLORS[i % 8]},#170d05)` }} />
              ))}
            </div>
            <div className="plank"></div>
            <p>{t.shelf}</p>
          </div>
        </aside>

        <main>
          <div className="topbar">
            <button className="chip" onClick={() => {
              const next = theme === 'night' ? 'light' : 'night';
              setTheme(next); put('/api/v1/settings', { values: { theme: next } }).catch(() => undefined);
            }}>{theme === 'night' ? t.light : t.night}</button>
            <button className="chip" onClick={() => {
              const next = lang === 'fa' ? 'en' : 'fa';
              setLang(next); put('/api/v1/settings', { values: { language: next } }).catch(() => undefined);
            }}>{lang === 'fa' ? 'English' : 'فارسی'}</button>
            <button className="chip" onClick={() => setCreateOpen(true)}>📖 {strings(lang).create}</button>
            <button className="chip" onClick={() => setPalette(true)}>{t.palette} <span className="kbd">Ctrl K</span></button>
          </div>
          {error && <div className="err" role="alert">{error}</div>}

          {page === 'dashboard' && (
            <div className="page">
              <section className="hero">
                <div className="kicker">✦ &nbsp;{t.kicker}&nbsp; ✦</div>
                <h2>{t.hero}</h2><p>{t.heroSub}</p>
                <div className="searchwrap">
                  <div className="search">
                    <span className="mag">🔍</span>
                    <input value={query} placeholder={t.placeholder} aria-label={t.placeholder}
                      onChange={(e) => onQuery(e.target.value)}
                      onKeyDown={(e) => { if (e.key === 'Enter') goto('search'); }} />
                    <span className="kbd">Ctrl K</span>
                  </div>
                  <div className="intent">{t.intent}: <b>{t.intents[intent] ?? intent}</b>
                    {query && <> — {results.length} {t.found}</>}</div>
                  {suggests.length > 0 && (
                    <div className="suggest">
                      {suggests.slice(0, 5).map((s) => (
                        <button key={s} onClick={() => { onQuery(s); goto('search'); }}>✦ {s}</button>))}
                    </div>)}
                </div>
              </section>

              {libraries.length === 0 && (
                <div className="panel" style={{ textAlign: 'center' }}>
                  <p>{t.firstRun}</p>
                  <button className="btn" onClick={() => goto('settings')}>{t.goSettings}</button>
                </div>)}

              <section className="stats">
                <Stat n={stats.documents} label={t.docs} sub="" lang={lang} />
                <Stat n={stats.libraries} label={t.indexed} sub="" lang={lang} />
                <Stat n={stats.inbox} label={t.inboxN} sub="" lang={lang} />
                <Stat n={stats.duplicates} label={t.dup} sub="" lang={lang} />
              </section>

              <div className="sec"><span className="orn">✦</span><h3>{t.recent}</h3><div className="rule"></div></div>
              <section className="grid">
                {(dash?.recent ?? []).map((d: Doc, i: number) => (
                  <BookCard key={d.id} doc={d} lang={lang} i={i} onOpen={openDoc} onFav={toggleFav} />))}
              </section>
              {(dash?.recent ?? []).length === 0 && <div className="empty" style={{ display: 'block' }}>{t.empty}</div>}

              <div className="sec"><span className="orn">✦</span><h3>{t.add}</h3><div className="rule"></div></div>
              <DropZone t={t} over={over} setOver={setOver} onFiles={handleFiles}
                onPickFolder={() => goto('settings')} />
            </div>
          )}

          {page === 'search' && (
            <div className="page">
              <div className="searchwrap" style={{ marginTop: 18 }}>
                <div className="search">
                  <span className="mag">🔍</span>
                  <input autoFocus value={query} placeholder={t.placeholder}
                    onChange={(e) => onQuery(e.target.value)} />
                </div>
                <div className="intent">{t.intent}: <b>{t.intents[intent] ?? intent}</b> — {results.length} {t.found}
                  {busy && <span className="spin"> 🕯️</span>}
                  {intentDetail && Object.values(intentDetail.entities ?? {}).flat().length > 0 && (
                    <> · {classifyStrings(lang).entities}: {Object.values(intentDetail.entities).flat().join('، ')}</>)}
                </div>
              </div>
              <div className="filters">
                <select value={intentOverride} onChange={(e) => {
                  setIntentOverride(e.target.value); doSearch(query, filters, e.target.value);
                }}>
                  <option value="">{classifyStrings(lang).intentOverride}: {classifyStrings(lang).auto}</option>
                  {Object.entries(t.intents).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
                {(['type', 'domain', 'status', 'purpose', 'tasks', 'intents', 'platforms', 'tools'] as const).map((key) => (
                  <select key={key} value={filters[key] ?? ''} onChange={(e) => {
                    const f = { ...filters, [key]: e.target.value }; setFilters(f); doSearch(query, f);
                  }}>
                    <option value="">{(classifyStrings(lang) as any)[key === 'tasks' ? 'task' : key === 'intents' ? 'intent' : key] ?? (t as any)[key]}: {t.all}</option>
                    {filterValues[key].map((v) => <option key={v} value={v}>{v}</option>)}
                  </select>
                ))}
                <select value={filters.language ?? ''} onChange={(e) => {
                  const f = { ...filters, language: e.target.value }; setFilters(f); doSearch(query, f);
                }}>
                  <option value="">{t.lang}: {t.all}</option><option value="fa">فارسی</option>
                  <option value="en">English</option><option value="mixed">Mixed</option>
                </select>
                <select value={filters.library_id ?? ''} onChange={(e) => {
                  const f = { ...filters, library_id: e.target.value }; setFilters(f); doSearch(query, f);
                }}>
                  <option value="">{t.settings}: {t.all}</option>
                  {libraries.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
                </select>
              </div>
              {groups && groups.length > 0 && (
                <div className="panel"><h3>{classifyStrings(lang).compareGroups}</h3>
                  <div className="tags">{groups.map((g) => (
                    <span className="tag" key={g.key}>{g.key} · {g.count}</span>))}</div>
                </div>)}
              <section className="grid">
                {results.map((d, i) => <BookCard key={d.id} doc={d} lang={lang} i={i} onOpen={openDoc} onFav={toggleFav} />)}
              </section>
              {results.length === 0 && !busy && <div className="empty" style={{ display: 'block' }}>{t.empty}</div>}
            </div>
          )}

          {page === 'documents' && (
            <div className="page">
              <div className="sec"><span className="orn">✦</span><h3>{t.documents}</h3><div className="rule"></div></div>
              <section className="grid">
                {docs.map((d, i) => <BookCard key={d.id} doc={d} lang={lang} i={i} onOpen={openDoc} onFav={toggleFav} />)}
              </section>
              {docs.length === 0 && <div className="empty" style={{ display: 'block' }}>{t.empty}</div>}
            </div>
          )}

          {page === 'browse' && (
            <BrowsePage lang={lang} onOpen={openDoc} say={say} setError={setError} />
          )}

          {page === 'inbox' && (
            <InboxPage docs={inbox} t={t} lang={lang} onOpen={openDoc}
              onDone={async () => { setInbox((await api('/api/v1/inbox?limit=120')).documents); refresh(); }}
              say={say} setError={setError} />
          )}

          {page === 'health' && health && (
            <div className="page">
              <div className="sec"><span className="orn">✦</span><h3>{t.health}</h3><div className="rule"></div></div>
              <HealthSection title={t.duplicates} empty={t.none}
                items={health.duplicates.flatMap((g: any) => g.documents.map((d: Doc) => ({ title: d.title, sub: d.abs_path, doc: d })))}
                onOpen={openDoc} />
              <HealthSection title={t.missing} empty={t.none}
                items={health.missing.map((d: Doc) => ({ title: d.title, sub: d.abs_path, doc: d }))} onOpen={openDoc} />
              <HealthSection title={t.broken} empty={t.none}
                items={health.broken_links.map((b: any) => ({ title: `${b.title} ← ${b.raw_target}`, sub: b.rel_path }))} />
              <HealthSection title={t.warnings} empty={t.none}
                items={health.warnings.map((d: Doc) => ({ title: d.title, sub: d.warnings.join(', '), doc: d }))} onOpen={openDoc} />
              <HealthSection title={t.events} empty={t.none}
                items={health.events.map((e: any) => ({ title: e.kind, sub: JSON.stringify(e.detail) }))} />
              <HealthSection title="🧾 Audit log" empty={t.none}
                items={(health.audit_log ?? []).map((a: any) => ({
                  title: `${a.action} — ${a.result}`, sub: `${a.created_at} ${JSON.stringify(a.detail)}`,
                }))} />
              <div className="panel">SQLite integrity: <b>{health.db_integrity}</b></div>
            </div>
          )}

          {page === 'settings' && (
            <SettingsPage t={t} lang={lang} libraries={libraries} refresh={refresh} say={say} setError={setError} onResumeWizard={() => setWizard(true)} />
          )}

          {page === 'document' && current && content && (
            <DocumentPage doc={current} content={content} t={t} lang={lang} query={query}
              libraries={libraries}
              onBack={() => goto('documents')} onOpen={openDoc} onFav={toggleFav} say={say} setError={setError}
              onEdit={(d: Doc) => { setEditorDocId(d.id); setPage('editor'); }}
              onChanged={async () => { refresh(); if (current) openDoc(current); }}
              onGone={() => { refresh(); goto('documents'); }} />
          )}

          {page === 'editor' && editorDocId && (
            <Suspense fallback={<div className="empty" style={{ display: 'block' }}>🕯️</div>}>
              <EditorPage docId={editorDocId} lang={lang} say={say} setError={setError}
                onBack={() => { refresh(); goto('documents'); }} />
            </Suspense>
          )}

          {page === 'backups' && (
            <BackupPage lang={lang} say={say} setError={setError} refresh={refresh} />
          )}

          {page === 'trash' && (
            <TrashPage lang={lang} say={say} setError={setError} refresh={refresh} onOpen={openDoc} />
          )}
        </main>
      </div>

      {wizard && (
        <FirstRunWizard lang={lang} setLang={setLang} theme={theme} setTheme={setTheme}
          libraries={libraries} refresh={refresh} say={say} setError={setError}
          onDone={() => { setWizard(false); refresh(); }} />
      )}
      {createOpen && (
        <CreateDialog lang={lang} libraries={libraries} setError={setError}
          onClose={() => setCreateOpen(false)}
          onCreated={(doc) => { setCreateOpen(false); refresh(); setEditorDocId(doc.id); setPage('editor'); }} />
      )}
      {palette && (
        <div className="palette open" role="dialog" aria-modal="true" aria-label={t.palette}
          onKeyDown={(e) => { if (e.key === 'Escape') setPalette(false); }}
          onClick={(e) => { if (e.target === e.currentTarget) setPalette(false); }}>
          <div className="pal">
            <input autoFocus placeholder={t.placeholder} aria-label={t.placeholder} value={query}
              onChange={(e) => onQuery(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { setPalette(false); goto('search'); } }} />
            <div className="row" tabIndex={0} role="button" onClick={() => { setPalette(false); goto('search'); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); goto('search'); } }}>🔮 {t.search}</div>
            <div className="row" tabIndex={0} role="button" onClick={() => { setPalette(false); goto('inbox'); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); goto('inbox'); } }}>📥 {t.inbox} ({stats.inbox})</div>
            <div className="row" tabIndex={0} role="button" onClick={() => { setPalette(false); goto('health'); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); goto('health'); } }}>🕯️ {t.health}</div>
            <div className="row" onClick={async () => {
              setPalette(false); say(t.loading);
              try { await post('/api/v1/indexing/rebuild'); say('✨'); refresh(); }
              catch (e: any) { setError(e.message); }
            }}>🔁 {t.rebuild}</div>
            {results.slice(0, 5).map((d) => (
              <div className="row" tabIndex={0} role="button" key={d.id} onClick={() => { setPalette(false); openDoc(d); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); openDoc(d); } }}>📖 {d.title}</div>))}
          </div>
        </div>
      )}
      <div className={`toast ${toast ? 'show' : ''}`} role="status" aria-live="polite">{toast}</div>
    </>
  );
}

function DropZone({ t, over, setOver, onFiles, onPickFolder }: any) {
  const inputRef = useRef<HTMLInputElement>(null);
  return (
    <section className={`drop ${over ? 'over' : ''}`}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); onFiles(Array.from(e.dataTransfer.files)); }}>
      <span className="big">📖</span>
      <h4>{t.dropT}</h4><p>{t.dropS}</p>
      <input ref={inputRef} type="file" accept=".md,.markdown,.mdx" multiple hidden
        onChange={(e) => { if (e.target.files) onFiles(Array.from(e.target.files)); e.target.value = ''; }} />
      <button className="btn" onClick={() => inputRef.current?.click()}>{t.pickFile}</button>{' '}
      <button className="btn ghost" onClick={onPickFolder}>{t.pickFolder}</button>
    </section>
  );
}

function HealthSection({ title, items, empty, onOpen }: any) {
  return (
    <div className="panel"><h3>{title} ({items.length})</h3>
      {items.length === 0 && <p style={{ color: 'var(--muted)' }}>{empty}</p>}
      {items.slice(0, 50).map((it: any, i: number) => (
        <div className="rowline" key={i}>
          <div className="grow">
            <div>{it.title}</div><div className="sub">{it.sub}</div>
          </div>
          {it.doc && onOpen && <button className="chip" aria-label={it.title} onClick={() => onOpen(it.doc)}>📖</button>}
        </div>))}
    </div>
  );
}

function InboxPage({ docs, t, lang, onOpen, onDone, say, setError }: any) {
  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3>{t.inbox} ({docs.length})</h3><div className="rule"></div></div>
      {docs.length === 0 && <div className="empty" style={{ display: 'block' }}>{t.none}</div>}
      {docs.map((d: Doc) => (
        <div className="panel" key={d.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow"><b>{d.title}</b><div className="sub">{d.abs_path}</div></div>
            <button className="chip" aria-label={d.title} onClick={() => onOpen(d)}>📖</button>
          </div>
          <SuggestionChips doc={d} lang={lang} say={say} setError={setError} onDone={onDone} />
          <div style={{ marginTop: 16 }}>
            <ClassifyForm doc={d} lang={lang} say={say} setError={setError} onDone={onDone} />
          </div>
        </div>
      ))}
    </div>
  );
}

function SettingsPage({ t, lang, libraries, refresh, say, setError, onResumeWizard }: any) {
  const [path, setPath] = useState('');
  const [name, setName] = useState('');
  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3>{t.settings}</h3><div className="rule"></div></div>
      <div className="panel">
        <h3>{t.addLib}</h3>
        <label className="fl">{t.libPath}</label>
        <input type="text" value={path} dir="ltr" placeholder="D:\Documents\Notes"
          onChange={(e) => setPath(e.target.value)} />
        <label className="fl">{t.libName}</label>
        <input type="text" value={name} onChange={(e) => setName(e.target.value)} />
        <div style={{ marginTop: 18, display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button className="btn ghost" onClick={async () => {
            try {
              const r = await post('/api/v1/libraries/pick-folder');
              if (r.path) setPath(r.path);
            } catch (e: any) { setError(e.message); }
          }}>{t.nativePick}</button>
          <button className="btn" onClick={async () => {
            try {
              const r = await post('/api/v1/libraries', { path, name: name || null });
              say(`✨ ${r.library.name}: ${r.scan.indexed}`); setPath(''); setName(''); refresh();
            } catch (e: any) { setError(e.message); }
          }}>{t.addLib}</button>
        </div>
      </div>
      {libraries.map((l: Library) => (
        <div className="panel" key={l.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow"><b>{l.name}</b> ({l.document_count})
              <div className="sub">{l.root_path}</div></div>
            <button className="chip" onClick={async () => {
              try { const r = await post(`/api/v1/libraries/${l.id}/scan`); say(JSON.stringify(r)); refresh(); }
              catch (e: any) { setError(e.message); }
            }}>{t.scan}</button>
            <button className="chip" onClick={async () => {
              try { await del(`/api/v1/libraries/${l.id}`); refresh(); }
              catch (e: any) { setError(e.message); }
            }}>{t.removeLib}</button>
          </div>
        </div>
      ))}
      <div className="panel">
        <button className="btn ghost" onClick={async () => {
          try { await post('/api/v1/first-run/reset'); onResumeWizard(); }
          catch (e: any) { setError(e.message); }
        }}>🏰 {releaseStrings(lang).resumeWizard}</button>
      </div>
      <DiagnosticsPanel lang={lang} say={say} setError={setError} />
      <TaxonomyManager lang={lang} say={say} setError={setError} />
      <SynonymsManager lang={lang} say={say} setError={setError} />
      <div className="panel" style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
        <button className="btn ghost" onClick={async () => {
          try { await post('/api/v1/indexing/rebuild'); say('✨'); refresh(); }
          catch (e: any) { setError(e.message); }
        }}>{t.rebuild}</button>
        <button className="btn ghost" onClick={async () => {
          try { await post('/api/v1/system/shutdown'); say('🌙'); }
          catch (e: any) { setError(e.message); }
        }}>{t.shutdown}</button>
      </div>
    </div>
  );
}

function DocumentPage({ doc, content, t, lang, query, libraries, onBack, onOpen, onFav, say, setError, onEdit, onChanged, onGone }: any) {
  const ms = strings(lang);
  const [moveOpen, setMoveOpen] = useState(false);
  const [fmOpen, setFmOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const viewRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const root = viewRef.current;
    if (!root || !query.trim()) return;
    const terms = query.toLowerCase().split(/\s+/).filter((x: string) => x.length > 1);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes: Text[] = [];
    while (walker.nextNode()) nodes.push(walker.currentNode as Text);
    for (const node of nodes) {
      const lower = node.data.toLowerCase();
      const term = terms.find((x: string) => lower.includes(x));
      if (!term) continue;
      const idx = lower.indexOf(term);
      const mark = document.createElement('mark');
      mark.textContent = node.data.slice(idx, idx + term.length);
      const after = document.createTextNode(node.data.slice(idx + term.length));
      node.data = node.data.slice(0, idx);
      node.parentNode?.insertBefore(mark, node.nextSibling);
      node.parentNode?.insertBefore(after, mark.nextSibling);
    }
  }, [content, query]);

  const eff = doc.effective ?? {};
  const sources = eff._sources ?? {};
  return (
    <div className="page">
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 14 }}>
        <button className="chip" onClick={onBack}>← {t.back}</button>
        <button className="chip" onClick={async () => {
          try { await post(`/api/v1/documents/${doc.id}/open-external`, { action: 'open' }); }
          catch (e: any) { setError(e.message); }
        }}>{t.openExt}</button>
        <button className="chip" onClick={async () => {
          try { await post(`/api/v1/documents/${doc.id}/open-external`, { action: 'reveal' }); }
          catch (e: any) { setError(e.message); }
        }}>{t.reveal}</button>
        <button className={`star ${doc.favorite ? 'on' : ''}`} title={t.fav} aria-label={t.fav} aria-pressed={doc.favorite}
          onClick={() => onFav(doc)}>{doc.favorite ? '★' : '☆'}</button>
        <button className="btn" onClick={() => onEdit(doc)}>{ms.edit}</button>
        <button className="chip" onClick={() => setMoveOpen(true)}>🗂️ {ms.move}</button>
        <button className="chip" onClick={() => setFmOpen(true)}>✦ {ms.frontmatter}</button>
        <button className="chip" onClick={() => setHistoryOpen(!historyOpen)}>🕰️ {ms.history}</button>
        {doc.status === 'archived' ? (
          <button className="chip" onClick={async () => {
            try { await post(`/api/v1/documents/${doc.id}/unarchive`); say('✨'); onChanged(); }
            catch (e: any) { setError(e.detail?.error ?? e.message); }
          }}>📦 {ms.unarchive}</button>
        ) : (
          <button className="chip" onClick={async () => {
            try { await post(`/api/v1/documents/${doc.id}/archive`); say('📦'); onGone(); }
            catch (e: any) { setError(e.detail?.error ?? e.message); }
          }}>📦 {ms.archive}</button>
        )}
        <button className="chip" onClick={async () => {
          try { await post(`/api/v1/documents/${doc.id}/trash`); say('🗑️'); onGone(); }
          catch (e: any) { setError(e.detail?.error ?? e.message); }
        }}>🗑️ {ms.toTrash}</button>
      </div>
      {moveOpen && (
        <MoveDialog doc={doc} lang={lang} libraries={libraries} say={say} setError={setError}
          onClose={() => setMoveOpen(false)} onDone={onChanged} />)}
      {fmOpen && (
        <FrontmatterDialog doc={doc} lang={lang} say={say} setError={setError}
          onClose={() => setFmOpen(false)} onDone={onChanged} />)}
      {historyOpen && (
        <HistoryPanel doc={doc} lang={lang} say={say} setError={setError} onRestored={onChanged} />)}
      <div className="sec"><span className="orn">✦</span><h3>{doc.title}</h3><div className="rule"></div></div>
      <div className="sub" style={{ color: 'var(--muted)', direction: 'ltr', textAlign: 'left', fontFamily: 'Georgia,serif' }}>
        {doc.abs_path}</div>
      <div className="panel">
        <h3>{t.meta}</h3>
        <table className="meta-table"><tbody>
          {Object.entries(eff).filter(([k]) => k !== '_sources').map(([k, v]: any) => (
            <tr key={k}><td>{k}</td><td>{Array.isArray(v) ? v.join(', ') : String(v)}
              {sources[k] && <span className="src">{sources[k]}</span>}</td></tr>
          ))}
          <tr><td>language</td><td>{doc.language}</td></tr>
          <tr><td>SHA-256</td><td dir="ltr" style={{ fontFamily: 'Georgia,serif', fontSize: 12 }}>{doc.content_hash}</td></tr>
        </tbody></table>
      </div>
      <div className="panel">
        <h3>{classifyStrings(lang).classify}</h3>
        <SuggestionChips doc={doc} lang={lang} say={say} setError={setError} onDone={onChanged} />
        <div style={{ marginTop: 16 }}>
          <ClassifyForm doc={doc} lang={lang} say={say} setError={setError} onDone={onChanged} />
        </div>
      </div>
      {(doc.sections ?? []).length > 1 && (
        <div className="panel"><h3>{t.sections}</h3>
          {doc.sections.filter((s: any) => s.heading).map((s: any) => (
            <div key={s.idx} style={{ paddingInlineStart: (s.level - 1) * 18, color: 'var(--ink-dim)' }}>
              {s.heading_path}</div>))}
        </div>)}
      <div className="panel docview" ref={viewRef}
        onClick={async (e) => {
          const a = (e.target as HTMLElement).closest?.('a[data-local-link]');
          if (!a) return;
          e.preventDefault();
          const target = a.getAttribute('data-local-link') ?? '';
          const name = target.split('/').pop()?.replace(/\.(md|markdown|mdx)$/i, '') ?? target;
          try {
            const r = await post('/api/v1/search', { query: name, limit: 5 });
            const hit = (r.results ?? []).find((d: Doc) => d.id !== doc.id) ?? r.results?.[0];
            if (hit) onOpen(hit); else say('🔗؟');
          } catch (err: any) { setError(err.message); }
        }}
        dangerouslySetInnerHTML={{ __html: content.html }} />
      {(doc.related ?? []).length > 0 && (
        <>
          <div className="sec"><span className="orn">✦</span><h3>{t.related}</h3><div className="rule"></div></div>
          <section className="grid">
            {doc.related.map((d: Doc, i: number) => (
              <BookCard key={d.id} doc={d} lang={lang} i={i} onOpen={onOpen} onFav={onFav} />))}
          </section>
        </>)}
      <span hidden>{say ? '' : ''}</span>
    </div>
  );
}
