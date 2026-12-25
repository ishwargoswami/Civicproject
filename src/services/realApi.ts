import apiClient from './apiClient';
import type {
  AreaParams,
  CreatedIssue,
  Issue,
  IssueComment,
  IssueDetail,
  IssueListParams,
  IssueStats,
  Page,
  StatusHistoryEntry,
  TrackRecord,
  Verification,
} from '../types/issue';
import { formatSpot, isSpotPhoto, type SpotPhoto } from '../utils/spotPhoto';

/** Drops empty values and "all", which mean "no filter" on the screens. */
export function cleanParams(params: object): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) => value !== undefined && value !== null && value !== '' && value !== 'all',
    ),
  );
}

export function toFormData(fields: Record<string, unknown>): FormData {
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (isSpotPhoto(value)) {
      form.append(key, value.file);
      form.append('photo_spot', formatSpot(value.spot));
    } else if (value instanceof Blob) form.append(key, value);
    else if (value !== undefined && value !== null && value !== '') form.append(key, String(value));
  }
  return form;
}

export const authAPI = {
  login: (credentials: { email: string; password: string }) =>
    apiClient.post('/auth/login/', credentials),

  register: (data: { email: string; password: string; firstName: string; lastName: string }) =>
    apiClient.post('/auth/register/', {
      email: data.email,
      password: data.password,
      password_confirm: data.password,
      first_name: data.firstName,
      last_name: data.lastName,
    }),

  getCurrentUser: () => apiClient.get('/auth/me/'),

  logout: (refresh: string) => apiClient.post('/auth/logout/', { refresh }),

  sendOTP: (email: string) => apiClient.post('/auth/otp/send/', { email }),

  verifyOTP: (email: string, code: string) =>
    apiClient.post('/auth/otp/verify/', { email, otp_code: code }),

  requestPasswordReset: (email: string) => apiClient.post('/auth/password/reset/', { email }),

  confirmPasswordReset: (email: string, code: string, newPassword: string) =>
    apiClient.post('/auth/password/reset/confirm/', {
      email,
      otp_code: code,
      new_password: newPassword,
    }),
};

export interface NewIssue {
  title: string;
  description: string;
  category: string;
  priority: string;
  location: {
    latitude: number | null;
    longitude: number | null;
    accuracy_m?: number | null;
    area?: string;
    address: string;
  };
  images: SpotPhoto[];
}

export const issuesAPI = {
  getIssues: (params: IssueListParams = {}) =>
    apiClient.get<Page<Issue>>('/issues/', { params: cleanParams(params) }),

  getIssue: (id: string) => apiClient.get<IssueDetail>(`/issues/${id}/`),

  trackIssue: (code: string) =>
    apiClient.get<IssueDetail>(`/issues/track/${encodeURIComponent(code)}/`),

  getStats: (area: AreaParams = {}) =>
    apiClient.get<IssueStats>('/issues/stats/', { params: area }),

  getAround: (point: { lat: number; lng: number }) =>
    apiClient.get<{ radius: number; count: number }>('/issues/around/', { params: point }),

  getRecords: (area: AreaParams = {}) =>
    apiClient.get<TrackRecord>('/issues/records/', { params: area }),

  /** Every step along the chain answers with the issue as it is afterwards. */
  moveChain: (
    id: string,
    action:
      | 'forward' | 'start' | 'finish' | 'send-back' | 'delay' | 'remind' | 'record-step' | 'fixed',
    fields: Record<string, unknown>,
  ) => apiClient.post<IssueDetail>(`/issues/${id}/${action}/`, toFormData(fields)),

  makeReplyLink: (id: string) =>
    apiClient.post<{ key: string; expires_at: string }>(`/issues/${id}/reply-link/`),

  cancelReplyLink: (id: string) => apiClient.delete(`/issues/${id}/reply-link/`),

  createIssue: (
    { location, images, ...fields }: NewIssue,
    { submissionKey, ...config }: { submissionKey?: string; sendAs?: 'guest' | 'account'; timeout?: number } = {},
  ) => {
    const { latitude, longitude, accuracy_m, area, address } = location;
    const hasPin =
      Number.isFinite(latitude) &&
      Number.isFinite(longitude) &&
      !(latitude === 0 && longitude === 0);
    const form = toFormData({
      ...fields,
      latitude: hasPin ? latitude : null,
      longitude: hasPin ? longitude : null,
      accuracy_m: hasPin && Number.isFinite(accuracy_m) ? accuracy_m : null,
      area: area?.trim(),
      address,
      submission_key: submissionKey,
    });
    images.forEach(({ file, spot }) => {
      form.append('images', file);
      form.append('photo_spot', formatSpot(spot));
    });
    return apiClient.post<CreatedIssue>('/issues/', form, config);
  },

  updateIssue: (id: string, changes: { priority: string }) =>
    apiClient.patch(`/issues/${id}/`, changes),

  deleteIssue: (id: string) => apiClient.delete(`/issues/${id}/`),

  support: (id: string) =>
    apiClient.post<{ supported: boolean; supporter_count: number }>(`/issues/${id}/support/`),

  unsupport: (id: string) =>
    apiClient.delete<{ supported: boolean; supporter_count: number }>(`/issues/${id}/support/`),

  getTimeline: (id: string) => apiClient.get<StatusHistoryEntry[]>(`/issues/${id}/timeline/`),

  getVerifications: (id: string) =>
    apiClient.get<Verification[]>(`/issues/${id}/verifications/`),

  verify: (id: string, answer: { actually_fixed: boolean; photo: SpotPhoto | null; note?: string }) =>
    apiClient.post<{ message: string; issue: IssueDetail }>(
      `/issues/${id}/verify/`,
      toFormData(answer),
    ),

  updateStatus: (id: string, change: { status: string; note?: string; after_photo: SpotPhoto | null }) =>
    apiClient.post<{ issue: IssueDetail }>(`/issues/${id}/update_status/`, toFormData(change)),

  setOfficialReference: (id: string, reference: string) =>
    apiClient.post<IssueDetail>(`/issues/${id}/official-reference/`, {
      official_token: reference,
    }),

  claim: (id: string) => apiClient.post<IssueDetail>(`/issues/${id}/claim/`),

  getNearby: (params: { lat: number; lng: number; category: string }) =>
    apiClient.get<Page<Issue & { distance_m: number }>>('/issues/nearby/', { params }),

  getComments: (id: string, page: number) =>
    apiClient.get<Page<IssueComment>>(`/issues/${id}/comments/`, { params: { page } }),

  addComment: (id: string, content: string) =>
    apiClient.post<IssueComment>(`/issues/${id}/add_comment/`, { content }),
};

export type LinkAnswer = 'started' | 'done';

export interface LinkedReport {
  issue: Issue;
  /** What the holder of the link may say now. Empty when there is nothing to answer. */
  answers: LinkAnswer[];
}

/** For somebody without an account who got a private link. The key goes in a header only. */
export const replyAPI = {
  open: (key: string) =>
    apiClient.get<LinkedReport>('/issues/reply/', { headers: { 'X-Reply-Key': key } }),
  answer: (key: string, fields: { answer: LinkAnswer; note: string; photo: SpotPhoto | null }) =>
    apiClient.post<LinkedReport>('/issues/reply/', toFormData(fields), {
      headers: { 'X-Reply-Key': key },
    }),
};

export const notificationsAPI = {
  getNotifications: (limit: number) => apiClient.get('/notifications/', { params: { limit } }),
  markAsRead: (id: string) => apiClient.patch(`/notifications/${id}/read/`),
  markAllAsRead: () => apiClient.patch('/notifications/read-all/'),
  getSettings: () => apiClient.get<NotificationSettings>('/notifications/settings/'),
  getPushKey: () => apiClient.get<{ publicKey: string }>('/notifications/push/'),
  addPhone: (address: PushSubscriptionJSON) => apiClient.post('/notifications/push/', address),
  removePhone: (endpoint: string) =>
    apiClient.delete('/notifications/push/', { data: { endpoint } }),
  updateSettings: (settings: Partial<NotificationSettings>) =>
    apiClient.patch<NotificationSettings>('/notifications/settings/', settings),
};

export interface NotificationSettings {
  emailNotifications: boolean;
  issueUpdates: boolean;
}

export interface ContentReport {
  id: number;
  target_type: 'issue' | 'comment';
  issue_id: string;
  preview: string;
  author_name: string;
  can_suspend: boolean;
  reason_label: string;
  note: string;
  created_at: string;
}

export interface BlockedUser {
  user_id: number;
  name: string;
}

export const moderationAPI = {
  report: (body: { issue?: string; comment?: number; reason: string; note: string }) =>
    apiClient.post('/moderation/reports/', body),
  getQueue: (page: number) =>
    apiClient.get<Page<ContentReport>>('/moderation/reports/', { params: { page } }),
  decide: (id: number, action: 'hide' | 'dismiss' | 'suspend_author') =>
    apiClient.post(`/moderation/reports/${id}/decide/`, { action }),
  getBlocks: () => apiClient.get<Page<BlockedUser>>('/moderation/blocks/'),
  block: (userId: number) => apiClient.put(`/moderation/blocks/${userId}/`),
  unblock: (userId: number) => apiClient.delete(`/moderation/blocks/${userId}/`),
};

export default apiClient;
