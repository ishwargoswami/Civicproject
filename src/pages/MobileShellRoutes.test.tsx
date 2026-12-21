import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

vi.mock('../store', async () => {
  const redux = await import('react-redux');
  return {
    useAppDispatch: redux.useDispatch,
    useAppSelector: redux.useSelector,
  };
});

vi.mock('../store/slices/authSlice', () => ({
  loginUser: () => ({ type: 'auth/login' }),
  clearError: () => ({ type: 'auth/clearError' }),
}));

import TermsPage from './TermsPage';
import PrivacyPage from './PrivacyPage';
import NotFoundPage from './NotFoundPage';
import Notifications from './Notifications';
import LoginForm from '../components/auth/LoginForm';
import { getGeolocationErrorMessage } from '../utils/location';

describe('Mobile shell routes, auth links, notifications, and map copy', () => {
  it('renders Terms, Privacy, and 404 pages honestly without dead links', () => {
    const termsHtml = renderToStaticMarkup(
      <MemoryRouter>
        <TermsPage />
      </MemoryRouter>,
    );
    expect(termsHtml).toContain('Terms of Service');
    expect(termsHtml).toContain('Back to Sign Up');

    const privacyHtml = renderToStaticMarkup(
      <MemoryRouter>
        <PrivacyPage />
      </MemoryRouter>,
    );
    expect(privacyHtml).toContain('Privacy Policy');

    const notFoundHtml = renderToStaticMarkup(
      <MemoryRouter>
        <NotFoundPage />
      </MemoryRouter>,
    );
    expect(notFoundHtml).toContain('404');
    expect(notFoundHtml).toContain('Page not found');
    expect(notFoundHtml).toContain('Back to Home');
  });

  it('removes dead /forgot-password link from LoginForm', () => {
    const store = configureStore({
      reducer: {
        auth: () => ({ isLoading: false, error: null }),
      },
    });
    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter>
          <LoginForm />
        </MemoryRouter>
      </Provider>,
    );
    expect(html).not.toContain('/forgot-password');
    expect(html).toContain('Settings');
  });

  it('renders live notifications from Redux state', async () => {
    vi.stubGlobal('localStorage', {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {},
    });
    const store = configureStore({
      reducer: {
        notifications: () => ({
          notifications: [
            {
              id: 'n1',
              type: 'issue_update',
              title: 'Pothole status updated',
              message: 'Marked in progress by road engineer',
              isRead: false,
              priority: 'medium',
              createdAt: '2026-12-21T10:00:00Z',
              actionUrl: '/dashboard/issues/abc',
            },
          ],
          unreadCount: 1,
          isLoading: false,
          error: null,
        }),
      },
    });

    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter>
          <Notifications />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('Pothole status updated');
    expect(html).toContain('1 unread notification');
    expect(html).toContain('/dashboard/issues/abc');
  });

  it('returns map-specific geolocation errors without "drop a pin"', () => {
    const msg = getGeolocationErrorMessage({ code: 1 }, 'map');
    expect(msg).not.toContain('drop a pin');
    expect(msg).toContain('Search');
  });

  it('does not recurse when /auth/token/refresh/ itself returns 401', async () => {
    const removeSpy = vi.fn();
    vi.stubGlobal('localStorage', {
      getItem: (k: string) => (k === 'refreshToken' ? 'stale-refresh' : null),
      setItem: () => {},
      removeItem: removeSpy,
    });

    const apiClient = (await import('../services/realApi')).default;
    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockRejectedValue({
        response: { status: 401 },
        config: { url: '/auth/token/refresh/' },
      });

    const handlers = (
      apiClient.interceptors.response as unknown as {
        handlers: Array<{ rejected: (err: unknown) => Promise<unknown> }>;
      }
    ).handlers;
    const rejectedHandler = handlers[0].rejected;

    await expect(
      rejectedHandler({
        response: { status: 401 },
        config: { url: '/auth/me/', headers: {} },
      }),
    ).rejects.toBeDefined();

    expect(postSpy).toHaveBeenCalledTimes(1);
    expect(removeSpy).toHaveBeenCalledWith('token');
    expect(removeSpy).toHaveBeenCalledWith('refreshToken');

    postSpy.mockRestore();
  });
});
