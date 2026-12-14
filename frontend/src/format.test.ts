import { describe, expect, it } from 'vitest';
import { formatCount, splitList } from './format';

describe('format', () => {
  it('formats Persian digits', () => {
    expect(formatCount(12480, 'fa')).toContain('۱۲');
  });
  it('splits comma lists', () => {
    expect(splitList('docker, شبکه,, api')).toEqual(['docker', 'شبکه', 'api']);
  });
  it('splits Persian comma and semicolon lists', () => {
    expect(splitList('داکر، شبکه؛ api')).toEqual(['داکر', 'شبکه', 'api']);
  });
});
