import { describe, expect, it } from 'vitest';
import { applySuggestionToForm, IssueDraftFormState } from './aiSuggestion';
import type { AISuggestionResponse } from '../services/ai';

const BASE_FORM: IssueDraftFormState = {
  title: '',
  description: 'साफ नहीं हुआ कचरा फैल रहा है',
  category: 'road_pothole',
  priority: 'medium',
  location: {
    latitude: 23.2156,
    longitude: 72.6369,
    accuracy_m: null,
    area: 'Sector 21 Gandhinagar',
    address: 'Sector 21 Market',
  },
};

const SUGGESTION: AISuggestionResponse = {
  decision_log_id: 'log-1',
  model_version: 'tfidf-logreg-v1.0',
  human_confirmation_required: true,
  category: {
    slug: 'garbage',
    label: 'Garbage',
    confidence: 0.91,
    low_confidence: false,
    reasons: ['कचरा'],
    probabilities: {},
  },
  priority: {
    level: 'high',
    label: 'High',
    confidence: 0.86,
    low_confidence: false,
    reasons: ['Matched high severity cue'],
    probabilities: {},
    model_version: 'priority-hybrid-v1.0',
    human_override_allowed: true,
  },
  language: { code: 'hi', label: 'Hindi' },
  text_suggestion: {
    title: 'Overflowing Garbage Near Sector 21 Market',
    description: 'Cleaned description',
  },
  duplicates: [],
  photo_quality: { checked: false, valid_file: true, warnings: [], metrics: null },
  routing: {
    matched: true,
    city: 'Gandhinagar',
    authority: 'GMC',
    department: 'GMC Solid Waste Management & Sanitation Branch',
    source: 'https://gandhinagarmunicipal.com/',
    checked_date: '2026-12-21',
    note: '',
  },
};

describe('applySuggestionToForm', () => {
  it('sets suggested category and priority and populates blank title without overwriting existing description', () => {
    const next = applySuggestionToForm(BASE_FORM, SUGGESTION);
    expect(next.category).toBe('garbage');
    expect(next.priority).toBe('high');
    expect(next.title).toBe('Overflowing Garbage Near Sector 21 Market');
    expect(next.description).toBe('साफ नहीं हुआ कचरा फैल रहा है');
    expect(next.location.area).toBe('Sector 21 Gandhinagar');
  });

  it('never overwrites non-empty citizen-entered title when accepting suggestion', () => {
    const withTitle: IssueDraftFormState = {
      ...BASE_FORM,
      title: 'My Custom Title Stays Intact',
    };
    const next = applySuggestionToForm(withTitle, SUGGESTION);
    expect(next.category).toBe('garbage');
    expect(next.title).toBe('My Custom Title Stays Intact');
  });
});
