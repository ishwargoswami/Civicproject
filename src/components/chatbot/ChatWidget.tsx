import React, { useCallback, useState } from 'react';
import { MessageCircle, X } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { rememberGreeting, useAutoGreeting } from '../../hooks/useAutoGreeting';
import type { QuickReply } from '../../services/chatbot';
import { useAppDispatch, useAppSelector } from '../../store';
import {
  askAssistant,
  closeChat,
  loadChatHistory,
  openChat,
  resetChat,
} from '../../store/slices/chatbotSlice';
import { APP_NAME, TAGLINE } from '../../utils/brand';
import { shouldHideChatLauncher } from '../../utils/chatbotFilter';
import { whatsAppLink } from '../../utils/share';
import ChatWindow from './ChatWindow';
import { STARTERS } from './greeting';

const isPhone = () => window.matchMedia('(max-width: 639px)').matches;

const ChatWidget: React.FC = () => {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const dispatch = useAppDispatch();
  const { isOpen, sessionId, messages, isTyping, error, failedMessage } = useAppSelector(
    (state) => state.chatbot,
  );
  const [openedByVisitor, setOpenedByVisitor] = useState(false);
  const [showsCard, setShowsCard] = useState(false);
  const isHidden = shouldHideChatLauncher(pathname);

  const open = useCallback(() => {
    dispatch(openChat());
    if (sessionId && messages.length === 0) dispatch(loadChatHistory(sessionId));
  }, [dispatch, sessionId, messages.length]);

  // On a phone the full window would cover the page, so a small card asks first.
  const greet = useCallback(() => (isPhone() ? setShowsCard(true) : open()), [open]);
  useAutoGreeting(!isHidden && !isOpen, greet);

  if (isHidden) return null;

  const openByHand = () => {
    rememberGreeting();
    setShowsCard(false);
    setOpenedByVisitor(true);
    open();
  };

  const ask = (text: string) => dispatch(askAssistant(text));

  const choose = (reply: QuickReply, answer: string) => {
    if (reply.action === 'share') {
      window.open(
        whatsAppLink(
          `${answer}\n\n${APP_NAME} ${TAGLINE}\n${window.location.origin}/dashboard/issues`,
        ),
        '_blank',
        'noopener,noreferrer',
      );
      return;
    }
    if (reply.action !== 'navigate' || !reply.url) {
      ask(reply.text);
      return;
    }
    navigate(reply.url, { state: { description: reply.description } });
    if (isPhone()) dispatch(closeChat());
  };

  if (isOpen) {
    return (
      <ChatWindow
        messages={messages}
        isTyping={isTyping}
        error={error}
        failedMessage={failedMessage}
        shouldFocus={openedByVisitor}
        onAsk={ask}
        onChoose={choose}
        onReset={() => dispatch(resetChat())}
        onClose={() => dispatch(closeChat())}
      />
    );
  }

  return (
    <div className="fixed bottom-[calc(1rem+env(safe-area-inset-bottom))] right-4 sm:bottom-6 sm:right-6 z-30 flex flex-col items-end gap-3">
      {showsCard && (
        <section
          data-chat
          aria-label={`Greeting from the ${APP_NAME} assistant`}
          className="w-[min(300px,calc(100vw-2rem))] rounded-2xl border border-gray-700 bg-gray-900 p-4 shadow-2xl"
        >
          <div className="flex items-start gap-2">
            <p className="flex-1 pt-2 text-sm text-white">Namaste! How can I help you?</p>
            <button
              type="button"
              onClick={() => setShowsCard(false)}
              aria-label="Close greeting"
              className="-mr-2 -mt-1 min-w-[44px] min-h-[44px] inline-flex items-center justify-center text-gray-300"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="mt-1 flex flex-col gap-2">
            {STARTERS.slice(0, 3).map((starter) => (
              <button
                key={starter.text}
                type="button"
                onClick={() => {
                  if (starter.action === 'navigate') {
                    setShowsCard(false);
                    choose(starter, '');
                    return;
                  }
                  openByHand();
                  ask(starter.text);
                }}
                className="min-h-[44px] rounded-lg bg-white/10 px-3 text-left text-sm text-white hover:bg-white/20"
              >
                {starter.text}
              </button>
            ))}
          </div>
        </section>
      )}
      <button
        type="button"
        onClick={openByHand}
        aria-label={`Open the ${APP_NAME} assistant`}
        className="rounded-full bg-blue-600 p-3 text-white shadow-2xl hover:bg-blue-700 sm:p-4"
      >
        <MessageCircle className="h-6 w-6" />
      </button>
    </div>
  );
};

export default ChatWidget;
