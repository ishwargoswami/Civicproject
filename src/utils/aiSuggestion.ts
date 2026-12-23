import type { AISuggestionResponse } from '../services/ai';

export interface IssueDraftFormState {
  title: string;
  description: string;
  category: string;
  priority: string;
  location: {
    latitude: number | null;
    longitude: number | null;
    accuracy_m: number | null;
    area: string;
    address: string;
  };
}

/**
 * Apply an accepted AI suggestion without silently overwriting citizen edits.
 * - Updates category and advisory priority (citizen can still override either field)
 * - Fills empty title/description from suggestion hints
 * - Preserves existing non-empty user title/description and location fields
 */
export function applySuggestionToForm(
  prev: IssueDraftFormState,
  suggestion: AISuggestionResponse,
): IssueDraftFormState {
  return {
    ...prev,
    category: suggestion.category.slug || prev.category,
    priority: suggestion.priority?.level || prev.priority,
    title: prev.title.trim() ? prev.title : suggestion.text_suggestion.title || prev.title,
    description: prev.description.trim()
      ? prev.description
      : suggestion.text_suggestion.description || prev.description,
  };
}
