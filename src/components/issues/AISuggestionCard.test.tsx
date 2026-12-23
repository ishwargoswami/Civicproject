import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import AISuggestionCard from './AISuggestionCard';
import type { AISuggestionResponse } from '../../services/ai';

const SAMPLE_SUGGESTION: AISuggestionResponse = {
  decision_log_id: '11111111-1111-1111-1111-111111111111',
  model_version: 'tfidf-logreg-v1.0',
  human_confirmation_required: true,
  category: {
    slug: 'garbage',
    label: 'Garbage',
    confidence: 0.89,
    low_confidence: false,
    reasons: ['कचरा', 'कूड़ादान'],
    probabilities: { garbage: 0.89, road_pothole: 0.05, water_drainage: 0.04, streetlight: 0.02 },
  },
  priority: {
    level: 'high',
    label: 'High',
    confidence: 0.84,
    low_confidence: false,
    reasons: ['Matched high severity cue: "बदबू"', 'Category urgency baseline: Garbage (2-day SLA target)'],
    probabilities: { low: 0.04, medium: 0.12, high: 0.84, critical: 0.0 },
    model_version: 'priority-hybrid-v1.0',
    human_override_allowed: true,
  },
  language: { code: 'hi', label: 'Hindi' },
  text_suggestion: {
    title: 'Overflowing Garbage Outside Market',
    description: 'कूड़ादान भर गया है और कचरा फैल रहा है',
  },
  duplicates: [
    {
      id: '22222222-2222-2222-2222-222222222222',
      short_ref: 'Issue #22222222',
      title: 'Overflowing dustbin near Sector 21 market',
      category: 'garbage',
      category_label: 'Garbage',
      status: 'reported',
      area: 'Sector 21 Gandhinagar',
      similarity_score: 0.64,
      match_type: 'text',
      similarity_reasons: ['Shared keywords: market, sector', 'Spelling variant match (char n-gram): gaddha ~ gadda'],
      distance_m: 140,
      supporter_count: 3,
    },
  ],
  photo_quality: {
    checked: true,
    valid_file: true,
    warnings: [
      { code: 'blurry', message: 'Photo may be blurry. Holding steady can help officials inspect it.' },
    ],
    metrics: { width: 800, height: 600, brightness: 120, blur_score: 14.2 },
  },
  routing: {
    matched: true,
    city: 'Gandhinagar',
    authority: 'Gandhinagar Municipal Corporation (GMC)',
    department: 'GMC Solid Waste Management & Sanitation Branch',
    source: 'https://gandhinagarmunicipal.com/',
    checked_date: '2026-12-21',
    note: 'Suggested from public municipal department table; citizen/official review still applies.',
  },
};

describe('AISuggestionCard', () => {
  it('renders category, reason cues, language, duplicate Support link, photo warning, and GMC routing', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AISuggestionCard
          suggestion={SAMPLE_SUGGESTION}
          isLoading={false}
          error=""
          currentTitle=""
          onAccept={vi.fn()}
          onDismiss={vi.fn()}
        />
      </MemoryRouter>,
    );

    expect(html).toContain('Advisory only');
    expect(html).toContain('tfidf-logreg-v1.0');
    expect(html).toContain('Garbage');
    expect(html).toContain('89% match');
    expect(html).toContain('Suggested Priority (Editable)');
    expect(html).toContain('High');
    expect(html).toContain('84% confidence');
    expect(html).toContain('Hindi');
    expect(html).toContain('Possible nearby duplicate within 500m');
    expect(html).toContain('Spelling variant match (char n-gram): gaddha ~ gadda');
    expect(html).toContain('/dashboard/issues/22222222-2222-2222-2222-222222222222');
    expect(html).toContain('Support theirs');
    expect(html).toContain('Photo may be blurry');
    expect(html).toContain('GMC Solid Waste Management');
    expect(html).toContain('Accept Suggestion');
    expect(html).toContain('Dismiss');
  });

  it('honestly renders unmatched routing without inventing contacts', () => {
    const unmatched: AISuggestionResponse = {
      ...SAMPLE_SUGGESTION,
      duplicates: [],
      photo_quality: { checked: false, valid_file: true, warnings: [], metrics: null },
      routing: {
        matched: false,
        city: null,
        authority: null,
        department: null,
        source: null,
        checked_date: null,
        note: 'Area is outside the verified Gandhinagar/Ahmedabad routing table; department assignment remains manual.',
      },
    };

    const html = renderToStaticMarkup(
      <MemoryRouter>
        <AISuggestionCard
          suggestion={unmatched}
          isLoading={false}
          error=""
          currentTitle="Pothole"
          onAccept={vi.fn()}
          onDismiss={vi.fn()}
        />
      </MemoryRouter>,
    );

    expect(html).toContain('outside the verified Gandhinagar/Ahmedabad routing table');
    expect(html).not.toContain('Officer');
  });
});
