/** A link that opens WhatsApp with the text ready; the person picks who gets it. */
export function whatsAppLink(text: string): string {
  // WhatsApp writes bold with one star, the assistant with two.
  return `https://wa.me/?text=${encodeURIComponent(text.replace(/\*\*/g, '*'))}`;
}
