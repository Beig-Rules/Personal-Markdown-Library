// Inline SVG icons (correction #1 UI pass): one aligned icon set instead
// of emoji, whose baseline/size varies by platform and broke alignment.
const PATHS: Record<string, React.ReactNode> = {
  home: <><path d="M4 11 12 4l8 7" /><path d="M6 10v9h12v-9" /><path d="M10 19v-5h4v5" /></>,
  search: <><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4.5 4.5" /></>,
  docs: <><path d="M7 3h8l4 4v14H7z" /><path d="M15 3v4h4" /><path d="M10 12h6M10 16h6" /></>,
  shelves: <><path d="M4 20h16" /><path d="M6 20V7M10 20V5M14 20v-9M18 20V8" /></>,
  inbox: <><path d="M4 13 6 5h12l2 8v6H4z" /><path d="M4 13h5l1.5 2h3L15 13h5" /></>,
  health: <><path d="M3 12h4l2.5-6 4 12L16 12h5" /></>,
  shield: <><path d="M12 3 5 5.5v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10v-5z" /><path d="m9 12 2 2 4-4" /></>,
  trash: <><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" /><path d="M10 11v6M14 11v6" /></>,
  settings: <><circle cx="12" cy="12" r="3.2" /><path d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M18.5 5.5l-2.1 2.1M7.6 16.4l-2.1 2.1" /></>,
  book: <><path d="M5 4h13v16H5z" /><path d="M5 4v16M9 8h6" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  folder: <><path d="M3 7a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" /></>,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.6 4.6l1.8 1.8M17.6 17.6l1.8 1.8M19.4 4.6l-1.8 1.8M6.4 17.6l-1.8 1.8" /></>,
  moon: <path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z" />,
  spark: <path d="M12 3l1.8 6.2L20 11l-6.2 1.8L12 19l-1.8-6.2L4 11l6.2-1.8z" />,
  archive: <><path d="M3 8h18v4H3zM5 12v8h14v-8" /><path d="M10 16h4" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" /></>,
  refresh: <><path d="M20 12a8 8 0 1 1-2.3-5.6" /><path d="M20 3v4h-4" /></>,
  edit: <><path d="M4 20h4L19.5 8.5a2.1 2.1 0 0 0-3-3L5 17z" /><path d="m14.5 6.5 3 3" /></>,
  move: <><path d="M12 3v18M3 12h18" /><path d="m8 7 4-4 4 4M8 17l4 4 4-4M7 8 3 12l4 4M17 8l4 4-4 4" /></>,
  tag: <><path d="M3 12V4h8l9 9-8 8z" /><circle cx="8" cy="9" r="1.6" /></>,
  type: <path d="M5 6V4h14v2M12 4v16M9 20h6" />,
  check: <path d="m4.5 12.5 5 5 10-11" />,
  x: <path d="M6 6l12 12M18 6 6 18" />,
  warn: <><path d="M12 4 2.5 20h19z" /><path d="M12 10v4.5M12 17.5v.5" /></>,
  back: <path d="M15 5l-7 7 7 7" />,
};

export function Icon({ name, size = 19 }: { name: string; size?: number }) {
  return (
    <svg className="ic-svg" viewBox="0 0 24 24" width={size} height={size} aria-hidden="true"
      fill="none" stroke="currentColor" strokeWidth="1.7"
      strokeLinecap="round" strokeLinejoin="round">
      {PATHS[name] ?? PATHS.spark}
    </svg>
  );
}

import { post } from './api';
import { friendlyError } from './errors';

/** Browse button for every local-path input: opens the native Windows
 * folder picker; manual typing stays as the secondary path. */
export function BrowseButton({ lang, label, onPick, setError }: {
  lang: 'fa' | 'en'; label?: string;
  onPick: (path: string) => void; setError: (m: string) => void;
}) {
  return (
    <button type="button" className="chip browse-btn" onClick={async () => {
      try {
        const r = await post('/api/v1/libraries/pick-folder');
        if (r.path) onPick(r.path);
      } catch (e: any) { setError(friendlyError(e, lang)); }
    }}>
      <Icon name="folder" size={15} />{label ?? (lang === 'fa' ? 'انتخاب پوشه…' : 'Browse…')}
    </button>
  );
}

/** Absolute picked folder -> folder relative to a library root, or null. */
export function relativeToLibrary(picked: string, rootPath: string): string | null {
  const norm = (x: string) => x.replace(/\\/g, '/').replace(/\/$/, '');
  const p = norm(picked), r = norm(rootPath);
  if (p.toLowerCase() === r.toLowerCase()) return '';
  if (p.toLowerCase().startsWith(r.toLowerCase() + '/')) return p.slice(r.length + 1);
  return null;
}
