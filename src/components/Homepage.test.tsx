import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import Hero from './Hero';
import Impact from './Impact';
import CategoriesSection from './CategoriesSection';

describe('Homepage core-loop sections', () => {
  it('renders Report an Issue CTA, 4 canonical categories, and no fictional projects or Slack CTAs', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <Hero />
        <Impact />
        <CategoriesSection />
      </MemoryRouter>,
    );

    expect(html).toContain('Report an Issue');
    expect(html).toContain('/dashboard/issues/new');
    expect(html).toContain('/dashboard/issues');
    expect(html).toContain('/login');

    expect(html).toContain('Road &amp; Pothole');
    expect(html).toContain('Garbage');
    expect(html).toContain('Water &amp; Drainage');
    expect(html).toContain('Streetlight');

    expect(html).not.toContain('VoteSecure');
    expect(html).not.toContain('Join Our Slack');
    expect(html).not.toContain('Resource Library');
    expect(html).not.toContain('/dashboard/forum');
  });
});
