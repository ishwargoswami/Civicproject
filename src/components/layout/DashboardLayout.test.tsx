import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

function makeAuthStore(role: 'citizen' | 'official' | 'admin' = 'citizen') {
  return configureStore({
    reducer: {
      auth: () => ({
        user: {
          id: 1,
          email: 'citizen@example.com',
          first_name: 'Asha',
          last_name: 'Patel',
          role,
        },
        isAuthenticated: true,
        isLoading: false,
        error: null,
      }),
    },
  });
}

describe('DashboardLayout navigation', () => {
  it('excludes Events, Rewards, Community, and Transparency from navigation', async () => {
    vi.stubGlobal('localStorage', {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {},
    });
    const { default: DashboardLayout } = await import('./DashboardLayout');

    const html = renderToStaticMarkup(
      <Provider store={makeAuthStore('citizen')}>
        <MemoryRouter initialEntries={['/dashboard']}>
          <DashboardLayout />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('Dashboard');
    expect(html).toContain('Report Issue');
    expect(html).toContain('Issues');
    expect(html).toContain('Maps');
    expect(html).toContain('Settings');

    expect(html).not.toContain('Events');
    expect(html).not.toContain('Rewards');
    expect(html).not.toContain('Community');
    expect(html).not.toContain('Transparency');
  });
});
