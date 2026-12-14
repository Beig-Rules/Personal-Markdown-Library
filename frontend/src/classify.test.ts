import { describe, expect, it } from 'vitest';
import { DIMENSIONS, classifyStrings } from './classify';

describe('v0.3 classification strings', () => {
  it('has fa/en parity and all eight taxonomy dimensions', () => {
    const fa = classifyStrings('fa');
    const en = classifyStrings('en');
    expect(Object.keys(fa).sort()).toEqual(Object.keys(en).sort());
    expect(fa.suggestions).toContain('پیشنهاد');
    expect(en.taxonomy).toContain('Taxonomy');
    expect(DIMENSIONS).toEqual(
      ['domain', 'type', 'purpose', 'intent', 'task', 'tools', 'platforms', 'status']);
  });
});
