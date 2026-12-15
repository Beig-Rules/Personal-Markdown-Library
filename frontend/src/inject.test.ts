import { describe, expect, it } from 'vitest';
import { injectStrings } from './inject';

describe('inject strings (v1.0.7 two-state panel)', () => {
  it('fa/en parity', () => {
    expect(Object.keys(injectStrings('fa')).sort())
      .toEqual(Object.keys(injectStrings('en')).sort());
  });
  it('short approved copy, no wall of text', () => {
    const fa = injectStrings('fa');
    expect(fa.installLine).toContain('همین کروم');
    expect(fa.inject).toBe('اینجکت');
    for (const v of Object.values(fa)) {
      expect(String(v).length).toBeLessThan(160);
    }
  });
});
