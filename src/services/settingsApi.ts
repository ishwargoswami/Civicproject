import type { UserProfile, UserProfileUpdate } from '../types/settings';
import apiClient from './apiClient';

export const settingsAPI = {
  getProfile: () => apiClient.get<UserProfile>('/auth/profile/'),

  updateProfile: ({ avatar, ...fields }: UserProfileUpdate) => {
    if (!avatar) return apiClient.patch<UserProfile>('/auth/profile/', fields);
    const form = new FormData();
    Object.entries(fields).forEach(([key, value]) => form.append(key, value ?? ''));
    form.append('avatar', avatar);
    return apiClient.patch<UserProfile>('/auth/profile/', form);
  },

  /** Signs out every other device and returns a fresh session for this one. */
  changePassword: (current: string, next: string) =>
    apiClient.post<{ token: string; refresh: string; message: string }>('/auth/password/change/', {
      current_password: current,
      new_password: next,
      new_password_confirm: next,
    }),
};
