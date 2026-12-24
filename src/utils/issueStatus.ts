import type { IssuePriority, IssueStatus } from '../types/issue';

export const OPEN_STATUSES = ['reported', 'assigned', 'in_progress', 'reopened'] as const;

export function isOpen(status: string): boolean {
  return (OPEN_STATUSES as readonly string[]).includes(status);
}

export const STATUS_LABELS: Record<IssueStatus, string> = {
  reported: 'Reported',
  assigned: 'Assigned',
  in_progress: 'In progress',
  resolved: 'Marked fixed',
  reopened: 'Reopened',
  closed: 'Confirmed fixed',
};

export const STATUS_STYLES: Record<IssueStatus, string> = {
  reported: 'bg-red-500/15 text-red-300 border-red-500/30',
  assigned: 'bg-yellow-500/15 text-yellow-300 border-yellow-500/30',
  in_progress: 'bg-blue-500/15 text-blue-300 border-blue-500/30',
  resolved: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  reopened: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  closed: 'bg-gray-500/20 text-gray-300 border-gray-500/30',
};

export const PRIORITY_STYLES: Record<IssuePriority, string> = {
  low: 'bg-slate-700 text-slate-200',
  medium: 'bg-yellow-500 text-black',
  high: 'bg-orange-500 text-black',
  critical: 'bg-red-600 text-white',
};

export const CANONICAL_CATEGORIES = [
  {
    slug: 'road_pothole',
    name: 'Road & Pothole',
    description: 'Damaged roads, potholes, broken footpaths, and cave-ins.',
  },
  {
    slug: 'garbage',
    name: 'Garbage',
    description: 'Uncollected waste, overflowing bins, and illegal dumping.',
  },
  {
    slug: 'water_drainage',
    name: 'Water & Drainage',
    description: 'Blocked drains, waterlogging, leaking pipes, and supply issues.',
  },
  {
    slug: 'streetlight',
    name: 'Streetlight',
    description: 'Dark stretches, flickering poles, and non-working streetlights.',
  },
] as const;
