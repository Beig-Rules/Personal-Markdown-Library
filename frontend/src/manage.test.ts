import { describe, expect, it } from 'vitest';
import { strings } from './manage';

describe('v0.2 management strings', () => {
  it('has fa/en parity for editor, trash, move and history labels', () => {
    const fa = strings('fa');
    const en = strings('en');
    expect(Object.keys(fa).sort()).toEqual(Object.keys(en).sort());
    expect(fa.save).toContain('ذخیره');
    expect(en.permDelete).toContain('permanently');
    expect(fa.conflict).toContain('تغییر کرده');
  });
});
