import { createAsyncThunk, createSlice, PayloadAction } from '@reduxjs/toolkit';
import type { RootState } from '..';
import chatbotService, {
  ChatMessageResponse,
  QuickReply,
  SendMessageResponse,
} from '../../services/chatbot';
import { getApiErrorMessage } from '../../utils/apiError';
import { filterLegacyChatMessages } from '../../utils/chatbotFilter';
import { getAreaChoice } from '../../utils/myArea';
import { loginUser, logoutUser, registerUser, sessionEnded } from './authSlice';

const SESSION_KEY = 'chat_session_id';

export interface ChatState {
  isOpen: boolean;
  sessionId: string | null;
  messages: ChatMessageResponse[];
  isTyping: boolean;
  error: string | null;
  /** The question that failed, so it can be sent again. */
  failedMessage: string;
}

const readSession = () => {
  try {
    return localStorage.getItem(SESSION_KEY);
  } catch {
    return null;
  }
};

const rememberSession = (id: string | null) => {
  try {
    if (id) localStorage.setItem(SESSION_KEY, id);
    else localStorage.removeItem(SESSION_KEY);
  } catch {
    // Private mode: the chat lasts until the page is closed.
  }
};

const initialState: ChatState = {
  isOpen: false,
  sessionId: readSession(),
  messages: [],
  isTyping: false,
  error: null,
  failedMessage: '',
};

const statusOf = (error: unknown) =>
  (error as { response?: { status?: number } })?.response?.status;

/**
 * Ask the assistant. The stored chat starts with the first question, not when
 * the window opens, so visitors who write nothing leave nothing behind.
 */
export const askAssistant = createAsyncThunk<
  SendMessageResponse & { sessionId: string },
  string,
  { state: RootState; rejectValue: string }
>(
  'chatbot/ask',
  async (message, { getState, rejectWithValue }) => {
    const { area } = getAreaChoice();
    const send = async (id: string) => ({
      ...(await chatbotService.sendMessage(id, message, area)),
      sessionId: id,
    });
    const start = async () => {
      const { session_id: id } = await chatbotService.startSession();
      rememberSession(id);
      return id;
    };
    try {
      const known = getState().chatbot.sessionId ?? readSession();
      if (!known) return await send(await start());
      try {
        return await send(known);
      } catch (error) {
        // The chat was deleted, or belongs to an account that signed out.
        if (![403, 404].includes(statusOf(error) ?? 0)) throw error;
        return await send(await start());
      }
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error, 'The answer did not arrive. Try again.'));
    }
  },
  { condition: (_, { getState }) => !getState().chatbot.isTyping },
);

/** Bring back the earlier talk after a page reload. */
export const loadChatHistory = createAsyncThunk('chatbot/loadHistory', (sessionId: string) =>
  chatbotService.getChatHistory(sessionId),
);

const ownMessage = (message: string): ChatMessageResponse => ({
  id: -Date.now(),
  message,
  sender: 'user',
  created_at: new Date().toISOString(),
});

const forget = (state: ChatState) => {
  rememberSession(null);
  Object.assign(state, { ...initialState, sessionId: null, isOpen: state.isOpen });
};

const chatbotSlice = createSlice({
  name: 'chatbot',
  initialState,
  reducers: {
    openChat: (state) => {
      state.isOpen = true;
    },
    closeChat: (state) => {
      state.isOpen = false;
    },
    resetChat: forget,
  },
  extraReducers: (builder) => {
    builder
      .addCase(askAssistant.pending, (state, { meta }) => {
        state.isTyping = true;
        state.error = null;
        state.failedMessage = '';
        state.messages.push(ownMessage(meta.arg));
      })
      .addCase(askAssistant.fulfilled, (state, { payload }) => {
        state.isTyping = false;
        state.sessionId = payload.sessionId;
        state.messages.push(payload.bot_response);
      })
      .addCase(askAssistant.rejected, (state, { payload, meta }) => {
        state.isTyping = false;
        state.error = payload ?? 'The answer did not arrive. Try again.';
        state.failedMessage = meta.arg;
        state.messages.pop();
      })
      .addCase(
        loadChatHistory.fulfilled,
        (state, { payload }: PayloadAction<{ messages: ChatMessageResponse[] }>) => {
          // The stored welcome is left out: the window shows its own greeting.
          const stored = filterLegacyChatMessages(payload.messages || []).slice(1);
          if (state.messages.length === 0) state.messages = stored;
        },
      )
      .addCase(loadChatHistory.rejected, (state) => {
        if (state.messages.length === 0) forget(state);
      })
      // A chat may show someone's own reports: never carry it to the next person.
      .addCase(logoutUser.pending, forget)
      .addCase(sessionEnded, forget)
      .addCase(loginUser.fulfilled, forget)
      .addCase(registerUser.fulfilled, forget);
  },
});

export const { openChat, closeChat, resetChat } = chatbotSlice.actions;
export type { QuickReply };

export default chatbotSlice.reducer;
