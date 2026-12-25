import shell from '../../index.html?raw';
import robots from '../../public/robots.txt?raw';
import { describe, expect, it } from 'vitest';
import { SITE_URL } from '../utils/brand';
import { FAQ } from './faq';
import { renderPages, renderSitemap } from './prerender';

const pages = Object.fromEntries(
  renderPages(shell).map(({ path, html }) => [path, html]),
);

describe('Pages written for search engines', () => {
  it('puts the name, its spellings and every answer in the home page itself', () => {
    const text = pages['/'].replace(/<script[\s\S]*?<\/script>/g, '');
    for (const word of ['Theek Hua?', 'Theekhua', 'Thik Hua', 'Thikhua', 'ठीक हुआ']) {
      expect(text).toContain(word);
    }
    for (const { question } of FAQ) expect(text).toContain(question);
    expect(text.match(/<h1/g)).toHaveLength(1);
  });

  it('writes page data that can be read', () => {
    const data = /<script type="application\/ld\+json">(.*?)<\/script>/.exec(pages['/'])![1];
    const graph = JSON.parse(data)['@graph'] as { '@type': string; alternateName?: string[] }[];
    expect(graph.map((item) => item['@type'])).toEqual(['WebSite', 'WebApplication', 'FAQPage']);
    expect(graph[0].alternateName).toContain('Thikhua');
  });

  it('gives each page its own title and one address', () => {
    expect(pages['/terms']).toContain('<title>Terms of Service | Theek Hua?</title>');
    for (const [path, html] of Object.entries(pages)) {
      expect(html.match(/rel="canonical"/g)).toHaveLength(1);
      expect(html).toContain(`<link rel="canonical" href="${SITE_URL}${path}" />`);
    }
  });

  it('lists only public pages, at the address in robots.txt', () => {
    const sitemap = renderSitemap();
    expect(sitemap).toContain(`<loc>${SITE_URL}/</loc>`);
    expect(sitemap).not.toMatch(/admin|official|settings|records|login/);
    expect(robots).toContain(`Sitemap: ${SITE_URL}/sitemap.xml`);
  });
});
