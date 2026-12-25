import { APP_NAME } from './brand';

/** A link that opens WhatsApp with the text ready; the person picks who gets it. */
export function whatsAppLink(text: string): string {
  // WhatsApp writes bold with one star, the assistant with two.
  return `https://wa.me/?text=${encodeURIComponent(text.replace(/\*\*/g, '*'))}`;
}

/** The key sits behind the #, which browsers never send to a server. */
export const replyUrl = (origin: string, key: string) => `${origin}/reply#${key}`;

export function replyMessage(issue: { title: string; area: string }, url: string): string {
  const place = issue.area ? ` (${issue.area})` : '';
  return `Namaste. This problem was reported on ${APP_NAME}: ${issue.title}${place}.\n\nYou can answer here without an account: ${url}\n\nThis link is private. Please do not forward it.`;
}
