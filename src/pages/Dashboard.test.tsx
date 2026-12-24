import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

vi.hoisted(() => {
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {}, removeItem: () => {} });
});

import Dashboard from './Dashboard';
import { isOpen } from '../utils/issueStatus';

describe('Dashboard', () => {
  it('treats every status before the fix as open', () => {
    expect(['reported', 'assigned', 'in_progress', 'reopened'].every(isOpen)).toBe(true);
    expect(['resolved', 'closed', 'open'].some(isOpen)).toBe(false);
  });

  it('shows only the working parts of the product', () => {
    const store = configureStore({
      reducer: { auth: () => ({ user: { first_name: 'Asha', role: 'citizen' } }) },
    });
    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter>
          <Dashboard />
        </MemoryRouter>
      </Provider>,
    );
    expect(html).toContain('Hello, Asha');
    expect(html).toContain('Your reports');
    expect(html).not.toContain('Community Posts');
    expect(html).not.toContain('Upcoming Events');
  });
});
