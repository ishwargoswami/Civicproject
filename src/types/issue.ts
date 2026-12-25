export type IssueStatus =
  | 'reported'
  | 'assigned'
  | 'in_progress'
  | 'resolved'
  | 'reopened'
  | 'closed';

export type IssuePriority = 'low' | 'medium' | 'high' | 'critical';

export type HandoverStep = 'representative' | 'officer' | 'contractor';

/** One turn in the chain. `source: 'reporter'` is a citizen's word, not a fact. */
export interface Handover {
  id: number;
  step: HandoverStep;
  step_label: string;
  source: 'app' | 'reporter';
  holder: string;
  position: string;
  organization: number | null;
  note: string;
  started_at: string;
  target_at: string | null;
  delay_reason: string;
  expected_on: string | null;
  reminder_count: number;
  ended_at: string | null;
  outcome: '' | 'forwarded' | 'finished' | 'sent_back';
  repair_failed: boolean;
}

export type ChainAction =
  | 'take'
  | 'forward'
  | 'give_work'
  | 'start'
  | 'finish'
  | 'send_back'
  | 'delay'
  | 'remind'
  | 'record'
  | 'reply_link'
  | 'mark_fixed';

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
  with_now: Handover | null;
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
    photo_warning: '' | 'same_as_report' | 'used_before';
  };
  handovers: Handover[];
  queue: { position: number; total: number } | null;
  actions: ChainAction[];
  /** Only the reporter is told that a private reply link works, and until when. */
  reply_link_until: string | null;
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
  /** Said through the reporter's private link, so by nobody we have checked. */
  via_link: boolean;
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

/** A place and a distance in km. Empty means the whole country. */
export interface AreaParams {
  lat?: number;
  lng?: number;
  radius?: number;
}

export interface TrackFigures {
  done: number;
  waiting: number;
  late_now: number;
  average_days: number | null;
  on_time_percent: number | null;
  repairs_failed: number | null;
}

export interface TrackRecord {
  enough_turns: number;
  steps: (TrackFigures & { step: HandoverStep; label: string })[];
  people: (TrackFigures & { id: number; name: string; position: string; step: HandoverStep })[];
  organizations: (TrackFigures & { id: number; name: string })[];
}

export interface IssueListParams extends AreaParams {
  organization?: string;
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
