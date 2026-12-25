import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { guestKeyForUrl } from '../utils/guestReports';

// Production sets VITE_API_BASE_URL; localhost is only the development fallback.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

declare module 'axios' {
  interface AxiosRequestConfig {
    /** 'guest' leaves the account out. 'account' never falls back to being a guest. */
    sendAs?: 'guest' | 'account';
  }
}

type RetriableConfig = InternalAxiosRequestConfig & { _retry?: boolean };

const apiClient = axios.create({ baseURL: API_BASE_URL });

let onSessionEnded: () => void = () => {};

/** The store registers here, so this file does not depend on Redux. */
export function setSessionEndedHandler(handler: () => void) {
  onSessionEnded = handler;
}

export function saveSession(token: string, refresh: string) {
  localStorage.setItem('token', token);
  localStorage.setItem('refreshToken', refresh);
}

export function clearSession() {
  localStorage.removeItem('token');
  localStorage.removeItem('refreshToken');
}

/** Whose session this phone holds. Works without internet, unlike asking the server. */
export function sessionUserId(): number | null {
  try {
    const claims = (localStorage.getItem('token') ?? '').split('.')[1];
    const id = Number(JSON.parse(atob(claims.replace(/-/g, '+').replace(/_/g, '/'))).user_id);
    return Number.isInteger(id) ? id : null;
  } catch {
    return null;
  }
}

apiClient.interceptors.request.use((config) => {
  const token = config.sendAs === 'guest' ? null : localStorage.getItem('token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  const guestKey = guestKeyForUrl(config.url);
  if (guestKey) config.headers['X-Report-Key'] = guestKey;
  return config;
});

let refreshing: Promise<string> | null = null;

async function requestNewToken(): Promise<string> {
  const used = localStorage.getItem('refreshToken');
  try {
    const { data } = await apiClient.post('/auth/token/refresh/', { refresh: used });
    // The server replaces the refresh token each time; the old one stops working.
    saveSession(data.access, data.refresh ?? used);
    return data.access;
  } catch (error) {
    // Another tab may have refreshed first and made our token invalid.
    const current = localStorage.getItem('refreshToken');
    const token = localStorage.getItem('token');
    if (current && token && current !== used) return token;
    throw error;
  }
}

/** Requests that fail together share one refresh. */
function refreshToken(): Promise<string> {
  refreshing ??= requestNewToken().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

const NEVER_REFRESH = ['/auth/login/', '/auth/register/', '/auth/token/refresh/', '/auth/logout/'];

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined;
    const isOurs = NEVER_REFRESH.some((path) => config?.url?.includes(path));
    if (error.response?.status !== 401 || !config || config._retry || isOurs) {
      throw error;
    }
    config._retry = true;

    if (localStorage.getItem('refreshToken')) {
      try {
        await refreshToken();
        return await apiClient(config);
      } catch (refreshError) {
        // Without a clear "no" from the server (offline, 500) the session may be fine.
        if ((refreshError as AxiosError).response?.status !== 401) throw refreshError;
      }
    }

    const hadToken = Boolean(localStorage.getItem('token'));
    clearSession();
    onSessionEnded();
    // Reading issues and reporting are public, so try again as a guest.
    if (hadToken && config.sendAs !== 'account' && !config.url?.startsWith('/auth/')) {
      delete config.headers.Authorization;
      return apiClient(config);
    }
    throw error;
  },
);

export default apiClient;
