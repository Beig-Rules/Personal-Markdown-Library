import { useCallback, useEffect, useRef, useState } from 'react';
import { api, post, put, uploadFiles, Library } from './api';

export type Lang = 'fa' | 'en';

const S = {
  fa: {
    backups: 'بکاپ و بازیابی', createBackup: 'ساخت بکاپ', includeDocs: 'شامل کپی همه‌ی سندها',
    estimate: 'حجم تقریبی', docs: 'سند', verify: 'بررسی هش', verified: 'هش‌ها سالم‌اند ✨',
    corrupt: 'خرابی پیدا شد', delete: 'حذف بکاپ', confirmDelete: 'مطمئنم؛ حذف شود',
    restore: 'بازیابی', preview: 'پیش‌نمایش بازیابی', manual: 'دستی', scheduled: 'زمان‌بندی‌شده',
    safety: 'ایمنی قبل از بازیابی', withDocs: 'با سندها', stateOnly: 'فقط وضعیت برنامه',
    schedule: 'بکاپ زمان‌بندی‌شده (تا وقتی برنامه باز است)', interval: 'هر چند ساعت',
    retention: 'نگه‌داری چند بکاپ زمان‌بندی‌شده', destination: 'پوشه‌ی مقصد بکاپ',
    saveSettings: 'ذخیره‌ی تنظیمات بکاپ', lastScheduled: 'آخرین بکاپ زمان‌بندی‌شده',
    restoreState: 'بازیابی وضعیت برنامه (طبقه‌بندی، تنظیمات، رجیستری)',
    restoreDocs: 'بازیابی سندها روی دیسک', policy: 'اگر فایل روی دیسک فرق داشت',
    skip: 'رد کن (دست نزن)', overwrite: 'بازنویسی کن (انتخاب صریح من)',
    copy: 'به‌صورت کپی جدا برگردان', identical: 'یکسان', conflict: 'متفاوت',
    missingDisk: 'روی دیسک نیست', applyRestore: 'انجام بازیابی', cancel: 'انصراف',
    safetyNote: 'قبل از بازیابی وضعیت، از وضعیت فعلی یک بکاپ ایمنی خودکار گرفته می‌شود.',
    none: 'هنوز بکاپی نیست', diagnostics: 'عیب‌یابی', version: 'نسخه',
    dbIntegrity: 'سلامت دیتابیس', indexOk: 'یکپارچگی ایندکس', ok: 'سالم ✨', bad: 'مشکل دارد',
    recentErrors: 'خطاهای اخیر', exportDiag: 'خروجی عیب‌یابی (بدون راز و مسیر شخصی)',
    autostart: 'اجرا هنگام ورود به ویندوز', autostartOff: 'این گزینه فقط روی ویندوز است',
    welcome: 'به تالار کتابخانه خوش آمدی 🏰', welcomeSub: 'چند قدم کوتاه تا کتابخانه‌ات روشن شود؛ هر وقت خواستی می‌توانی رد کنی و بعداً از تنظیمات ادامه بدهی.',
    stepLang: 'زبان و تم', stepFolder: 'اولین پوشه یا فایل‌ها', stepBackup: 'بکاپ خودکار',
    next: 'ادامه', back: 'بازگشت', skipWizard: 'فعلاً رد کن', finish: 'پایان و ورود به تالار ✨',
    night: 'تالار شب', light: 'تالار روشن', folderPath: 'مسیر کامل پوشه‌ی اسناد',
    nativePick: 'انتخاب با پنجره‌ی ویندوز', managed: 'نام پوشه‌ی مدیریت‌شده برای بارگذاری‌ها',
    register: 'ثبت پوشه', registered: 'ثبت شد ✨', importFiles: 'یا فایل مارک‌داون بارگذاری کن',
    backupOptIn: 'بکاپ زمان‌بندی‌شده فعال شود', resumeWizard: 'ادامه‌ی راه‌اندازی اولیه',
    noTelemetry: 'هیچ داده‌ای به بیرون فرستاده نمی‌شود؛ عیب‌یابی کاملاً محلی است.',
  },
  en: {
    backups: 'Backup & Restore', createBackup: 'Create backup', includeDocs: 'Include a copy of all documents',
    estimate: 'Estimated size', docs: 'documents', verify: 'Verify hashes', verified: 'Hashes are healthy ✨',
    corrupt: 'Corruption found', delete: 'Delete backup', confirmDelete: 'Yes, delete it',
    restore: 'Restore', preview: 'Restore preview', manual: 'Manual', scheduled: 'Scheduled',
    safety: 'Pre-restore safety', withDocs: 'with documents', stateOnly: 'app state only',
    schedule: 'Scheduled backups (while the app runs)', interval: 'Every N hours',
    retention: 'Keep N scheduled backups', destination: 'Backup destination folder',
    saveSettings: 'Save backup settings', lastScheduled: 'Last scheduled backup',
    restoreState: 'Restore app state (classification, settings, registry)',
    restoreDocs: 'Restore documents to disk', policy: 'If a file on disk differs',
    skip: 'Skip it (do not touch)', overwrite: 'Overwrite (my explicit choice)',
    copy: 'Restore as a separate copy', identical: 'identical', conflict: 'different',
    missingDisk: 'missing on disk', applyRestore: 'Restore now', cancel: 'Cancel',
    safetyNote: 'A safety snapshot of the current state is taken automatically before restoring app state.',
    none: 'No backups yet', diagnostics: 'Diagnostics', version: 'Version',
    dbIntegrity: 'Database integrity', indexOk: 'Index consistency', ok: 'healthy ✨', bad: 'has problems',
    recentErrors: 'Recent errors', exportDiag: 'Export diagnostics (secrets/paths scrubbed)',
    autostart: 'Start when I sign in to Windows', autostartOff: 'This toggle is Windows-only',
    welcome: 'Welcome to the library hall 🏰', welcomeSub: 'A few short steps to light your library; skip any time and resume later from Settings.',
    stepLang: 'Language & theme', stepFolder: 'First folder or files', stepBackup: 'Automatic backup',
    next: 'Continue', back: 'Back', skipWizard: 'Skip for now', finish: 'Finish and enter the hall ✨',
    night: 'Night hall', light: 'Light hall', folderPath: 'Full path of your documents folder',
    nativePick: 'Pick with Windows dialog', managed: 'Managed folder name for uploads',
    register: 'Register folder', registered: 'Registered ✨', importFiles: 'Or upload Markdown files',
    backupOptIn: 'Enable scheduled backups', resumeWizard: 'Resume first-run setup',
    noTelemetry: 'Nothing is sent anywhere; diagnostics are fully local.',
  },
} as const;

export const releaseStrings = (lang: Lang) => S[lang];

export function formatBytes(n: number, lang: Lang): string {
  const units = ['B', 'KB', 'MB', 'GB'];
  let v = n, i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return `${v.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US', { maximumFractionDigits: 1 })} ${units[i]}`;
}

export function BackupPage({ lang, say, setError, refresh }: any) {
  const t = S[lang as Lang];
  const [backups, setBackups] = useState<any[]>([]);
  const [cfg, setCfg] = useState<any>(null);
  const [includeDocs, setIncludeDocs] = useState(false);
  const [estimate, setEstimate] = useState<any>(null);
  const [preview, setPreview] = useState<any>(null);
  const [restoreState, setRestoreState] = useState(true);
  const [restoreDocs, setRestoreDocs] = useState(false);
  const [policy, setPolicy] = useState('skip');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const r = await api('/api/v1/backups');
      setBackups(r.backups); setCfg(r.settings);
      setEstimate(await api(`/api/v1/backups/estimate?include_documents=${includeDocs}`));
    } catch (e: any) { setError(e.message); }
  }, [includeDocs, setError]);
  useEffect(() => { load(); }, [load]);

  const kindLabel = (k: string) =>
    k === 'scheduled' ? t.scheduled : k === 'safety' ? t.safety : t.manual;

  return (
    <div className="page">
      <div className="sec"><span className="orn">✦</span><h3>🛡️ {t.backups}</h3><div className="rule"></div></div>
      <div className="panel">
        <label className="checkline">
          <input type="checkbox" checked={includeDocs}
            onChange={(e) => setIncludeDocs(e.target.checked)} /> {t.includeDocs}
        </label>
        {estimate && <p style={{ color: 'var(--muted)' }}>{t.estimate}: {formatBytes(estimate.total_bytes, lang)}
          {includeDocs && <> · {estimate.document_count} {t.docs}</>}</p>}
        <button className="btn" onClick={async () => {
          try {
            const r = await post('/api/v1/backups', { include_documents: includeDocs });
            say(r.verification.ok ? t.verified : t.corrupt); load();
          } catch (e: any) { setError(e.detail?.error ?? e.message); }
        }}>🛡️ {t.createBackup}</button>
      </div>

      {cfg && (
        <div className="panel">
          <h3>⏰ {t.schedule}</h3>
          <label className="checkline">
            <input type="checkbox" checked={cfg.schedule_enabled}
              onChange={(e) => setCfg({ ...cfg, schedule_enabled: e.target.checked })} /> {t.schedule}
          </label>
          <div className="formgrid">
            <div><label className="fl">{t.interval}</label>
              <input type="text" dir="ltr" value={cfg.interval_hours}
                onChange={(e) => setCfg({ ...cfg, interval_hours: e.target.value })} /></div>
            <div><label className="fl">{t.retention}</label>
              <input type="text" dir="ltr" value={cfg.retention}
                onChange={(e) => setCfg({ ...cfg, retention: e.target.value })} /></div>
          </div>
          <label className="checkline">
            <input type="checkbox" checked={cfg.include_documents}
              onChange={(e) => setCfg({ ...cfg, include_documents: e.target.checked })} /> {t.includeDocs}
          </label>
          <label className="fl">{t.destination}</label>
          <input type="text" dir="ltr" value={cfg.destination}
            onChange={(e) => setCfg({ ...cfg, destination: e.target.value })} />
          {cfg.last_scheduled_at && <p style={{ color: 'var(--muted)' }}>
            {t.lastScheduled}: {cfg.last_scheduled_at}</p>}
          <button className="btn ghost" style={{ marginTop: 14 }} onClick={async () => {
            try {
              const r = await put('/api/v1/backups/settings', {
                destination: cfg.destination,
                schedule_enabled: cfg.schedule_enabled,
                interval_hours: Number(cfg.interval_hours),
                retention: Number(cfg.retention),
                include_documents: cfg.include_documents,
              });
              setCfg(r); say('✨'); load();
            } catch (e: any) { setError(e.detail?.error ?? e.message); }
          }}>{t.saveSettings}</button>
        </div>
      )}

      {backups.length === 0 && <div className="empty" style={{ display: 'block' }}>{t.none}</div>}
      {backups.map((b) => (
        <div className="panel" key={b.id}>
          <div className="rowline" style={{ border: 0 }}>
            <div className="grow">
              <b>{kindLabel(b.kind)}</b> · {b.include_documents ? t.withDocs : t.stateOnly}
              <div className="sub">{b.created_at} · {formatBytes(b.total_bytes, lang)} · {b.document_count} {t.docs}</div>
            </div>
            <button className="chip" onClick={async () => {
              try {
                const r = await post(`/api/v1/backups/${b.id}/verify`);
                say(r.ok ? t.verified : `${t.corrupt}: ${[...r.corrupt, ...r.missing].join(', ')}`);
              } catch (e: any) { setError(e.message); }
            }}>{t.verify}</button>
            <button className="chip" onClick={async () => {
              try { setPreview(await post(`/api/v1/backups/${b.id}/restore/preview`)); }
              catch (e: any) { setError(e.message); }
            }}>{t.preview}</button>
            {confirmDeleteId === b.id ? (
              <button className="chip" onClick={async () => {
                try {
                  await post(`/api/v1/backups/${b.id}/delete`, { confirm: true });
                  setConfirmDeleteId(null); load();
                } catch (e: any) { setError(e.message); }
              }}>⚠️ {t.confirmDelete}</button>
            ) : (
              <button className="chip" onClick={() => setConfirmDeleteId(b.id)}>{t.delete}</button>
            )}
          </div>
          {preview?.backup?.id === b.id && (
            <div style={{ marginTop: 14 }}>
              <p>{t.identical}: {preview.documents.identical} · {t.conflict}: {preview.documents.conflict}
                {' '}· {t.missingDisk}: {preview.documents.missing_on_disk}</p>
              <label className="checkline">
                <input type="checkbox" checked={restoreState}
                  onChange={(e) => setRestoreState(e.target.checked)} /> {t.restoreState}
              </label>
              <label className="checkline">
                <input type="checkbox" checked={restoreDocs} disabled={!b.include_documents}
                  onChange={(e) => setRestoreDocs(e.target.checked)} /> {t.restoreDocs}
              </label>
              {restoreDocs && (
                <>
                  <label className="fl">{t.policy}</label>
                  <select value={policy} onChange={(e) => setPolicy(e.target.value)}>
                    <option value="skip">{t.skip}</option>
                    <option value="copy">{t.copy}</option>
                    <option value="overwrite">{t.overwrite}</option>
                  </select>
                </>)}
              <p style={{ color: 'var(--muted)' }}>{t.safetyNote}</p>
              <div style={{ display: 'flex', gap: 10 }}>
                <button className="btn" onClick={async () => {
                  try {
                    const r = await post(`/api/v1/backups/${b.id}/restore`, {
                      restore_app_state: restoreState,
                      restore_documents: restoreDocs,
                      conflict_policy: policy,
                    });
                    say(`✨ ${JSON.stringify(r.documents)}`);
                    setPreview(null); load(); refresh();
                  } catch (e: any) { setError(e.detail?.error ?? e.message); }
                }}>{t.applyRestore}</button>
                <button className="btn ghost" onClick={() => setPreview(null)}>{t.cancel}</button>
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

export function DiagnosticsPanel({ lang, say, setError }: any) {
  const t = S[lang as Lang];
  const [diag, setDiag] = useState<any>(null);
  const [autostart, setAutostart] = useState<any>(null);
  useEffect(() => {
    api('/api/v1/diagnostics').then(setDiag).catch((e) => setError(e.message));
    api('/api/v1/system/status').then((r) => setAutostart(r.autostart)).catch(() => undefined);
  }, [setError]);
  if (!diag) return null;
  return (
    <div className="panel">
      <h3>🩺 {t.diagnostics}</h3>
      <table className="meta-table"><tbody>
        <tr><td>{t.version}</td><td>{diag.version}</td></tr>
        <tr><td>{t.dbIntegrity}</td><td>{diag.db_integrity}</td></tr>
        <tr><td>{t.indexOk}</td><td>{diag.index_consistent ? t.ok : t.bad}</td></tr>
        <tr><td>{t.docs}</td><td>{diag.counts.documents_active}</td></tr>
        <tr><td>{t.recentErrors}</td><td>{diag.counts.errors}</td></tr>
      </tbody></table>
      {diag.recent_errors.slice(0, 5).map((e: any, i: number) => (
        <div className="rowline" key={i}><div className="grow">
          <div>{e.source}: {e.message}</div><div className="sub">{e.created_at}</div>
        </div></div>))}
      <p style={{ color: 'var(--muted)' }}>{t.noTelemetry}</p>
      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
        <button className="btn ghost" onClick={async () => {
          try {
            const r = await post('/api/v1/diagnostics/export');
            const a = document.createElement('a');
            a.href = r.download_url; a.download = r.filename; a.click();
            say('✨');
          } catch (e: any) { setError(e.message); }
        }}>{t.exportDiag}</button>
      </div>
      {autostart && (
        <label className="checkline" style={{ marginTop: 14 }}>
          <input type="checkbox" checked={!!autostart.enabled} disabled={!autostart.supported}
            onChange={async (e) => {
              try { setAutostart(await post('/api/v1/system/autostart', { enabled: e.target.checked })); }
              catch (err: any) { setError(err.message); }
            }} />
          {t.autostart}{!autostart.supported && <> ({t.autostartOff})</>}
        </label>
      )}
    </div>
  );
}

export function FirstRunWizard({ lang, setLang, theme, setTheme, libraries, refresh, say, setError, onDone }: any) {
  const t = S[lang as Lang];
  const [step, setStep] = useState(0);
  const [path, setPath] = useState('');
  const [managed, setManaged] = useState('_library-inbox');
  const [registeredId, setRegisteredId] = useState<string | null>(libraries[0]?.id ?? null);
  const [backupOn, setBackupOn] = useState(true);
  const [interval, setIntervalH] = useState('24');
  const [retention, setRetention] = useState('7');
  const fileRef = useRef<HTMLInputElement>(null);

  const finish = async () => {
    try {
      await post('/api/v1/first-run/complete', {
        language: lang, theme,
        backup_schedule_enabled: backupOn,
        backup_interval_hours: Number(interval),
        backup_retention: Number(retention),
      });
      refresh(); onDone();
    } catch (e: any) { setError(e.detail?.error ?? e.message); }
  };
  const skip = async () => {
    try { await post('/api/v1/first-run/skip'); onDone(); }
    catch (e: any) { setError(e.message); }
  };

  return (
    <div className="modal-back">
      <div className="modal" role="dialog" aria-modal="true" aria-label={t.welcome}>
        <div className="modal-head"><h3>{t.welcome}</h3></div>
        <p style={{ color: 'var(--ink-dim)', lineHeight: 2 }}>{t.welcomeSub}</p>
        <div className="tags" style={{ margin: '14px 0' }}>
          {[t.stepLang, t.stepFolder, t.stepBackup].map((label, i) => (
            <span className="tag" key={label} style={i === step ? { background: 'rgba(212,175,105,.35)' } : undefined}>
              {i + 1}. {label}</span>))}
        </div>

        {step === 0 && (
          <>
            <label className="fl">{t.stepLang}</label>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <button className={`chip ${lang === 'fa' ? 'on' : ''}`} onClick={() => setLang('fa')}>فارسی</button>
              <button className={`chip ${lang === 'en' ? 'on' : ''}`} onClick={() => setLang('en')}>English</button>
              <button className="chip" onClick={() => setTheme(theme === 'night' ? 'light' : 'night')}>
                {theme === 'night' ? `☀️ ${t.light}` : `🌙 ${t.night}`}</button>
            </div>
          </>
        )}
        {step === 1 && (
          <>
            <label className="fl">{t.folderPath}</label>
            <input type="text" dir="ltr" value={path} placeholder="D:\Documents\Notes"
              onChange={(e) => setPath(e.target.value)} />
            <label className="fl">{t.managed}</label>
            <input type="text" dir="ltr" value={managed}
              onChange={(e) => setManaged(e.target.value)} />
            <div style={{ display: 'flex', gap: 10, marginTop: 16, flexWrap: 'wrap' }}>
              <button className="btn ghost" onClick={async () => {
                try {
                  const r = await post('/api/v1/libraries/pick-folder');
                  if (r.path) setPath(r.path);
                } catch (e: any) { setError(e.message); }
              }}>{t.nativePick}</button>
              <button className="btn" disabled={!path} onClick={async () => {
                try {
                  const r = await post('/api/v1/libraries',
                    { path, managed_subdir: managed || '_library-inbox' });
                  setRegisteredId(r.library.id); say(t.registered); refresh();
                } catch (e: any) { setError(e.detail?.error ?? e.message); }
              }}>{t.register}</button>
            </div>
            <p style={{ color: 'var(--muted)' }}>{t.importFiles}</p>
            <input ref={fileRef} type="file" accept=".md,.markdown,.mdx" multiple hidden
              onChange={async (e) => {
                const files = Array.from(e.target.files ?? []);
                e.target.value = '';
                if (!files.length) return;
                const target = registeredId ?? libraries[0]?.id;
                if (!target) { setError(t.folderPath); return; }
                try {
                  const r = await uploadFiles(target, files);
                  say(r.results.map((x: any) => `${x.filename}: ${x.status}`).join(' | '));
                  refresh();
                } catch (err: any) { setError(err.message); }
              }} />
            <button className="btn ghost" onClick={() => fileRef.current?.click()}>📖 {t.importFiles}</button>
          </>
        )}
        {step === 2 && (
          <>
            <label className="checkline">
              <input type="checkbox" checked={backupOn}
                onChange={(e) => setBackupOn(e.target.checked)} /> {t.backupOptIn}
            </label>
            <div className="formgrid">
              <div><label className="fl">{t.interval}</label>
                <input type="text" dir="ltr" value={interval} disabled={!backupOn}
                  onChange={(e) => setIntervalH(e.target.value)} /></div>
              <div><label className="fl">{t.retention}</label>
                <input type="text" dir="ltr" value={retention} disabled={!backupOn}
                  onChange={(e) => setRetention(e.target.value)} /></div>
            </div>
          </>
        )}

        <div className="modal-actions">
          <button className="btn ghost" onClick={skip}>{t.skipWizard}</button>
          {step > 0 && <button className="btn ghost" onClick={() => setStep(step - 1)}>{t.back}</button>}
          {step < 2
            ? <button className="btn" onClick={() => setStep(step + 1)}>{t.next}</button>
            : <button className="btn" onClick={finish}>{t.finish}</button>}
        </div>
      </div>
    </div>
  );
}
