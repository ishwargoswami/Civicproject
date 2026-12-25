import { APP_NAME, SITE_URL } from '../utils/brand';

export interface PageInfo {
  title: string;
  description: string;
}

/** The pages search engines may list. Everything else asks not to be listed. */
export const LISTED_PAGES: Record<string, PageInfo> = {
  '/': {
    title: `${APP_NAME} | Report local problems in India`,
    description:
      'Theek Hua? (Theekhua) is a free way to report potholes, garbage, blocked drains and dead streetlights in India, and to check that they are really fixed. No account needed.',
  },
  '/dashboard/issues': {
    title: `Problems reported by citizens | ${APP_NAME}`,
    description: 'See the potholes, garbage, water and streetlight problems reported near you, and who has each one now.',
  },
  '/dashboard/issues/new': {
    title: `Report a problem | ${APP_NAME}`,
    description: 'Report a local problem with a photo and a map pin. No account needed.',
  },
  '/dashboard/maps': {
    title: `Map of local problems | ${APP_NAME}`,
    description: 'See reported local problems on a map.',
  },
  '/dashboard/track': {
    title: `Track a report | ${APP_NAME}`,
    description: 'Enter your tracking code to see who has your report and what happened so far.',
  },
  '/join': {
    title: `For officials and contractors | ${APP_NAME}`,
    description:
      'Ward members, municipal officers, city teams and contractors: see the local problems in your area in one list and show what you repaired. Free to join.',
  },
  '/terms': {
    title: `Terms of Service | ${APP_NAME}`,
    description: `The rules for using ${APP_NAME}`,
  },
  '/privacy': {
    title: `Privacy Policy | ${APP_NAME}`,
    description: `What ${APP_NAME} stores, what is public, and why.`,
  },
};

export const pathOf = (pathname: string) => pathname.replace(/\/+$/, '') || '/';

export const pageUrl = (path: string) => `${SITE_URL}${path}`;
