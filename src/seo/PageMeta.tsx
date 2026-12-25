import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { APP_NAME } from '../utils/brand';
import { LISTED_PAGES, pageUrl, pathOf } from './pages';

function setTag(selector: string, tag: 'meta' | 'link', attributes: Record<string, string> | null) {
  let element = document.head.querySelector(selector);
  if (!attributes) {
    element?.remove();
    return;
  }
  if (!element) {
    element = document.createElement(tag);
    document.head.append(element);
  }
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
}

/**
 * Keeps the title and the search engine tags right while people move around.
 * Single reports, track records and account pages stay out of search results:
 * they show places and people who did not ask to be found there.
 */
const PageMeta = () => {
  const path = pathOf(useLocation().pathname);

  useEffect(() => {
    const page = LISTED_PAGES[path];
    document.title = page?.title ?? APP_NAME;
    setTag('meta[name="robots"]', 'meta', page ? null : { name: 'robots', content: 'noindex' });
    setTag('link[rel="canonical"]', 'link', page ? { rel: 'canonical', href: pageUrl(path) } : null);
    if (page) {
      setTag('meta[name="description"]', 'meta', { name: 'description', content: page.description });
    }
  }, [path]);

  return null;
};

export default PageMeta;
