/**
 * Convert any API failure into one human-readable sentence.
 *
 * The backend returns several error shapes ({message}, {detail},
 * {error}, DRF field errors like {email: ["..."]}, non_field_errors).
 * Users must never see raw JSON — that was a live-QA finding.
 */
export function getApiErrorMessage(error: unknown, fallback: string): string {
  const data = (error as { response?: { data?: unknown } })?.response?.data;

  if (typeof data === 'string' && data.trim() && !data.trim().startsWith('{')) {
    return data;
  }

  if (data && typeof data === 'object') {
    const record = data as Record<string, unknown>;
    for (const key of ['message', 'detail', 'error']) {
      const value = record[key];
      if (typeof value === 'string' && value.trim()) return value;
    }
    const nonField = record['non_field_errors'];
    if (Array.isArray(nonField) && typeof nonField[0] === 'string') {
      return friendlyAuthMessage(nonField[0]);
    }
    // DRF field errors: {email: ["A user with this email already exists."]}
    for (const [field, value] of Object.entries(record)) {
      if (Array.isArray(value) && typeof value[0] === 'string') {
        return friendlyFieldMessage(field, value[0]);
      }
      if (typeof value === 'string' && value.trim()) return value;
    }
  }

  const status = (error as { response?: { status?: number } })?.response?.status;
  if (status === 401) return 'Your session has expired. Please sign in again.';
  if (status === 403) return 'You do not have permission to do that.';
  if (status === 404) return 'We could not find what you were looking for.';
  if (status && status >= 500) {
    return 'Something went wrong on our side. Please try again in a moment.';
  }
  if (!status) {
    return 'Could not reach the server. Check your connection and try again.';
  }
  return fallback;
}

function friendlyAuthMessage(message: string): string {
  if (/invalid credentials/i.test(message)) {
    return 'Incorrect email or password. Please check and try again.';
  }
  return message;
}

function friendlyFieldMessage(field: string, message: string): string {
  if (/already exists/i.test(message)) {
    return 'An account with this email already exists. Please sign in instead.';
  }
  const label = field.replace(/_/g, ' ');
  return message.toLowerCase().includes(label)
    ? message
    : `${label[0].toUpperCase()}${label.slice(1)}: ${message}`;
}
