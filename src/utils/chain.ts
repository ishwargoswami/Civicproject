import type { Handover, HandoverStep } from '../types/issue';

const DAY_MS = 86_400_000;

export const STEP_LABELS: Record<HandoverStep, string> = {
  representative: 'Ward representative',
  officer: 'Municipal or panchayat officer',
  contractor: 'Contractor or city team',
};

export function daysBetween(from: string, to: string | Date = new Date()): number {
  return Math.max(0, Math.floor((new Date(to).getTime() - new Date(from).getTime()) / DAY_MS));
}

export function formatDays(days: number): string {
  if (days === 0) return 'less than a day';
  return days === 1 ? '1 day' : `${days} days`;
}

export function isLate(step: Handover, now = new Date()): boolean {
  return step.target_at !== null && new Date(step.ended_at ?? now) > new Date(step.target_at);
}

/** "With ABC Works for 12 days", or the reporter's own word for it. */
export function describeHolder(step: Handover): string {
  if (step.source === 'reporter') {
    const days = daysBetween(step.started_at);
    return `${step.holder} told ${days === 0 ? 'today' : `${formatDays(days)} ago`}, says the reporter`;
  }
  return `With ${step.holder} for ${formatDays(daysBetween(step.started_at, step.ended_at ?? undefined))}`;
}
