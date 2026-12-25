import { renderToStaticMarkup } from 'react-dom/server';
import { Provider } from 'react-redux';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';

vi.hoisted(() => {
  vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {}, removeItem: () => {} });
});

import IssueTimeline from '../components/issues/IssueTimeline';
import { store } from '../store';
import { notificationPath, type Notification } from '../store/slices/notificationsSlice';
import type { StatusHistoryEntry } from '../types/issue';
import { replyMessage, replyUrl } from '../utils/share';
import Join from './Join';
import Reply from './Reply';

const html = (page: JSX.Element, path = '/') =>
  renderToStaticMarkup(
    <Provider store={store}>
      <MemoryRouter initialEntries={[path]}>{page}</MemoryRouter>
    </Provider>,
  );

describe('Pages for officials and contractors', () => {
  it('asks a visitor for an account before the form', () => {
    const page = html(<Join />);
    expect(page).toContain('For officials and contractors');
    expect(page).toContain('Create an account');
    expect(page).not.toContain('<form');
  });

  it('explains a private link that lost its key', () => {
    expect(html(<Reply />, '/reply')).toContain('This link is not complete');
    expect(html(<Reply />, '/reply#abc')).not.toContain('This link is not complete');
  });
});

describe('Private link', () => {
  it('keeps the key behind the # so that no server sees it', () => {
    const url = new URL(replyUrl('https://site.test', 'abc-1_2'));
    expect([url.pathname, url.search, url.hash]).toEqual(['/reply', '', '#abc-1_2']);
    expect(replyMessage({ title: 'Dark street', area: '' }, url.href)).toContain(
      'Dark street.\n\nYou can answer here without an account: https://site.test/reply#abc-1_2',
    );
  });

  it('never shows such an answer as the word of an official', () => {
    const entry: StatusHistoryEntry = {
      id: 1, from_status: 'reported', to_status: 'in_progress', actor_name: 'Citizen',
      actor_role: null, note: 'Team sent', via_link: true, created_at: '2026-12-25T10:00:00Z',
    };
    expect(html(<IssueTimeline history={[entry]} verifications={[]} />)).toContain(
      'through the private link, not a verified official',
    );
  });
});

describe('Notifications', () => {
  it('lead to the issue, to another page, or nowhere', () => {
    const base = { id: '1', issueId: null } as Notification;
    expect(notificationPath({ ...base, issueId: 'x' })).toBe('/dashboard/issues/x');
    expect(notificationPath({ ...base, data: { path: '/join' } })).toBe('/join');
    expect(notificationPath({ ...base, data: {} })).toBeUndefined();
  });
});
