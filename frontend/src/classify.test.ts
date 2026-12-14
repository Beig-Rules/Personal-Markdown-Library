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

import { buildOptions } from './classify';

describe('v1.0.3 classification dropdown options', () => {
  const terms = [
    { value: 'guide', label_fa: 'راهنما', label_en: 'Guide' },
    { value: 'checklist', label_fa: 'چک‌لیست', label_en: 'Checklist' },
  ];
  it('options come from taxonomy, current value preselected-able', () => {
    const opts = buildOptions(terms, ['checklist'], [], 'fa');
    expect(opts.map((o) => o.value)).toEqual(['guide', 'checklist']);
    expect(opts[1].label).toBe('چک‌لیست');
  });
  it('suggestions are recommended, first, and merged if not terms', () => {
    const opts = buildOptions(terms, [], ['checklist', 'playbook'], 'en');
    expect(opts[0]).toMatchObject({ value: 'checklist', recommended: true });
    expect(opts[1]).toMatchObject({ value: 'playbook', recommended: true });
    expect(opts.map((o) => o.value)).toContain('guide');
  });
  it('dedupes case-insensitively and keeps current non-term values', () => {
    const opts = buildOptions(terms, ['Guide', 'custom-x'], [], 'en');
    expect(opts.map((o) => o.value)).toEqual(['guide', 'checklist', 'custom-x']);
  });
});
