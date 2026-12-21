import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import Footer from './Footer';

describe('Footer', () => {
  it('renders no dead href="#" links, omits Events, and links only to real destinations', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <Footer />
      </MemoryRouter>,
    );

    expect(html).not.toContain('Events');
    expect(html).not.toContain('/dashboard/events');

    const hrefs = Array.from(html.matchAll(/href="([^"]*)"/g)).map((m) => m[1]);
    expect(hrefs.length).toBeGreaterThan(0);
    for (const href of hrefs) {
      expect(href).not.toBe('#');
      expect(href.startsWith('#')).toBe(false);
    }

    expect(hrefs).toEqual(
      expect.arrayContaining([
        'https://github.com/ishwargoswami/Civicproject',
        'https://www.linkedin.com/in/ishwar-goswami',
        '/dashboard/issues/new',
      ]),
    );
  });
});
