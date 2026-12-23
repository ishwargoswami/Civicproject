import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import AIInsightsPanel from './AIInsightsPanel';
import type { AIInsightsResponse } from '../../services/ai';

const EMPTY_INSIGHTS: AIInsightsResponse = {
  model_version: 'insights-db-v1.0',
  generated_at: '2026-12-23T08:00:00Z',
  window_days: 30,
  has_data: false,
  empty_state_message:
    'No civic issues exist in the database yet. Category trends, locality hotspots, and SLA breach risk alerts will populate automatically once issues are reported.',
  summary: {
    total_issues: 0,
    open_issues: 0,
    resolved_or_closed: 0,
    breached_sla_count: 0,
    at_risk_sla_count: 0,
    total_supporters: 0,
  },
  category_trends: [],
  locality_hotspots: [],
  unspecified_area_count: 0,
  sla_breach_risk: {
    counts: { breached: 0, high_risk: 0, watch: 0, on_track: 0 },
    at_risk_issues: [],
  },
  note: 'Computed exclusively from live database records; zero synthetic placeholders.',
};

const POPULATED_INSIGHTS: AIInsightsResponse = {
  model_version: 'insights-db-v1.0',
  generated_at: '2026-12-23T08:00:00Z',
  window_days: 30,
  has_data: true,
  empty_state_message: null,
  summary: {
    total_issues: 5,
    open_issues: 4,
    resolved_or_closed: 1,
    breached_sla_count: 1,
    at_risk_sla_count: 1,
    total_supporters: 14,
  },
  category_trends: [
    {
      slug: 'garbage',
      name: 'Garbage',
      color: '#10B981',
      sla_days: 2,
      total: 3,
      open_count: 2,
      recent_count: 3,
      previous_count: 1,
      delta: 2,
      trend: 'rising',
    },
  ],
  locality_hotspots: [
    {
      locality: 'Navrangpura',
      open_count: 3,
      total_count: 3,
      breached_count: 1,
      total_supporters: 11,
      top_category: 'garbage',
      top_category_label: 'Garbage',
    },
  ],
  unspecified_area_count: 0,
  sla_breach_risk: {
    counts: { breached: 1, high_risk: 1, watch: 0, on_track: 2 },
    at_risk_issues: [
      {
        id: '33333333-3333-3333-3333-333333333333',
        short_ref: 'Issue #33333333',
        title: 'Overflowing bin near Navrangpura bus stop',
        category: 'garbage',
        category_label: 'Garbage',
        priority: 'high',
        status: 'reported',
        area: 'Navrangpura',
        supporter_count: 7,
        sla_due_at: '2026-12-22T00:00:00Z',
        hours_remaining: -12,
        risk_level: 'breached',
      },
    ],
  },
  note: 'Computed exclusively from live database records; zero synthetic projections.',
};

describe('AIInsightsPanel', () => {
  it('renders an honest empty state with zero fake numbers when DB has no issues', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AIInsightsPanel initialInsights={EMPTY_INSIGHTS} />
      </MemoryRouter>,
    );

    expect(html).toContain('No live issue data yet');
    expect(html).toContain('No civic issues exist in the database yet');
    expect(html).not.toContain('SLA Breached');
  });

  it('renders category trends, locality hotspots, and clickable SLA breach risk items', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AIInsightsPanel initialInsights={POPULATED_INSIGHTS} />
      </MemoryRouter>,
    );

    expect(html).toContain('insights-db-v1.0');
    expect(html).toContain('Garbage');
    expect(html).toContain('+2');
    expect(html).toContain('Navrangpura');
    expect(html).toContain('3 open');
    expect(html).toContain('1 breached');
    expect(html).toContain('/dashboard/issues/33333333-3333-3333-3333-333333333333');
    expect(html).toContain('12h overdue');
  });
});
