import { describe, expect, it } from 'vitest';
import { formatBytes, releaseStrings } from './release';

describe('release strings', () => {
  it('fa/en parity', () => {
    expect(Object.keys(releaseStrings('fa')).sort())
      .toEqual(Object.keys(releaseStrings('en')).sort());
  });
  it('formats bytes', () => {
    expect(formatBytes(512, 'en')).toContain('B');
    expect(formatBytes(2048, 'en')).toContain('KB');
    expect(formatBytes(5 * 1024 * 1024, 'en')).toContain('MB');
  });
});
