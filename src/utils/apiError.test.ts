import { describe, expect, it } from 'vitest';
import { getApiErrorMessage } from './apiError';

describe('getApiErrorMessage', () => {
  it('never returns raw JSON for DRF field errors', () => {
    const error = {
      response: {
        status: 400,
        data: { email: ['A user with this email already exists.'] },
      },
    };
    const message = getApiErrorMessage(error, 'fallback');
    expect(message).toContain('already exists');
    expect(message).not.toContain('{');
  });

  it('maps invalid credentials to a plain sentence', () => {
    const error = {
      response: {
        status: 400,
        data: { non_field_errors: ['Invalid credentials.'] },
      },
    };
    expect(getApiErrorMessage(error, 'fallback')).toBe(
      'Incorrect email or password. Please check and try again.',
    );
  });

  it('uses backend message when present', () => {
    const error = {
      response: { status: 400, data: { message: 'Please verify your email with the OTP first.' } },
    };
    expect(getApiErrorMessage(error, 'fallback')).toContain('OTP');
  });

  it('explains network failure instead of showing undefined', () => {
    expect(getApiErrorMessage(new Error('Network Error'), 'fallback')).toContain(
      'Could not reach the server',
    );
  });

  it('explains server errors', () => {
    const error = { response: { status: 500, data: {} } };
    expect(getApiErrorMessage(error, 'fallback')).toContain('our side');
  });
});
