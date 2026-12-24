export type IssueStatus =
  | 'reported'
  | 'assigned'
  | 'in_progress'
  | 'resolved'
  | 'reopened'
  | 'closed';

export type IssuePriority = 'low' | 'medium' | 'high' | 'critical';

export interface Issue {
  id: string;
  tracking_code: string;
  title: string;
  description: string;
  category: string;
  category_name: string;
  category_color: string;
  priority: IssuePriority;
  status: IssueStatus;
  before_photo: string | null;
  after_photo: string | null;
  images: { id: number; image: string; caption: string }[];
  latitude: string | null;
  longitude: string | null;
  accuracy_m: number | null;
  area: string;
  address: string;
  reported_by_name: string;
  assigned_to: number | null;
  assigned_to_name: string | null;
  sla_due_at: string | null;
  official_token: string;
  has_official_reference: boolean;
  supporter_count: number;
  comments_count: number;
  is_reporter: boolean;
  is_supported: boolean;
  is_hidden: boolean;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
}

export interface IssueDetail extends Issue {
  verification: {
    can_verify: boolean;
    has_verified: boolean;
    fixed: number;
    not_fixed: number;
  };
}

/** Returned once, when a report is filed. `guest_key` is only set for guests. */
export interface CreatedIssue extends IssueDetail {
  guest_key?: string;
}

export interface StatusHistoryEntry {
  id: number;
  from_status: IssueStatus | null;
  to_status: IssueStatus;
  actor_name: string;
  actor_role: string | null;
  note: string;
  created_at: string;
}

export interface Verification {
  id: number;
  user_name: string;
  actually_fixed: boolean;
  photo: string | null;
  note: string;
  created_at: string;
}

export interface IssueComment {
  id: number;
  content: string;
  user: number;
  user_name: string;
  parent: number | null;
  replies: IssueComment[];
  created_at: string;
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface IssueStats {
  total_issues: number;
  open_issues: number;
  in_progress_issues: number;
  resolved_issues: number;
  confirmed_fixes: number;
  average_days_to_fix: number | null;
}

export interface IssueListParams {
  page?: number;
  page_size?: number;
  category?: string;
  status?: string;
  priority?: string;
  area?: string;
  search?: string;
  mine?: boolean;
  ordering?: string;
}
