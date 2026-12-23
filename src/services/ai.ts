import apiClient from './realApi';

export interface AIDuplicateMatch {
  id: string;
  short_ref: string;
  title: string;
  category: string;
  category_label: string;
  status: string;
  area: string;
  similarity_score: number;
  word_similarity?: number;
  char_similarity?: number;
  match_type?: 'text' | 'nearby_category';
  similarity_reasons?: string[];
  distance_m: number | null;
  supporter_count: number;
}

export interface AIPhotoWarning {
  code: string;
  message: string;
}

export interface AIRoutingSuggestion {
  matched: boolean;
  city: string | null;
  authority: string | null;
  department: string | null;
  source: string | null;
  source_label?: string | null;
  checked_date: string | null;
  note: string;
}

export interface AIPriorityPrediction {
  level: 'low' | 'medium' | 'high' | 'critical';
  label: string;
  confidence: number;
  low_confidence: boolean;
  reasons: string[];
  probabilities: Record<string, number>;
  model_version: string;
  human_override_allowed: boolean;
}

export interface AISuggestionResponse {
  decision_log_id: string;
  model_version: string;
  human_confirmation_required: boolean;
  category: {
    slug: string;
    label: string;
    confidence: number;
    low_confidence: boolean;
    reasons: string[];
    probabilities: Record<string, number>;
  };
  priority?: AIPriorityPrediction;
  language: {
    code: string;
    label: string;
  };
  text_suggestion: {
    title: string;
    description: string;
  };
  duplicates: AIDuplicateMatch[];
  photo_quality: {
    checked: boolean;
    valid_file: boolean;
    warnings: AIPhotoWarning[];
    metrics: {
      width: number;
      height: number;
      brightness: number;
      blur_score: number;
    } | null;
  };
  routing: AIRoutingSuggestion;
}

export interface IssuePriorityHintResponse {
  issue_id: string;
  current_priority: string;
  overridden_from_ai: boolean;
  supporter_count: number;
  human_override_allowed: boolean;
  prediction: AIPriorityPrediction;
}

export interface EscalationDraftResponse {
  issue_id: string;
  short_ref: string;
  language: 'en' | 'hi' | 'gu';
  language_label: string;
  model_version: string;
  subject: string;
  body: string;
  disclaimer: string;
  facts_used: {
    category: string;
    category_label: string;
    location: string;
    age_days: number;
    age_label: string;
    supporter_count: number;
    sla_status: string;
    sla_days: number;
    sla_due_at: string | null;
    authority: string | null;
    department: string | null;
    routing_source: string | null;
    assigned_to: string | null;
    official_token: string | null;
  };
}

export interface AIInsightsResponse {
  model_version: string;
  generated_at: string;
  window_days: number;
  has_data: boolean;
  empty_state_message: string | null;
  summary: {
    total_issues: number;
    open_issues: number;
    resolved_or_closed: number;
    breached_sla_count: number;
    at_risk_sla_count: number;
    total_supporters: number;
  };
  category_trends: Array<{
    slug: string;
    name: string;
    color: string;
    sla_days: number;
    total: number;
    open_count: number;
    recent_count: number;
    previous_count: number;
    delta: number;
    trend: 'rising' | 'falling' | 'stable' | 'no_data';
  }>;
  locality_hotspots: Array<{
    locality: string;
    open_count: number;
    total_count: number;
    breached_count: number;
    total_supporters: number;
    top_category: string;
    top_category_label: string;
  }>;
  unspecified_area_count: number;
  sla_breach_risk: {
    counts: {
      breached: number;
      high_risk: number;
      watch: number;
      on_track: number;
    };
    at_risk_issues: Array<{
      id: string;
      short_ref: string;
      title: string;
      category: string;
      category_label: string;
      priority: string;
      status: string;
      area: string;
      supporter_count: number;
      sla_due_at: string;
      hours_remaining: number;
      risk_level: 'breached' | 'high_risk' | 'watch' | 'on_track';
    }>;
  };
  note: string;
}

export interface SuggestReportPayload {
  title: string;
  description: string;
  category?: string;
  supporter_count?: number;
  area?: string;
  address?: string;
  latitude?: number | null;
  longitude?: number | null;
  photo?: File | null;
}

export const aiAPI = {
  suggestReport: async (
    payload: SuggestReportPayload,
    signal?: AbortSignal,
  ): Promise<AISuggestionResponse> => {
    if (payload.photo) {
      const formData = new FormData();
      formData.append('title', payload.title);
      formData.append('description', payload.description);
      if (payload.category) formData.append('category', payload.category);
      if (payload.supporter_count != null) {
        formData.append('supporter_count', String(payload.supporter_count));
      }
      if (payload.area) formData.append('area', payload.area);
      if (payload.address) formData.append('address', payload.address);
      if (payload.latitude != null && payload.longitude != null) {
        formData.append('latitude', String(payload.latitude));
        formData.append('longitude', String(payload.longitude));
      }
      formData.append('photo', payload.photo);

      const response = await apiClient.post<AISuggestionResponse>(
        '/ai/suggest-report/',
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          signal,
        },
      );
      return response.data;
    }

    const body: Record<string, unknown> = {
      title: payload.title,
      description: payload.description,
      area: payload.area || '',
      address: payload.address || '',
    };
    if (payload.category) body.category = payload.category;
    if (payload.supporter_count != null) body.supporter_count = payload.supporter_count;
    if (payload.latitude != null && payload.longitude != null) {
      body.latitude = payload.latitude;
      body.longitude = payload.longitude;
    }

    const response = await apiClient.post<AISuggestionResponse>(
      '/ai/suggest-report/',
      body,
      { signal },
    );
    return response.data;
  },

  submitDecisionFeedback: async (decisionLogId: string, accepted: boolean) => {
    const response = await apiClient.post(
      `/ai/decisions/${decisionLogId}/feedback/`,
      { accepted },
    );
    return response.data;
  },

  getIssuePriorityHint: async (issueId: string): Promise<IssuePriorityHintResponse> => {
    const response = await apiClient.get<IssuePriorityHintResponse>(
      `/ai/issues/${issueId}/priority-hint/`,
    );
    return response.data;
  },

  generateEscalationDraft: async (
    issueId: string,
    language: 'en' | 'hi' | 'gu' = 'en',
  ): Promise<EscalationDraftResponse> => {
    const response = await apiClient.post<EscalationDraftResponse>(
      `/ai/issues/${issueId}/escalation-draft/`,
      { language },
    );
    return response.data;
  },

  getInsights: async (days = 30): Promise<AIInsightsResponse> => {
    const response = await apiClient.get<AIInsightsResponse>('/ai/insights/', {
      params: { days },
    });
    return response.data;
  },
};
