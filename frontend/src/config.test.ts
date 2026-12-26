import { describe, expect, it } from 'vitest';
import { apiUrl } from './config';

describe('deployment API URL', () => {
  it('uses the same-origin backend during local development', () => {
    expect(apiUrl('/settings')).toBe('/api/settings');
  });
});
