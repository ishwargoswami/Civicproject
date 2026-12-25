import React, { useEffect, useRef, useState } from 'react';
import { ChevronRight, RotateCcw, Send, Share2, Sparkles, X } from 'lucide-react';
import type { ChatMessageResponse, QuickReply } from '../../services/chatbot';
import { APP_NAME } from '../../utils/brand';
import { appendSpeech } from '../../utils/speech';
import VoiceInput from '../ui/VoiceInput';
import ChatMessageText from './ChatMessageText';
import { GREETING, STARTERS } from './greeting';

const MAX_LENGTH = 1000;
const headerButton =
  'min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-lg text-white/90 hover:text-white hover:bg-white/10';

const Bubble: React.FC<{ mine?: boolean; children: React.ReactNode }> = ({ mine, children }) => (
  <div className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
    <div
      className={`max-w-[85%] rounded-2xl px-4 py-2.5 break-words ${
        mine ? 'bg-blue-600 text-white' : 'bg-gray-800 text-gray-100 border border-gray-700'
      }`}
    >
      {children}
    </div>
  </div>
);

const Replies: React.FC<{
  replies: QuickReply[];
  disabled: boolean;
  onChoose: (reply: QuickReply) => void;
}> = ({ replies, disabled, onChoose }) => (
  <div className="flex flex-wrap gap-2 mt-2">
    {replies.map((reply) => (
      <button
        key={`${reply.text}${reply.url ?? ''}`}
        type="button"
        disabled={disabled}
        onClick={() => onChoose(reply)}
        className="min-h-[36px] px-3 py-1.5 inline-flex items-center gap-1 rounded-2xl border border-gray-600 bg-gray-800 text-left text-xs text-gray-100 hover:border-blue-500 hover:bg-gray-700 disabled:opacity-50"
      >
        {reply.action === 'share' && <Share2 className="h-3 w-3 shrink-0" />}
        {reply.text}
        {reply.action === 'navigate' && <ChevronRight className="h-3 w-3 shrink-0" />}
      </button>
    ))}
  </div>
);

interface Props {
  messages: ChatMessageResponse[];
  isTyping: boolean;
  error: string | null;
  failedMessage: string;
  /** Put the cursor in the box; not when the window opened by itself. */
  shouldFocus: boolean;
  onAsk: (text: string) => void;
  onChoose: (reply: QuickReply, answer: string) => void;
  onReset: () => void;
  onClose: () => void;
}

const ChatWindow: React.FC<Props> = ({
  messages,
  isTyping,
  error,
  failedMessage,
  shouldFocus,
  onAsk,
  onChoose,
  onReset,
  onClose,
}) => {
  const [text, setText] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (shouldFocus) input.current?.focus();
  }, [shouldFocus]);
  useEffect(() => {
    // Show the last question at the top, so a long answer is read from its start.
    const questions = log.current?.querySelectorAll<HTMLElement>('[data-mine]');
    const last = questions?.[questions.length - 1];
    if (log.current && last) log.current.scrollTop = last.offsetTop - 12;
  }, [messages.length, isTyping, error]);

  const send = (event: React.FormEvent) => {
    event.preventDefault();
    if (!text.trim() || isTyping) return;
    onAsk(text.trim());
    setText('');
  };

  return (
    <section
      data-chat
      aria-label={`${APP_NAME} assistant`}
      onKeyDown={(event) => event.key === 'Escape' && onClose()}
      className="fixed bottom-[calc(1rem+env(safe-area-inset-bottom))] right-4 left-4 sm:left-auto sm:bottom-6 sm:right-6 z-50 sm:w-[400px] h-[min(560px,calc(100dvh-5rem))] bg-gray-900 rounded-2xl shadow-2xl flex flex-col overflow-hidden border border-gray-700"
    >
      <header className="bg-blue-700 pl-4 pr-2 py-2 flex items-center gap-3">
        <Sparkles className="h-5 w-5 text-white shrink-0" />
        <div className="min-w-0 flex-1">
          <h2 className="text-white font-semibold">{APP_NAME} assistant</h2>
          <p className="text-blue-100 text-xs">Automatic answers, not a person</p>
        </div>
        <button type="button" onClick={onReset} aria-label="Start a new chat" className={headerButton}>
          <RotateCcw className="h-4 w-4" />
        </button>
        <button type="button" onClick={onClose} aria-label="Close chat" className={headerButton}>
          <X className="h-5 w-5" />
        </button>
      </header>

      <div ref={log} role="log" aria-live="polite" className="relative flex-1 overflow-y-auto p-4 space-y-4">
        <div>
          <Bubble>
            <ChatMessageText text={GREETING} />
          </Bubble>
          {messages.length === 0 && (
            <Replies
              replies={STARTERS}
              disabled={isTyping}
              onChoose={(reply) => onChoose(reply, GREETING)}
            />
          )}
        </div>
        {messages.map((message, index) => (
          <div key={message.id} data-mine={message.sender === 'user' || undefined}>
            <Bubble mine={message.sender === 'user'}>
              <ChatMessageText text={message.message} />
            </Bubble>
            {index === messages.length - 1 && !!message.quick_replies?.length && (
              <Replies
                replies={message.quick_replies}
                disabled={isTyping}
                onChoose={(reply) => onChoose(reply, message.message)}
              />
            )}
          </div>
        ))}
        {isTyping && (
          <Bubble>
            <p className="text-sm text-gray-300 animate-pulse">Looking it up...</p>
          </Bubble>
        )}
        {error && (
          <div role="alert" className="text-sm text-red-300">
            <p>{error}</p>
            <button
              type="button"
              onClick={() => onAsk(failedMessage)}
              className="min-h-[44px] underline text-left"
            >
              Send “{failedMessage.slice(0, 60)}” again
            </button>
          </div>
        )}
      </div>

      <form onSubmit={send} className="p-3 bg-gray-800 border-t border-gray-700 space-y-2">
        <div className="flex gap-2">
          <input
            ref={input}
            aria-label="Your question"
            value={text}
            maxLength={MAX_LENGTH}
            onChange={(event) => setText(event.target.value)}
            placeholder="Ask in English, हिंदी or ગુજરાતી"
            className="flex-1 min-w-0 min-h-[44px] bg-gray-900 border border-gray-600 rounded-xl px-4 text-base sm:text-sm text-gray-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            type="submit"
            disabled={!text.trim() || isTyping}
            aria-label="Send"
            className="min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-xl bg-blue-600 hover:bg-blue-700 text-white disabled:opacity-50"
          >
            <Send className="h-5 w-5" />
          </button>
        </div>
        <VoiceInput
          disabled={isTyping}
          onText={(spoken) => setText((current) => appendSpeech(current, spoken, MAX_LENGTH))}
        />
      </form>
    </section>
  );
};

export default ChatWindow;
