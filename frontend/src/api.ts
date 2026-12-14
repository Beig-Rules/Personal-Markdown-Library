export interface Doc {
  id: string; library_id: string; rel_path: string; filename: string;
  title: string; extension: string; content_hash: string; file_size: number;
  mtime: number; language: string; status: string; classification: string;
  metadata: Record<string, unknown>; warnings: string[];
  effective: Record<string, any>; favorite: boolean; abs_path: string;
  score?: number; reasons?: { code: string; fa: string; en: string }[];
  snippet?: string; sections?: any[]; links?: any[]; related?: Doc[];
  suggestions?: any[]; relation?: { score: number; reasons: any[] };
}
export interface Library {
  id: string; name: string; root_path: string; exclusions: string[];
  managed_subdir: string; document_count: number; last_scan_at: string | null;
}

declare global { interface Window { __PML_TOKEN__?: string } }

let token: string | null = typeof window !== 'undefined' ? window.__PML_TOKEN__ ?? null : null;

async function ensureToken(force = false): Promise<string> {
  if (token && !force) return token;
  const r = await fetch('/api/v1/session');
  if (!r.ok) throw new Error(`session HTTP ${r.status}`);
  const j = await r.json();
  token = j.token as string;
  return token;
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase();
  const headers: Record<string, string> = { ...(init.headers as Record<string, string> ?? {}) };
  if (method !== 'GET') headers['X-PML-Token'] = await ensureToken();
  if (init.body && typeof init.body === 'string') headers['Content-Type'] = 'application/json';
  let r = await fetch(path, { ...init, headers });
  if (r.status === 403 && method !== 'GET') {
    // Backend restarted -> per-run token rotated. In dev the session
    // endpoint hands out the new token; packaged builds inject it in
    // HTML, so one reload is the recovery there.
    try {
      headers['X-PML-Token'] = await ensureToken(true);
      r = await fetch(path, { ...init, headers });
    } catch {
      if (typeof window !== 'undefined' && !sessionStorage.getItem('pml-token-reloaded')) {
        sessionStorage.setItem('pml-token-reloaded', '1');
        window.location.reload();
      }
    }
  }
  if (!r.ok) {
    let msg = `HTTP ${r.status}`;
    let detail: any = null;
    try {
      const j = await r.json();
      detail = j.detail ?? null;
      msg = (typeof j.detail === 'string' ? j.detail : j.detail?.error) ?? j.error ?? msg;
    } catch { /* keep */ }
    const err: any = new Error(msg);
    err.status = r.status;
    err.detail = detail;
    throw err;
  }
  return r.json() as Promise<T>;
}

export const post = <T = any>(path: string, body?: unknown) =>
  api<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });
export const put = <T = any>(path: string, body: unknown) =>
  api<T>(path, { method: 'PUT', body: JSON.stringify(body) });
export const del = <T = any>(path: string) => api<T>(path, { method: 'DELETE' });

export async function uploadFiles(files: File[], libraryId?: string): Promise<any> {
  // One-action add (correction #1): no library/classification/form needed;
  // the backend uses the managed library when library_id is omitted.
  const form = new FormData();
  if (libraryId) form.append('library_id', libraryId);
  files.forEach((f) => form.append('files', f));
  return api('/api/v1/imports', { method: 'POST', body: form });
}
