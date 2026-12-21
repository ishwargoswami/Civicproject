import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

vi.hoisted(() => {
  vi.stubGlobal('localStorage', {
    getItem: () => null,
    setItem: () => {},
    removeItem: () => {},
  });
});

import DashboardLayout from './DashboardLayout';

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
  it('excludes Events, Rewards, Community, and Transparency from navigation', () => {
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
    expect(html).toContain('Notifications');
    expect(html).toContain('Settings');
    expect(html).toContain('aria-label="Notifications"');
    expect(html).toContain('aria-label="Profile and settings"');
    expect(html).toContain('>AP<');
    expect(html).toContain('bg-gray-950');
    expect(html).not.toContain('Switch to light theme');
    expect(html).not.toContain('Switch to dark theme');

    expect(html).not.toContain('Events');
    expect(html).not.toContain('Rewards');
    expect(html).not.toContain('Community');
    expect(html).not.toContain('Transparency');
  });
});
