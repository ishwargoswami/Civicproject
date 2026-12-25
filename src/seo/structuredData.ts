import { APP_NAME, SITE_URL, TAGLINE } from '../utils/brand';
import { FAQ } from './faq';

/** Tells search engines the name of the site and how people spell it. */
export const structuredData = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'WebSite',
      '@id': `${SITE_URL}/#website`,
      url: `${SITE_URL}/`,
      name: APP_NAME,
      alternateName: ['Theek Hua', 'Theekhua', 'Thik Hua', 'Thikhua', 'ठीक हुआ', 'theekhua.vercel.app'],
      description: TAGLINE,
    },
    {
      '@type': 'WebApplication',
      name: APP_NAME,
      url: `${SITE_URL}/`,
      applicationCategory: 'UtilitiesApplication',
      operatingSystem: 'Any',
      areaServed: 'India',
      offers: { '@type': 'Offer', price: '0', priceCurrency: 'INR' },
    },
    {
      '@type': 'FAQPage',
      mainEntity: FAQ.map(({ question, answer }) => ({
        '@type': 'Question',
        name: question,
        acceptedAnswer: { '@type': 'Answer', text: answer },
      })),
    },
  ],
};
