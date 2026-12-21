import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

describe('RegisterForm security gate', () => {
  it('renders citizen-only signup with no role select or official option', async () => {
    vi.stubGlobal('localStorage', {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {},
    });
    const { default: RegisterForm } = await import('./RegisterForm');

    const store = configureStore({
      reducer: {
        auth: () => ({
          isLoading: false,
          error: null,
          otpSent: false,
          otpVerified: false,
          pendingEmail: null,
          registrationStep: 'form',
          pendingRegistrationData: null,
        }),
      },
    });

    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter initialEntries={['/register']}>
          <RegisterForm />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('Create your account');
    expect(html).not.toContain('<select');
    expect(html).not.toContain('name="role"');
    expect(html).not.toContain('Government Official');
    expect(html).not.toContain('Officials require verification');
  });
});
