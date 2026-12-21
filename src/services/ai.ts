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
  match_type?: 'text' | 'nearby_category';
  distance_m: number;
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

export interface SuggestReportPayload {
  title: string;
  description: string;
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
};
