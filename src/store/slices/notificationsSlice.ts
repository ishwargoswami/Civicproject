import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { notificationsAPI } from '../../services/realApi';
import { getApiErrorMessage } from '../../utils/apiError';
import { logoutUser, sessionEnded } from './authSlice';

export interface Notification {
  id: string;
  type: string;
  title: string;
  message: string;
  isRead: boolean;
  createdAt: string;
  issueId: string | null;
  /** The page to open when it is not about one issue. */
  data?: { path?: string };
}

/** Where a notification leads, or nothing when it only informs. */
export const notificationPath = (item: Notification): string | undefined =>
  item.issueId ? `/dashboard/issues/${item.issueId}` : item.data?.path;

interface NotificationsState {
  notifications: Notification[];
  unreadCount: number;
  isLoading: boolean;
  error: string | null;
}

const initialState: NotificationsState = {
  notifications: [],
  unreadCount: 0,
  isLoading: false,
  error: null,
};

export const fetchNotifications = createAsyncThunk(
  'notifications/fetch',
  async (limit: number, { rejectWithValue }) => {
    try {
      return (await notificationsAPI.getNotifications(limit)).data as Pick<
        NotificationsState,
        'notifications' | 'unreadCount'
      >;
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error, 'Could not load notifications.'));
    }
  },
);

export const markAsRead = createAsyncThunk('notifications/read', async (id: string) => {
  await notificationsAPI.markAsRead(id);
  return id;
});

export const markAllAsRead = createAsyncThunk('notifications/readAll', async () => {
  await notificationsAPI.markAllAsRead();
});

const notificationsSlice = createSlice({
  name: 'notifications',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchNotifications.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchNotifications.fulfilled, (state, action) => {
        state.isLoading = false;
        state.notifications = action.payload.notifications;
        state.unreadCount = action.payload.unreadCount;
      })
      .addCase(fetchNotifications.rejected, (state, action) => {
        state.isLoading = false;
        state.error = (action.payload as string) ?? 'Could not load notifications.';
      })
      .addCase(markAsRead.fulfilled, (state, action) => {
        const item = state.notifications.find((n) => n.id === action.payload);
        if (item && !item.isRead) {
          item.isRead = true;
          state.unreadCount -= 1;
        }
      })
      .addCase(markAllAsRead.fulfilled, (state) => {
        state.notifications.forEach((n) => {
          n.isRead = true;
        });
        state.unreadCount = 0;
      })
      // The next person on this device must not see them.
      .addCase(logoutUser.pending, () => initialState)
      .addCase(sessionEnded, () => initialState);
  },
});

export default notificationsSlice.reducer;
