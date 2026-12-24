import { describe, expect, it } from 'vitest';
import {
  formatSupporters,
  getInitials,
} from './formatters';

describe('copy and display formatters', () => {
  it('formats singular and plural supporter counts cleanly', () => {
    expect(formatSupporters(0)).toBe('0 supporters');
    expect(formatSupporters(1)).toBe('1 supporter');
    expect(formatSupporters(2)).toBe('2 supporters');
  });

  it('derives crisp uppercase initials with fallback', () => {
    expect(getInitials('Asha', 'Patel')).toBe('AP');
    expect(getInitials('Asha', '')).toBe('AS');
    expect(getInitials(null, null, 'Ravi Kumar')).toBe('RK');
    expect(getInitials(null, null, '')).toBe('U');
  });
});
