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
  assignToMe: (issueId: string) => apiClient.post(`/auth/officials/issues/${issueId}/assign/`),
};
