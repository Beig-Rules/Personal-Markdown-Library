export function formatCount(n: number, lang: 'fa' | 'en'): string {
  return n.toLocaleString(lang === 'fa' ? 'fa-IR' : 'en-US');
}
export function splitList(s: string): string[] {
  return s.split(/[,،;؛]/).map((x) => x.trim()).filter(Boolean);
}
