import React from 'react';

/**
 * Minimal, safe markdown rendering for assistant replies: **bold**,
 * bullet lines and numbered lines. No dangerouslySetInnerHTML — the
 * backend text is never trusted as HTML. (Live QA: replies showed
 * literal ** markers.)
 */
function renderInline(text: string, keyPrefix: string): React.ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith('**') && part.endsWith('**') ? (
      <strong key={`${keyPrefix}-${i}`}>{part.slice(2, -2)}</strong>
    ) : (
      <React.Fragment key={`${keyPrefix}-${i}`}>{part}</React.Fragment>
    ),
  );
}

const ChatMessageText: React.FC<{ text: string }> = ({ text }) => {
  const lines = text.split('\n');
  return (
    <div className="text-sm leading-relaxed space-y-1">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return null;
        const bullet = trimmed.match(/^[•\-*]\s+(.*)$/);
        if (bullet) {
          return (
            <p key={i} className="flex gap-2">
              <span aria-hidden="true">•</span>
              <span>{renderInline(bullet[1], `b${i}`)}</span>
            </p>
          );
        }
        return <p key={i}>{renderInline(trimmed, `l${i}`)}</p>;
      })}
    </div>
  );
};

export default ChatMessageText;
