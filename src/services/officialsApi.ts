import type { Issue, Page } from '../types/issue';
import apiClient from './apiClient';

export interface OfficialStats {
  total: number;
  waiting: number;
  in_progress: number;
  awaiting_confirmation: number;
  closed: number;
  overdue: number;
  unassigned: number;
  area_name: string;
  average_days_to_fix: number | null;
  department_name: string;
  position: string;
}

export interface OfficialActivity {
  id: number;
  issue: string;
  issue_title: string;
  description: string;
  user_name: string;
  created_at: string;
}

interface HolderOption {
  id: number;
  name: string;
  detail: string;
}

export interface HandoverOptions {
  officials: HolderOption[];
  organizations: HolderOption[];
}

export type JoinKind = 'representative' | 'officer' | 'contractor' | 'city_team';

export interface NewJoinRequest {
  kind: JoinKind;
  position: string;
  organization_name: string;
  proof: string;
  area_name: string;
  area_latitude: number;
  area_longitude: number;
  area_radius_km: number;
}

export interface JoinRequest extends NewJoinRequest {
  id: number;
  kind_label: string;
  status: 'waiting' | 'approved' | 'rejected';
  note: string;
  created_at: string;
}

/** With what an administrator needs to check somebody. */
export interface JoinRequestToReview extends JoinRequest {
  name: string;
  email: string;
  phone: string | null;
  joins_existing: boolean;
}

export type OfficialQueue = 'assigned' | 'unassigned';

export const officialsAPI = {
  getStats: () => apiClient.get<OfficialStats>('/auth/officials/dashboard/stats/'),
  getQueue: (queue: OfficialQueue, page: number) =>
    apiClient.get<Page<Issue>>(`/auth/officials/${queue}-issues/`, {
      params: { page, page_size: 10 },
    }),
  getActivity: () => apiClient.get<Page<OfficialActivity>>('/auth/officials/recent-activities/'),
  getJobs: (page: number) =>
    apiClient.get<Page<Issue>>('/auth/officials/jobs/', { params: { page, page_size: 10 } }),
  getHandoverOptions: (issueId: string) =>
    apiClient.get<HandoverOptions>(`/auth/officials/issues/${issueId}/handover-options/`),
  getMyJoinRequest: () =>
    apiClient.get<{ request: JoinRequest | null }>('/auth/officials/join/'),
  askToJoin: (request: NewJoinRequest) =>
    apiClient.post<{ request: JoinRequest }>('/auth/officials/join/', request),
  getJoinRequests: (page: number) =>
    apiClient.get<Page<JoinRequestToReview>>('/auth/officials/join-requests/', {
      params: { page },
    }),
  decideJoinRequest: (id: number, action: 'approve' | 'reject', note: string) =>
    apiClient.post(`/auth/officials/join-requests/${id}/decide/`, { action, note }),
  assignToMe: (issueId: string) => apiClient.post(`/auth/officials/issues/${issueId}/assign/`),
};
