/* eslint-disable react-refresh/only-export-components -- only runs during the build */
import { renderToString } from 'react-dom/server';
import { Provider } from 'react-redux';
import { StaticRouter } from 'react-router-dom';
import Join from '../pages/Join';
import LandingPage from '../pages/LandingPage';
import PrivacyPage from '../pages/PrivacyPage';
import TermsPage from '../pages/TermsPage';
import { store } from '../store';
import { LISTED_PAGES, pageUrl } from './pages';
import { structuredData } from './structuredData';

const PAGES = { '/': LandingPage, '/join': Join, '/terms': TermsPage, '/privacy': PrivacyPage };

const escape = (text: string) =>
  text.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');

function put(html: string, find: RegExp, value: string) {
  if (!find.test(html)) throw new Error(`index.html has no ${find}`);
  return html.replace(find, () => value);
}

/** The finished HTML of the pages that say what this site is, for readers without JavaScript. */
export function renderPages(shell: string) {
  return Object.entries(PAGES).map(([path, Page]) => {
    const { title, description } = LISTED_PAGES[path];
    const body = renderToString(
      <Provider store={store}>
        <StaticRouter location={path}>
          <Page />
        </StaticRouter>
      </Provider>,
    );
    const extra = [
      `<link rel="canonical" href="${pageUrl(path)}" />`,
      `<meta property="og:url" content="${pageUrl(path)}" />`,
      // Text that fades in would stay invisible without JavaScript.
      '<noscript><style>#root *{opacity:1!important;transform:none!important;filter:none!important}</style></noscript>',
    ];
    if (path === '/') {
      const data = JSON.stringify(structuredData).replace(/</g, '\\u003c');
      extra.push(`<script type="application/ld+json">${data}</script>`);
    }
    let html = put(shell, /<title>.*?<\/title>/, `<title>${escape(title)}</title>`);
    for (const [name, value] of [
      ['name="description"', description],
      ['property="og:title"', title],
      ['property="og:description"', description],
    ]) {
      html = put(html, new RegExp(`<meta ${name} content="[^"]*" />`), `<meta ${name} content="${escape(value)}" />`);
    }
    html = put(html, /<noscript>You need.*?<\/noscript>/, '');
    html = put(html, /<\/head>/, `${extra.join('\n')}\n</head>`);
    html = put(html, /<div id="root"><\/div>/, `<div id="root">${body}</div>`);
    return { path, html };
  });
}

export function renderSitemap() {
  const urls = Object.keys(LISTED_PAGES).map((path) => `  <url><loc>${pageUrl(path)}</loc></url>`);
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.join('\n')}
</urlset>
`;
}
