import { describe, expect, it } from 'vitest';
import type { Handover } from '../types/issue';
import { daysBetween, describeHolder, formatDays, isLate } from './chain';

const DAY = 86_400_000;
const ago = (days: number) => new Date(Date.now() - days * DAY).toISOString();

const step = (extra: Partial<Handover>): Handover => ({
  id: 1, step: 'contractor', step_label: '', source: 'app', holder: 'ABC Works', position: '',
  organization: 1, note: '', started_at: ago(12), target_at: ago(5), delay_reason: '',
  expected_on: null, reminder_count: 0, ended_at: null, outcome: '', repair_failed: false,
  ...extra,
});

describe('chain wording', () => {
  it('says who has it and for how long', () => {
    expect(describeHolder(step({}))).toBe('With ABC Works for 12 days');
  });

  it("marks the reporter's word as such and never calls it late", () => {
    const told = step({ source: 'reporter', holder: 'Officer', target_at: null });
    expect(describeHolder(told)).toBe('Officer told 12 days ago, says the reporter');
    expect(isLate(told)).toBe(false);
    // Still 12 days ago after somebody else took over on the same day.
    expect(describeHolder({ ...told, ended_at: ago(12) })).toContain('12 days ago');
  });

  it('compares a finished turn with its own target', () => {
    expect(isLate(step({}))).toBe(true);
    expect(isLate(step({ ended_at: ago(6) }))).toBe(false);
  });

  it('counts whole days and never goes below zero', () => {
    expect(daysBetween(ago(-3))).toBe(0);
    expect([0, 1, 4].map(formatDays)).toEqual(['less than a day', '1 day', '4 days']);
  });
});
