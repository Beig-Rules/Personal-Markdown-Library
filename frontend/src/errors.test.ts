import { describe, expect, it } from 'vitest';
import { friendlyError } from './errors';
import { typeLabel } from './App';

describe('v1.0.2 friendly errors (correction #1)', () => {
  it('never shows the raw English term error in fa mode', () => {
    const msg = friendlyError(
      { detail: 'term value must be 1-80 characters', message: 'term value must be 1-80 characters' },
      'fa');
    expect(msg).toContain('اصطلاح');
    expect(msg).not.toContain('term value');
  });
  it('maps structured codes and unknown errors in fa', () => {
    expect(friendlyError({ detail: { error: 'destination_exists' } }, 'fa'))
      .toContain('بازنویسی نشد');
    expect(friendlyError(new Error('some raw backend string'), 'fa'))
      .toBe('خطایی رخ داد؛ دوباره تلاش کن.');
    expect(friendlyError(new Error('HTTP 500'), 'fa')).toContain('خطای داخلی');
  });
  it('keeps clear English in en mode', () => {
    expect(friendlyError({ detail: 'library path must be absolute' }, 'en'))
      .toContain('full folder path');
  });
  it('labels document types in fa', () => {
    expect(typeLabel('guide', 'fa')).toBe('راهنما');
    expect(typeLabel('inbox', 'fa')).toBe('منتظر طبقه‌بندی');
    expect(typeLabel('custom-thing', 'fa')).toBe('custom-thing');
  });
});
