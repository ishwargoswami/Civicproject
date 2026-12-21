import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';
import Dashboard from './Dashboard';
import { OPEN_STATUSES, countOpenIssues } from '../utils/issueStatus';

describe('Dashboard open issue counting', () => {
  it('counts reported, assigned, in_progress, and reopened statuses as open', () => {
    expect(OPEN_STATUSES).toEqual(['reported', 'assigned', 'in_progress', 'reopened']);

    const sampleIssues = [
      { id: 1, status: 'reported', title: 'Pothole', priority: 'high', created_at: '2026-01-01T00:00:00Z' },
      { id: 2, status: 'assigned', title: 'Drain', priority: 'medium', created_at: '2026-01-01T00:00:00Z' },
      { id: 3, status: 'in_progress', title: 'Light', priority: 'low', created_at: '2026-01-01T00:00:00Z' },
      { id: 4, status: 'reopened', title: 'Garbage', priority: 'high', created_at: '2026-01-01T00:00:00Z' },
      { id: 5, status: 'resolved', title: 'Fixed road', priority: 'low', created_at: '2026-01-01T00:00:00Z' },
      { id: 6, status: 'closed', title: 'Closed', priority: 'low', created_at: '2026-01-01T00:00:00Z' },
    ];

    expect(countOpenIssues(sampleIssues)).toBe(4);
    expect(countOpenIssues([{ status: 'open' }])).toBe(0);

    const store = configureStore({
      reducer: {
        auth: () => ({ user: { first_name: 'Asha', role: 'citizen' } }),
        issues: () => ({ issues: sampleIssues }),
      },
    });

    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter>
          <Dashboard />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('Open: 4 | Resolved: 1');
    expect(html).not.toContain('Community Posts');
    expect(html).not.toContain('Upcoming Events');
  });
});
