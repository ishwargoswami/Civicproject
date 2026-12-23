import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import IssueAIPanel from './IssueAIPanel';
import type {
  EscalationDraftResponse,
  IssuePriorityHintResponse,
} from '../../services/ai';

const SAMPLE_HINT: IssuePriorityHintResponse = {
  issue_id: '11111111-1111-1111-1111-111111111111',
  current_priority: 'medium',
  overridden_from_ai: true,
  supporter_count: 6,
  human_override_allowed: true,
  prediction: {
    level: 'high',
    label: 'High',
    confidence: 0.88,
    low_confidence: false,
    reasons: [
      'Matched high severity cue: "overflowing"',
      'Strong citizen backing: 6 supporters (+high urgency)',
    ],
    probabilities: { low: 0.02, medium: 0.08, high: 0.88, critical: 0.02 },
    model_version: 'priority-hybrid-v1.0',
    human_override_allowed: true,
  },
};

const SAMPLE_DRAFT: EscalationDraftResponse = {
  issue_id: '11111111-1111-1111-1111-111111111111',
  short_ref: 'Issue #11111111',
  language: 'en',
  language_label: 'English',
  model_version: 'escalation-template-v1.0',
  subject: 'Civic Issue Escalation (Issue #11111111): Garbage — Overflowing bin',
  body: 'To,\nGandhinagar Municipal Corporation (GMC)\n\nOfficial reference token: Not yet issued',
  disclaimer:
    'Generated strictly from live database fields; no officer name or token was invented. Review, copy, and submit manually.',
  facts_used: {
    category: 'garbage',
    category_label: 'Garbage',
    location: 'Sector 21 Gandhinagar',
    age_days: 3,
    age_label: '3 days',
    supporter_count: 6,
    sla_status: 'breached',
    sla_days: 2,
    sla_due_at: '2026-12-20T00:00:00Z',
    authority: 'Gandhinagar Municipal Corporation (GMC)',
    department: 'GMC Solid Waste Management & Sanitation Branch',
    routing_source: 'https://gandhinagarmunicipal.com/',
    assigned_to: null,
    official_token: null,
  },
};

describe('IssueAIPanel', () => {
  it('renders priority advisory, human override selector, and grounded escalation draft', () => {
    const html = renderToStaticMarkup(
      <IssueAIPanel
        issueId={SAMPLE_HINT.issue_id}
        currentPriority="medium"
        canOverridePriority={true}
        initialPriorityHint={SAMPLE_HINT}
        initialDraft={SAMPLE_DRAFT}
      />,
    );

    expect(html).toContain('priority-hybrid-v1.0');
    expect(html).toContain('High');
    expect(html).toContain('Overridden to medium');
    expect(html).toContain('Override Priority:');
    expect(html).toContain('Save Priority');
    expect(html).toContain('Escalation Draft Generator');
    expect(html).toContain('Gandhinagar Municipal Corporation (GMC)');
    expect(html).toContain('Not yet issued');
    expect(html).toContain('submit manually');
  });

  it('hides priority override controls when user is not reporter or official', () => {
    const html = renderToStaticMarkup(
      <IssueAIPanel
        issueId={SAMPLE_HINT.issue_id}
        currentPriority="high"
        canOverridePriority={false}
        initialPriorityHint={SAMPLE_HINT}
      />,
    );

    expect(html).toContain('AI Priority Assessment');
    expect(html).not.toContain('Save Priority');
  });
});
