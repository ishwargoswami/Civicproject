import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it, vi } from 'vitest';

vi.hoisted(() => {
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {}, removeItem: () => {} });
});

import type { IssueDetail } from '../../types/issue';
import FixCheck from './FixCheck';

const html = (canVerify: boolean) =>
  renderToStaticMarkup(
    <FixCheck
      issue={{
        id: 'issue-1',
        status: 'resolved',
        verification: { can_verify: canVerify, has_verified: false, fixed: 0, not_fixed: 0 },
      } as unknown as IssueDetail}
      onDone={() => {}}
    />,
  );

describe('FixCheck', () => {
  it('asks in Hindi and in English', () => {
    const page = html(true);
    for (const text of ['Theek hua?', 'Is it really fixed?', 'Haan, ho gaya', 'Yes, it&#x27;s fixed',
      'Nahi, abhi nahi', 'No, not yet']) {
      expect(page).toContain(text);
    }
  });

  it('shows no answer buttons to someone who cannot answer', () => {
    expect(html(false)).not.toContain('<button');
  });
});
