import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, post, put, del, uploadFiles, assetUrl, hasToken, Doc, Library } from './api';
import { friendlyError } from './errors';
import { Icon, BrowseButton } from './icons';
import { CreateDialog, MoveDialog, FrontmatterDialog, HistoryPanel, TrashPage, strings } from './manage';
import { BrowsePage, ClassifyForm, SuggestionChips, SynonymsManager, TaxonomyManager, classifyStrings, valueLabel } from './classify';
import { Dropdown } from './dropdown';
import { ExtensionActivate, InjectPanel, injectStrings } from './inject';
import { BackupPage, DiagnosticsPanel, FirstRunWizard, releaseStrings } from './release';
const EditorPage = lazy(() => import('./editor').then((m) => ({ default: m.EditorPage })));

type Lang = 'fa' | 'en';
type Page = 'dashboard' | 'search' | 'documents' | 'browse' | 'inbox' | 'health' | 'settings' | 'document' | 'editor' | 'trash' | 'backups';

const T = {
  fa: {
    app: 'کتابخانه‌ی شخصی', sub: 'تالار اسناد تو', dashboard: 'داشبورد', search: 'جستجوی هوشمند',
    documents: 'همه‌ی اسناد', inbox: 'صندوق ورودی', health: 'سلامت کتابخانه', settings: 'تنظیمات و پوشه‌ها',
    kicker: 'کتابخانه‌ی فایل‌های مارک‌داون تو', hero: 'دنبال کدام MD می‌گردی؟',
    heroSub: 'نام سند، موضوع یا چند واژه از متنش را بنویس؛ فارسی، انگلیسی یا مخلوط. سند درست را با دلیل انتخابش نشان می‌دهم.',
    placeholder: 'مثلاً: راهنمای نصب داکر یا docker networking',
    intent: 'قصد جستجو', found: 'کتاب پیدا شد', docs: 'سند در کتابخانه', indexed: 'کتابخانه‌ی ثبت‌شده',
    inboxN: 'منتظر طبقه‌بندی', dup: 'تکراری احتمالی', recent: 'آخرین سندهای اضافه‌شده', add: 'افزودن به کتابخانه',
    dropT: 'افزودن فایل جدید',
    dropS: 'فایل MD را اینجا رها کن یا کلیک کن؛ همان لحظه اضافه و قابل جستجو می‌شود. بعداً اگر خواستی، در صندوق ورودی طبقه‌بندی‌اش کن.',
    pickFile: 'افزودن فایل', pickFolder: 'ثبت پوشه‌ی موجود',
    adding: 'در حال افزودن…', addedFiles: 'فایل اضافه شد ✨',
    dupFiles: 'تکراری بود و رد شد', rejectedFiles: 'پذیرفته نشد',
    noFiles: 'فایلی انتخاب نشد', registeredDocs: 'سند ایندکس شد ✨',
    pickFirst: 'قدم اول: با این دکمه پوشه را انتخاب کن؛ همان لحظه ثبت و اسکن می‌شود و سندهایش در «همه‌ی اسناد» دیده می‌شوند.',
    manualPath: 'یا مسیر پوشه را دستی وارد کن', shelf: 'قفسه‌ی امروز — روی کتاب‌ها نگه دار',
    light: 'تالار روشن', night: 'تالار شب', palette: 'فرمان سریع',
    reason: 'دلیل تطابق', openExt: 'باز کردن در ویرایشگر', reveal: 'نمایش در فایل‌منیجر',
    related: 'کتاب‌های مرتبط', meta: 'متادیتا', sections: 'بخش‌های سند', back: 'بازگشت',
    classify: 'طبقه‌بندی و ذخیره', type: 'نوع', domain: 'حوزه', status: 'وضعیت', project: 'پروژه',
    tags: 'تگ‌ها (با ویرگول)', tools: 'ابزارها (با ویرگول)',
    addLib: 'ثبت پوشه‌ی جدید', libPath: 'مسیر کامل پوشه روی ویندوز', libName: 'نام کتابخانه (اختیاری)',
    nativePick: 'انتخاب با پنجره‌ی ویندوز', scan: 'اسکن دوباره', removeLib: 'حذف از رجیستری',
    rebuild: 'بازسازی کامل ایندکس', shutdown: 'بستن برنامه', lang: 'زبان رابط',
    shutdownGuide: 'بستن تب مرورگر برنامه را نمی‌بندد. برای خاموش‌کردن کامل — مثلاً قبل از به‌روزرسانی به نسخه‌ی تازه — این دکمه را بزن؛ بعد exe تازه را اجرا کن. داده‌هایت سر جایشان می‌مانند.',
    shutdownConfirm: 'برنامه کاملاً بسته شود؟ داشبورد از دسترس خارج می‌شود تا وقتی exe را دوباره اجرا کنی.',
    alreadyRunning: 'برنامه از قبل در حال اجرا بود؛ همان داشبورد باز شد و سرور دومی ساخته نشد.',
    alreadyRunningOld: 'نسخه‌ی {running} هنوز در حال اجراست و exe نسخه‌ی {launched} که تازه اجرا کردی شروع نشد. برای به‌روزرسانی: اول همین‌جا دکمه‌ی «بستن برنامه» را بزن، بعد exe نسخه‌ی {launched} را دوباره اجرا کن. داده‌هایت حفظ می‌شوند.',
    dismiss: 'فهمیدم',
    duplicates: 'تکراری‌ها (فقط گزارش)', missing: 'سندهای گمشده', broken: 'لینک‌های شکسته',
    warnings: 'هشدارهای ایندکس', events: 'رویدادهای سلامت', none: 'موردی نیست ✨',
    all: 'همه', loading: 'در حال جستجو…',
    empty: 'هنوز سندی اینجا نیست؛ با کارت «افزودن فایل جدید» اولین فایل MD را اضافه کن.',
    fav: 'علاقه‌مندی', viewed: 'اخیراً دیده‌شده',
    shelfTitle: 'قفسه‌ی امروز',
    shelfSub: 'سندهای امروز، علاقه‌مندی‌ها و منتظر طبقه‌بندی؛ روی هر کتاب کلیک کن تا باز شود.',
    shelfEmpty: 'هنوز کتابی روی قفسه‌ی امروز نیست. یک فایل MD اضافه کن تا اینجا دیده شود.',
    shelfMore: 'سند دیگر — دیدن همه',
    shelfReasons: { opened_today: 'امروز باز شده', added_today: 'امروز اضافه شده',
      edited_today: 'امروز ویرایش شده', favorite: 'علاقه‌مندی', inbox: 'منتظر طبقه‌بندی' } as Record<string, string>,
    inboxGuide: 'این سندها تازه اضافه شده‌اند. اول از دراپ‌داون‌های هر سند انتخاب کن و «طبقه‌بندی و ذخیره» را بزن؛ پیشنهادهای برنامه زیر فرم‌اند و می‌توانی بپذیری یا ردشان کنی. طبقه‌بندی اختیاری است؛ جستجو بدون آن هم کار می‌کند.',
    healthGuide: 'اینجا مشکل‌های کتابخانه را می‌بینی: سند تکراری، فایل گمشده و لینک شکسته. هیچ‌چیز خودکار حذف نمی‌شود؛ تصمیم با توست.',
    registerGuide: 'اگر فایل‌های MD تو در یک پوشه‌اند، آن پوشه را ثبت کن تا همه‌اش خوانده و ایندکس شود. فایل‌ها جابه‌جا نمی‌شوند و همان‌جا می‌مانند.',
    intents: { find: 'پیدا کردن سند', explain: 'توضیح موضوع', filter: 'فیلتر اسناد', compare: 'مقایسه‌ی اسناد', find_prompt: 'پیدا کردن پرامپت', related: 'اسناد مرتبط', create: 'ساختن', fix: 'رفع اشکال', summarize: 'خلاصه‌سازی', learn: 'یادگیری', implement: 'پیاده‌سازی' } as Record<string, string>,
  },
  en: {
    app: 'Personal Library', sub: 'Your hall of documents', dashboard: 'Dashboard', search: 'Smart Search',
    documents: 'All Documents', inbox: 'Inbox', health: 'Library Health', settings: 'Settings & Folders',
    kicker: 'Your Markdown library', hero: 'Which MD are you looking for?',
    heroSub: 'Type a document name, a topic, or a few words from its text — Persian, English, or mixed. I will show the right document with its match reasons.',
    placeholder: 'e.g. docker install guide or راهنمای داکر',
    intent: 'Search intent', found: 'books found', docs: 'documents in library', indexed: 'registered libraries',
    inboxN: 'awaiting classification', dup: 'possible duplicates', recent: 'Recently added documents', add: 'Add to the library',
    dropT: 'Add a new file',
    dropS: 'Drop MD files here or click to pick — added and searchable instantly. Classify later in the inbox, only if you want.',
    pickFile: 'Add files', pickFolder: 'Register existing folder',
    adding: 'Adding…', addedFiles: 'file(s) added ✨',
    dupFiles: 'duplicate(s) skipped', rejectedFiles: 'rejected',
    noFiles: 'No file selected', registeredDocs: 'documents indexed ✨',
    pickFirst: 'Step one: pick the folder with this button; it is registered and scanned immediately and its documents appear under “All Documents”.',
    manualPath: 'Or type the folder path manually', shelf: "Today's shelf — hover the books",
    light: 'Light hall', night: 'Night hall', palette: 'Quick command',
    reason: 'Match reason', openExt: 'Open in editor', reveal: 'Show in file manager',
    related: 'Related books', meta: 'Metadata', sections: 'Sections', back: 'Back',
    classify: 'Classify & save', type: 'Type', domain: 'Domain', status: 'Status', project: 'Project',
    tags: 'Tags (comma separated)', tools: 'Tools (comma separated)',
    addLib: 'Register a new folder', libPath: 'Full folder path on Windows', libName: 'Library name (optional)',
    nativePick: 'Pick with Windows dialog', scan: 'Rescan', removeLib: 'Remove from registry',
    rebuild: 'Rebuild index', shutdown: 'Shut down app', lang: 'Interface language',
    shutdownGuide: 'Closing the browser tab does not stop the app. To shut it down fully — for example before updating to a new version — press this button, then run the new exe. Your data stays in place.',
    shutdownConfirm: 'Shut the app down completely? The dashboard will be unavailable until you run the exe again.',
    alreadyRunning: 'The app was already running; the existing dashboard was opened and no second server was started.',
    alreadyRunningOld: 'Version {running} is still running, so the {launched} exe you just launched did not start. To update: press “Shut down app” here first, then run the {launched} exe again. Your data is preserved.',
    dismiss: 'Got it',
    duplicates: 'Duplicates (report only)', missing: 'Missing documents', broken: 'Broken links',
    warnings: 'Indexing warnings', events: 'Health events', none: 'Nothing here ✨',
    all: 'All', loading: 'Searching…',
    empty: 'No documents here yet — add your first MD file with the “Add a new file” card.',
    fav: 'Favorite', viewed: 'Recently viewed',
    shelfTitle: "Today's shelf",
    shelfSub: "Today's documents, favorites and inbox items — click any book to open it.",
    shelfEmpty: "Nothing on today's shelf yet. Add an MD file and it will appear here.",
    shelfMore: 'more — see all',
    shelfReasons: { opened_today: 'Opened today', added_today: 'Added today',
      edited_today: 'Edited today', favorite: 'Favorite', inbox: 'Awaiting classification' } as Record<string, string>,
    inboxGuide: 'These documents were just added. First pick from each document’s dropdowns and press “Classify & save”; the app’s suggestions are below the form to accept or reject. Classification is optional; search works without it.',
    healthGuide: 'Library problems live here: duplicates, missing files and broken links. Nothing is deleted automatically; you decide.',
    registerGuide: 'If your MD files already live in a folder, register it and everything inside is read and indexed. Files are not moved; they stay where they are.',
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

const TYPE_LABELS: Record<string, { fa: string; en: string }> = {
  guide: { fa: 'راهنما', en: 'Guide' }, tutorial: { fa: 'آموزش', en: 'Tutorial' },
  reference: { fa: 'مرجع', en: 'Reference' }, standard: { fa: 'استاندارد', en: 'Standard' },
  prompt: { fa: 'پرامپت', en: 'Prompt' }, 'agent-skill': { fa: 'مهارت ایجنت', en: 'Agent skill' },
  playbook: { fa: 'پلی‌بوک', en: 'Playbook' }, research: { fa: 'پژوهش', en: 'Research' },
  'project-specification': { fa: 'مشخصات پروژه', en: 'Project specification' },
  template: { fa: 'قالب', en: 'Template' }, adr: { fa: 'تصمیم معماری', en: 'ADR' },
  'personal-note': { fa: 'یادداشت شخصی', en: 'Personal note' },
  checklist: { fa: 'چک‌لیست', en: 'Checklist' },
  inbox: { fa: 'منتظر طبقه‌بندی', en: 'Awaiting classification' },
  classified: { fa: 'طبقه‌بندی‌شده', en: 'Classified' },
};
export const typeLabel = (v: string, lang: Lang) => TYPE_LABELS[v]?.[lang] ?? v;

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
      <div className="type"><span>✦ {typeLabel(eff.type ?? doc.classification, lang)}</span>
        <button className={`star ${doc.favorite ? 'on' : ''}`} title={t.fav} aria-label={t.fav} aria-pressed={doc.favorite}
          onClick={(e) => { e.stopPropagation(); onFav(doc); }}
          onKeyDown={(e) => e.stopPropagation()}>{doc.favorite ? '★' : '☆'}</button>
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
  const [wizard, setWizard] = useState(false);
  const [busy, setBusy] = useState(false);
  // Set by the launcher when this exe was launched while another
  // instance (possibly an older version) is already running.
  const [runNotice, setRunNotice] = useState<{ running: string; launched: string } | null>(() => {
    try {
      const p = new URLSearchParams(window.location.search);
      if (p.get('notice') !== 'already-running') return null;
      return { running: p.get('running') ?? '', launched: p.get('launched') ?? '' };
    } catch { return null; }
  });
  const t = T[lang];
  const toastTimer = useRef<number>(0);
  const searchTimer = useRef<number>(0);

  const say = useCallback((msg: string) => {
    setToast(msg);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(''), 3200);
  }, []);

  const shutdownApp = useCallback(async () => {
    if (!window.confirm(T[lang].shutdownConfirm)) return;
    try { await post('/api/v1/system/shutdown'); say('✨'); setRunNotice(null); }
    catch (e: any) { setError(friendlyError(e, lang)); }
  }, [lang, say]);

  const refresh = useCallback(async () => {
    try {
      const [d, s, fr] = await Promise.all([api('/api/v1/dashboard'), api('/api/v1/settings'),
        api('/api/v1/first-run').catch(() => ({ needed: false }))]);
      if (fr.needed) setWizard(true);
      setDash(d); setLibraries(d.libraries);
      if (s.language === 'en' || s.language === 'fa') setLang(s.language);
      if (s.theme === 'light' || s.theme === 'night') setTheme(s.theme);
    } catch (e: any) { setError(friendlyError(e, lang)); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);
  useEffect(() => {
    if (runNotice) window.history.replaceState(null, '', window.location.pathname);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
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

  const searchSeq = useRef(0);
  const doSearch = useCallback(async (q: string, f: Record<string, string>, override?: string) => {
    const seq = ++searchSeq.current;
    setBusy(true);
    try {
      const clean: Record<string, any> = Object.fromEntries(Object.entries(f).filter(([, v]) => v));
      for (const k of ['tasks', 'intents', 'platforms', 'tools', 'tags'])
        if (clean[k]) clean[k] = [clean[k]];
      const r = await post('/api/v1/search',
        { query: q, filters: clean, limit: 60, intent: override || null });
      if (seq !== searchSeq.current) return; // stale response, newer search won
      setResults(r.results); setIntent(r.intent);
      setIntentDetail(r.intent_detail); setGroups(r.groups);
    } catch (e: any) { if (seq === searchSeq.current) setError(friendlyError(e, lang)); }
    finally { if (seq === searchSeq.current) setBusy(false); }
  }, []);

  const onQuery = (q: string) => {
    setQuery(q);
    window.clearTimeout(searchTimer.current);
    searchTimer.current = window.setTimeout(async () => {
      doSearch(q, filters, intentOverride || undefined);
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
      post(`/api/v1/documents/${doc.id}/view`).then(() => refresh()).catch(() => undefined);
    } catch (e: any) { setError(friendlyError(e, lang)); }
  };

  const toggleFav = async (doc: Doc) => {
    try {
      const r = await post(`/api/v1/documents/${doc.id}/favorite`);
      const flip = (list: Doc[]) => list.map((d) => d.id === doc.id ? { ...d, favorite: r.favorite } : d);
      setResults(flip); setDocs(flip);
      if (current?.id === doc.id) setCurrent({ ...current, favorite: r.favorite });
      refresh();
    } catch (e: any) { setError(friendlyError(e, lang)); }
  };

  const goto = async (p: Page) => {
    setPage(p); setError('');
    try {
      if (p === 'documents') setDocs((await api('/api/v1/documents?limit=120')).documents);
      if (p === 'inbox') setInbox((await api('/api/v1/inbox?limit=120')).documents);
      if (p === 'health') setHealth(await api('/api/v1/health-report'));
      if (p === 'search') doSearch(query, filters, intentOverride || undefined);
      if (p === 'dashboard') refresh();
    } catch (e: any) { setError(friendlyError(e, lang)); }
  };

  const [adding, setAdding] = useState(false);
  const handleFiles = async (files: File[]) => {
    if (!files.length) { say(t.noFiles); return; }
    setAdding(true); setError('');
    try {
      const r = await uploadFiles(files);
      const c = r.counts ?? { imported: 0, duplicates: 0, rejected: 0 };
      const parts = [`${c.imported.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')} ${t.addedFiles}`];
      if (c.duplicates) parts.push(`${c.duplicates} ${t.dupFiles}`);
      if (c.rejected) parts.push(`${c.rejected} ${t.rejectedFiles}`);
      say(parts.join(' · '));
      await refresh();
      if (page === 'documents') setDocs((await api('/api/v1/documents?limit=120')).documents);
      if (page === 'inbox') setInbox((await api('/api/v1/inbox?limit=120')).documents);
    } catch (e: any) { setError(friendlyError(e, lang)); }
    finally { setAdding(false); }
  };

  const stats = dash?.stats ?? { documents: 0, inbox: 0, duplicates: 0, libraries: 0, trashed: 0, archived: 0 };
  const navItems: [Page, string, string, number?][] = [
    ['dashboard', 'home', t.dashboard], ['search', 'search', t.search],
    ['documents', 'docs', t.documents, stats.documents], ['browse', 'shelves', classifyStrings(lang).browse],
    ['inbox', 'inbox', t.inbox, stats.inbox],
    ['health', 'health', t.health], ['backups', 'shield', releaseStrings(lang).backups],
    ['trash', 'trash', strings(lang).trash, stats.trashed],
    ['settings', 'settings', t.settings],
  ];
  const filterValues = useMemo(() => {
    const collect = (key: string) => Array.from(new Set(
      [...results, ...docs].map((d) => d.effective?.[key]).filter(Boolean))) as string[];
    const collectList = (key: string) => Array.from(new Set(
      [...results, ...docs].flatMap((d) => d.effective?.[key] ?? []))) as string[];
    const out: Record<string, string[]> = { type: collect('type'), domain: collect('domain'),
      status: collect('status'), purpose: collect('purpose'), tasks: collectList('tasks'),
      intents: collectList('intents'), platforms: collectList('platforms'),
      tools: collectList('tools') };
    // Keep the active filter value in its dropdown even when the
    // current result set no longer contains it (audit v1.0.5).
    for (const k of Object.keys(out))
      if (filters[k] && !out[k].includes(filters[k])) out[k] = [filters[k], ...out[k]];
    return out as typeof out & Record<'type'|'domain'|'status'|'purpose'|'tasks'|'intents'|'platforms'|'tools', string[]>;
  }, [results, docs, filters]);

  return (
    <>
      <canvas id="dust" ref={canvasRef}></canvas>
      <div className="glow a"></div><div className="glow b"></div>
      <div className="app">
        <aside className="side">
          <div className="brand">
            <div className="crest"><Icon name="book" size={26} /></div>
            <div><h1>{t.app}</h1><small>{t.sub}</small></div>
          </div>
          <nav>
            {navItems.map(([p, ic, label, badge]) => (
              <button key={p} className={page === p || (page === 'document' && p === 'documents') ? 'on' : ''}
                onClick={() => goto(p)}>
                <span className="ic"><Icon name={ic} /></span><span className="nav-label">{label}</span>
                {badge !== undefined && <span className="badge">{badge.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')}</span>}
              </button>
            ))}
          </nav>
          <TodayShelf t={t} lang={lang} shelf={dash?.today_shelf}
            onOpen={openDoc} onFiles={handleFiles} onMore={() => goto('documents')} />
        </aside>

        <main>
          <div className="topbar">
            <button className="chip" onClick={() => {
              const next = theme === 'night' ? 'light' : 'night';
              setTheme(next); put('/api/v1/settings', { values: { theme: next } }).catch((e: any) => setError(friendlyError(e, lang)));
            }}><Icon name={theme === 'night' ? 'sun' : 'moon'} size={16} />{theme === 'night' ? t.light : t.night}</button>
            <button className="chip" onClick={() => {
              const next = lang === 'fa' ? 'en' : 'fa';
              setLang(next); put('/api/v1/settings', { values: { language: next } }).catch((e: any) => setError(friendlyError(e, next)));
            }}>{lang === 'fa' ? 'English' : 'فارسی'}</button>
            <button className="chip" onClick={() => setCreateOpen(true)}><Icon name="plus" size={16} />{strings(lang).create}</button>
            <button className="chip" onClick={() => setPalette(true)}><Icon name="search" size={16} />{t.palette} <span className="kbd">Ctrl K</span></button>
            <button className="chip" title={t.shutdownGuide} onClick={shutdownApp}><Icon name="x" size={16} />{t.shutdown}</button>
          </div>
          {!hasToken() && (
            <div className="notice" role="alert">
              {lang === 'fa'
                ? 'این تب به برنامه وصل نیست. برای ورود امن، فایل PersonalMarkdownLibrary.exe را دوباره اجرا کن تا داشبورد خودش باز شود؛ آدرس را دستی تایپ نکن.'
                : 'This tab is not connected to the app. Run PersonalMarkdownLibrary.exe again so the dashboard opens itself; do not type the address manually.'}
            </div>)}
          {error && <div className="err" role="alert">{error}</div>}
          {runNotice && (
            <div className="notice" role="status">
              <span>{runNotice.running && runNotice.launched && runNotice.running !== runNotice.launched
                ? t.alreadyRunningOld.replaceAll('{running}', runNotice.running).replaceAll('{launched}', runNotice.launched)
                : t.alreadyRunning}</span>
              {runNotice.running && runNotice.launched && runNotice.running !== runNotice.launched && (
                <button className="btn ghost" onClick={shutdownApp}>{t.shutdown}</button>)}
              <button className="chip" onClick={() => setRunNotice(null)}>{t.dismiss}</button>
            </div>)}


          {page === 'dashboard' && (
            <div className="page">
              <section className="hero">
                <div className="kicker">✦ &nbsp;{t.kicker}&nbsp; ✦</div>
                <h2>{t.hero}</h2><p>{t.heroSub}</p>
                <div className="searchwrap">
                  <div className="search">
                    <span className="mag"><Icon name="search" size={20} /></span>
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
                <AddCard t={t} lang={lang} adding={adding} onFiles={handleFiles} />
              </section>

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
            </div>
          )}

          {page === 'search' && (
            <div className="page">
              <div className="searchwrap" style={{ marginTop: 18 }}>
                <div className="search">
                  <span className="mag"><Icon name="search" size={20} /></span>
                  <input autoFocus value={query} placeholder={t.placeholder}
                    onChange={(e) => onQuery(e.target.value)} />
                </div>
                <div className="intent">{t.intent}: <b>{t.intents[intent] ?? intent}</b> — {results.length} {t.found}
                  {busy && <span className="spin"> ✦</span>}
                  {intentDetail && Object.values(intentDetail.entities ?? {}).flat().length > 0 && (
                    <> · {classifyStrings(lang).entities}: {Object.values(intentDetail.entities).flat().join('، ')}</>)}
                </div>
              </div>
              <div className="filters">
                <Dropdown ariaLabel={classifyStrings(lang).intentOverride}
                  value={intentOverride}
                  placeholder={`${classifyStrings(lang).intentOverride}: ${classifyStrings(lang).auto}`}
                  options={[{ value: '', label: `${classifyStrings(lang).intentOverride}: ${classifyStrings(lang).auto}` },
                    ...Object.entries(t.intents).map(([k, v]) => ({ value: k, label: v }))]}
                  onChange={(v) => { setIntentOverride(v); doSearch(query, filters, v); }} />
                {(['type', 'domain', 'status', 'purpose', 'tasks', 'intents', 'platforms', 'tools'] as const).map((key) => {
                  const lbl = (classifyStrings(lang) as any)[key === 'tasks' ? 'task' : key === 'intents' ? 'intent' : key] ?? (t as any)[key];
                  return (
                    <Dropdown key={key} ariaLabel={lbl} value={filters[key] ?? ''}
                      placeholder={`${lbl}: ${t.all}`}
                      options={[{ value: '', label: `${lbl}: ${t.all}` },
                        ...filterValues[key].map((v) => ({ value: v, label: valueLabel(v, lang) }))]}
                      onChange={(v) => {
                        const f = { ...filters, [key]: v }; setFilters(f); doSearch(query, f, intentOverride || undefined);
                      }} />
                  );
                })}
                <Dropdown ariaLabel={t.lang} value={filters.language ?? ''}
                  placeholder={`${t.lang}: ${t.all}`}
                  options={[{ value: '', label: `${t.lang}: ${t.all}` },
                    { value: 'fa', label: 'فارسی' }, { value: 'en', label: 'English' },
                    { value: 'mixed', label: 'Mixed' }]}
                  onChange={(v) => {
                    const f = { ...filters, language: v }; setFilters(f); doSearch(query, f, intentOverride || undefined);
                  }} />
                <Dropdown ariaLabel={t.settings} value={filters.library_id ?? ''}
                  placeholder={`${t.settings}: ${t.all}`}
                  options={[{ value: '', label: `${t.settings}: ${t.all}` },
                    ...libraries.map((l) => ({ value: l.id, label: l.name }))]}
                  onChange={(v) => {
                    const f = { ...filters, library_id: v }; setFilters(f); doSearch(query, f, intentOverride || undefined);
                  }} />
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
              <AddCard t={t} lang={lang} adding={adding} onFiles={handleFiles} compact />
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
              onDone={async () => { try { setInbox((await api('/api/v1/inbox?limit=120')).documents); refresh(); } catch (e: any) { setError(friendlyError(e, lang)); } }}
              say={say} setError={setError} />
          )}

          {page === 'health' && health && (
            <div className="page">
              <div className="sec"><span className="orn">✦</span><h3>{t.health}</h3><div className="rule"></div></div>
              <p className="page-guide">{t.healthGuide}</p>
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
              <HealthSection title={lang === 'fa' ? 'گزارش عملیات' : 'Audit log'} empty={t.none}
                items={(health.audit_log ?? []).map((a: any) => ({
                  title: `${a.action} — ${a.result}`, sub: `${a.created_at} ${JSON.stringify(a.detail)}`,
                }))} />
              <div className="panel">{lang === 'fa' ? 'سلامت پایگاه داده:' : 'SQLite integrity:'} <b>{health.db_integrity}</b></div>
            </div>
          )}

          {page === 'settings' && (
            <SettingsPage t={t} lang={lang} libraries={libraries} refresh={refresh} say={say} setError={setError} onResumeWizard={() => setWizard(true)} />
          )}

          {page === 'document' && current && content && (
            <DocumentPage key={current.id} doc={current} content={content} t={t} lang={lang} query={query}
              libraries={libraries}
              onBack={() => goto('documents')} onOpen={openDoc} onFav={toggleFav} say={say} setError={setError}
              onEdit={(d: Doc) => { setEditorDocId(d.id); setPage('editor'); }}
              onChanged={async () => { refresh(); if (current) openDoc(current); }}
              onGone={() => { refresh(); goto('documents'); }} />
          )}

          {page === 'editor' && editorDocId && (
            <Suspense fallback={<div className="empty" style={{ display: 'block' }}>✦</div>}>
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
            <div className="row" tabIndex={0} role="button" onClick={() => { setPalette(false); goto('search'); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); goto('search'); } }}><Icon name="search" size={16} /> {t.search}</div>
            <div className="row" tabIndex={0} role="button" onClick={() => { setPalette(false); goto('inbox'); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); goto('inbox'); } }}><Icon name="inbox" size={16} /> {t.inbox} ({stats.inbox})</div>
            <div className="row" tabIndex={0} role="button" onClick={() => { setPalette(false); goto('health'); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); goto('health'); } }}><Icon name="health" size={16} /> {t.health}</div>
            <div className="row" tabIndex={0} role="button" onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); (e.currentTarget as HTMLElement).click(); } }} onClick={async () => {
              setPalette(false); say(t.loading);
              try { await post('/api/v1/indexing/rebuild'); say('✨'); refresh(); }
              catch (e: any) { setError(friendlyError(e, lang)); }
            }}><Icon name="refresh" size={16} /> {t.rebuild}</div>
            {results.slice(0, 5).map((d) => (
              <div className="row" tabIndex={0} role="button" key={d.id} onClick={() => { setPalette(false); openDoc(d); }} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPalette(false); openDoc(d); } }}><Icon name="book" size={16} /> {d.title}</div>))}
          </div>
        </div>
      )}
      <div className={`toast ${toast ? 'show' : ''}`} role="status" aria-live="polite">{toast}</div>
    </>
  );
}

const SPINE_BY_TYPE: Record<string, number> = {
  guide: 64, tutorial: 60, reference: 68, standard: 70, prompt: 52,
  playbook: 62, research: 66, template: 50, checklist: 54, inbox: 48,
};
// Spine colour encodes document type (informative, deterministic).
const SPINE_COLOR_BY_TYPE: Record<string, string> = {
  guide: '#2e6b57', tutorial: '#3d7a5c', reference: '#27355c', standard: '#4a2c5a',
  prompt: '#6e2434', playbook: '#7a5514', research: '#274b57', template: '#8a3b2e',
  checklist: '#3d4a1f', inbox: '#5a5148', classified: '#2e6b57',
};
function TodayShelf({ t, lang, shelf, onOpen, onFiles, onMore }: any) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [caption, setCaption] = useState('');
  const items: Doc[] = shelf?.items ?? [];
  const reasonText = (d: any) =>
    (d.shelf_reasons ?? []).map((r: string) => t.shelfReasons[r] ?? r).join(' · ');
  return (
    <div className="shelf" aria-label={t.shelfTitle}>
      <div className="shelf-head"><b>{t.shelfTitle}</b>
        {shelf?.total > 0 && <span className="badge">{shelf.total.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')}</span>}
      </div>
      <p className="shelf-sub">{t.shelfSub}</p>
      {items.length === 0 ? (
        <>
          <p className="shelf-empty">{t.shelfEmpty}</p>
          <button className="btn shelf-add" onClick={() => inputRef.current?.click()}>
            ＋ {t.pickFile}</button>
          <input ref={inputRef} type="file" accept=".md,.markdown,.mdx" multiple hidden
            onChange={(e) => { if (e.target.files) onFiles(Array.from(e.target.files)); e.target.value = ''; }} />
        </>
      ) : (
        <>
          <div className="spines">
            {items.map((d: any, i: number) => {
              const key = d.effective?.type ?? d.classification;
              const h = SPINE_BY_TYPE[key] ?? 56;
              const color = SPINE_COLOR_BY_TYPE[key]
                ?? SPINE_COLORS[[...key].reduce((a: number, c: string) => a + c.charCodeAt(0), 0)
                  % SPINE_COLORS.length];
              return (
                <button key={d.id} className="spine-book" title={`${d.title} — ${reasonText(d)}`}
                  aria-label={`${d.title} — ${reasonText(d)}`}
                  style={{ height: `${h}px`, background: `linear-gradient(180deg,${color},#170d05)` }}
                  onMouseEnter={() => setCaption(`${d.title} · ${reasonText(d)}`)}
                  onFocus={() => setCaption(`${d.title} · ${reasonText(d)}`)}
                  onMouseLeave={() => setCaption('')} onBlur={() => setCaption('')}
                  onClick={() => onOpen(d)} />
              );
            })}
            {shelf?.overflow > 0 && (
              <button className="spine-more" onClick={onMore}
                aria-label={`+${shelf.overflow} ${t.shelfMore}`}
                title={`+${shelf.overflow} ${t.shelfMore}`}>
                +{shelf.overflow.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US')}
              </button>)}
          </div>
          <div className="plank"></div>
          <p className="shelf-caption" aria-live="polite">{caption}</p>
        </>
      )}
    </div>
  );
}

function AddCard({ t, adding, onFiles, compact }: any) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const pick = () => { if (!adding) inputRef.current?.click(); };
  return (
    <section className={`addcard ${over ? 'over' : ''} ${compact ? 'compact' : ''}`}
      role="button" tabIndex={0} aria-label={t.dropT} aria-busy={adding}
      onClick={pick}
      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } }}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); onFiles(Array.from(e.dataTransfer.files)); }}>
      <span className="addcard-ic" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 16V5m0 0-4 4m4-4 4 4" /><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
        </svg>
      </span>
      <span className="addcard-text">
        <b>{adding ? t.adding : t.dropT}</b>
        <small>{t.dropS}</small>
      </span>
      <button type="button" className="btn addcard-btn" disabled={adding}
        onClick={(e) => { e.stopPropagation(); pick(); }}>
        {adding ? t.adding : `＋ ${t.pickFile}`}
      </button>
      <input ref={inputRef} type="file" accept=".md,.markdown,.mdx" multiple hidden
        onChange={(e) => { if (e.target.files) onFiles(Array.from(e.target.files)); e.target.value = ''; }} />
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
          {it.doc && onOpen && <button className="chip" aria-label={it.title} onClick={() => onOpen(it.doc)}><Icon name="book" size={16} /></button>}
        </div>))}
    </div>
  );
}

function InboxPage({ docs, t, lang, onOpen, onDone, say, setError }: any) {
  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3>{t.inbox} ({docs.length})</h3><div className="rule"></div></div>
      <p className="page-guide">{t.inboxGuide}</p>
      {docs.length === 0 && <div className="empty" style={{ display: 'block' }}>{t.none}</div>}
      {docs.map((d: Doc) => (
        <div className="panel" key={d.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow"><b>{d.title}</b><div className="sub">{d.abs_path}</div></div>
            <button className="chip" aria-label={d.title} onClick={() => onOpen(d)}><Icon name="book" size={16} /></button>
          </div>
          <div style={{ marginTop: 16 }}>
            <ClassifyForm doc={d} lang={lang} say={say} setError={setError} onDone={onDone} />
          </div>
          <SuggestionChips doc={d} lang={lang} say={say} setError={setError} onDone={onDone} />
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
        <p className="panel-sub">{t.registerGuide}</p>
        <p className="panel-sub">{t.pickFirst}</p>
        <button className="btn" onClick={async () => {
          try {
            const picked = await post('/api/v1/libraries/pick-folder');
            if (!picked.path) return;
            const r = await post('/api/v1/libraries', { path: picked.path });
            say(`${r.scan.indexed} ${t.registeredDocs}`); refresh();
          } catch (e: any) { setError(friendlyError(e, lang)); }
        }}><Icon name="folder" size={17} />{t.nativePick}</button>
        <div className="form-sep"><span>{t.manualPath}</span></div>
        <label className="fl">{t.libPath}</label>
        <div className="path-row">
          <input type="text" value={path} dir="ltr" placeholder="D:\Documents\Notes"
            onChange={(e) => setPath(e.target.value)} />
          <BrowseButton lang={lang} onPick={setPath} setError={setError} />
        </div>
        <label className="fl">{t.libName}</label>
        <input type="text" value={name} onChange={(e) => setName(e.target.value)} />
        <div className="form-actions">
          <button className="btn ghost" disabled={!path.trim()} onClick={async () => {
            try {
              const r = await post('/api/v1/libraries',
                { path: path.trim(), name: name.trim() || null });
              say(`${r.scan.indexed} ${t.registeredDocs}`);
              setPath(''); setName(''); refresh();
            } catch (e: any) { setError(friendlyError(e, lang)); }
          }}>{t.addLib}</button>
        </div>
      </div>
      {libraries.map((l: Library) => (
        <div className="panel" key={l.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow"><b>{l.name}</b> ({l.document_count})
              <div className="sub">{l.root_path}</div></div>
            <button className="chip" onClick={async () => {
              try { const r = await post(`/api/v1/libraries/${l.id}/scan`); say(`${r.indexed} ${t.registeredDocs}`); refresh(); }
              catch (e: any) { setError(friendlyError(e, lang)); }
            }}>{t.scan}</button>
            <button className="chip" onClick={async () => {
              try { await del(`/api/v1/libraries/${l.id}`); refresh(); }
              catch (e: any) { setError(friendlyError(e, lang)); }
            }}>{t.removeLib}</button>
          </div>
        </div>
      ))}
      <div className="panel">
        <button className="btn ghost" onClick={async () => {
          try { await post('/api/v1/first-run/reset'); onResumeWizard(); }
          catch (e: any) { setError(friendlyError(e, lang)); }
        }}><Icon name="refresh" size={16} />{releaseStrings(lang).resumeWizard}</button>
      </div>
      <div className="panel">
        <h3>{injectStrings(lang).title}</h3>
        <ExtensionActivate lang={lang} say={say} setError={setError} />
      </div>
      <DiagnosticsPanel lang={lang} say={say} setError={setError} />
      <TaxonomyManager lang={lang} say={say} setError={setError} />
      <SynonymsManager lang={lang} say={say} setError={setError} />
      <div className="panel">
        <p className="page-guide">{t.shutdownGuide}</p>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <button className="btn ghost" onClick={async () => {
            try { await post('/api/v1/indexing/rebuild'); say('✨'); refresh(); }
            catch (e: any) { setError(friendlyError(e, lang)); }
          }}>{t.rebuild}</button>
          <button className="btn ghost" onClick={async () => {
            if (!window.confirm(t.shutdownConfirm)) return;
            try { await post('/api/v1/system/shutdown'); say('✨'); }
            catch (e: any) { setError(friendlyError(e, lang)); }
          }}><Icon name="x" size={16} />{t.shutdown}</button>
        </div>
      </div>
    </div>
  );
}

function DocumentPage({ doc, content, t, lang, query, libraries, onBack, onOpen, onFav, say, setError, onEdit, onChanged, onGone }: any) {
  const ms = strings(lang);
  const [moveOpen, setMoveOpen] = useState(false);
  const [injectOpen, setInjectOpen] = useState(false);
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
          catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{t.openExt}</button>
        <button className="chip" onClick={async () => {
          try { await post(`/api/v1/documents/${doc.id}/open-external`, { action: 'reveal' }); }
          catch (e: any) { setError(friendlyError(e, lang)); }
        }}>{t.reveal}</button>
        <button className={`star ${doc.favorite ? 'on' : ''}`} title={t.fav} aria-label={t.fav} aria-pressed={doc.favorite}
          onClick={() => onFav(doc)}>{doc.favorite ? '★' : '☆'}</button>
        <button className="btn" onClick={() => onEdit(doc)}>{ms.edit}</button>
        <button className="btn" onClick={() => setInjectOpen(!injectOpen)}>
          <Icon name="spark" size={16} />{injectStrings(lang).title}</button>
        <button className="chip" onClick={() => setMoveOpen(true)}><Icon name="move" size={15} />{ms.move}</button>
        <button className="chip" onClick={() => setFmOpen(true)}><Icon name="tag" size={15} />{ms.frontmatter}</button>
        <button className="chip" onClick={() => setHistoryOpen(!historyOpen)}><Icon name="clock" size={15} />{ms.history}</button>
        {doc.status === 'archived' ? (
          <button className="chip" onClick={async () => {
            try { await post(`/api/v1/documents/${doc.id}/unarchive`); say('✨'); onChanged(); }
            catch (e: any) { setError(friendlyError(e, lang)); }
          }}><Icon name="archive" size={15} />{ms.unarchive}</button>
        ) : (
          <button className="chip" onClick={async () => {
            try { await post(`/api/v1/documents/${doc.id}/archive`); say('✨'); onGone(); }
            catch (e: any) { setError(friendlyError(e, lang)); }
          }}><Icon name="archive" size={15} />{ms.archive}</button>
        )}
        <button className="chip" onClick={async () => {
          try { await post(`/api/v1/documents/${doc.id}/trash`); say('✨'); onGone(); }
          catch (e: any) { setError(friendlyError(e, lang)); }
        }}><Icon name="trash" size={15} />{ms.toTrash}</button>
      </div>
      {injectOpen && (
        <InjectPanel doc={doc} markdown={content.markdown ?? ''} lang={lang}
          say={say} setError={setError} />)}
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
        <div style={{ marginTop: 16 }}>
          <ClassifyForm doc={doc} lang={lang} say={say} setError={setError} onDone={onChanged} />
        </div>
        <SuggestionChips doc={doc} lang={lang} say={say} setError={setError} onDone={onChanged} />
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
          } catch (err: any) { setError(friendlyError(err, lang)); }
        }}
        dangerouslySetInnerHTML={{ __html: assetUrl(content.html) }} />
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
