export const OPEN_STATUSES = ['reported', 'assigned', 'in_progress', 'reopened'] as const;

export function countOpenIssues(issues: ReadonlyArray<{ status?: string }>): number {
  return issues.filter((issue) =>
    Boolean(issue.status && (OPEN_STATUSES as readonly string[]).includes(issue.status)),
  ).length;
}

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
