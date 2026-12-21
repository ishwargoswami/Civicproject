import { describe, expect, it } from 'vitest';
import {
  formatShortIssueRef,
  formatVoteCount,
  getInitials,
} from './formatters';

describe('copy and display formatters', () => {
  it('formats singular and plural vote counts cleanly', () => {
    expect(formatVoteCount(0)).toBe('0 votes');
    expect(formatVoteCount(1)).toBe('1 vote');
    expect(formatVoteCount(2)).toBe('2 votes');
    expect(formatVoteCount(null)).toBe('0 votes');
  });

  it('derives crisp uppercase initials with fallback', () => {
    expect(getInitials('Asha', 'Patel')).toBe('AP');
    expect(getInitials('Asha', '')).toBe('AS');
    expect(getInitials(null, null, 'Ravi Kumar')).toBe('RK');
    expect(getInitials(null, null, '')).toBe('U');
  });

  it('shortens long UUID strings to compact issue references', () => {
    expect(
      formatShortIssueRef('dd07f3bd-ed11-4890-9ac8-19dfc087b075'),
    ).toBe('#dd07f3bd');
    expect(formatShortIssueRef(null)).toBe('');
  });
});
