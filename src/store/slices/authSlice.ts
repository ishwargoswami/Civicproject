import { createAsyncThunk, createSlice, isAnyOf } from '@reduxjs/toolkit';
import { clearSession, saveSession } from '../../services/apiClient';
import { authAPI } from '../../services/realApi';
import { getApiErrorMessage } from '../../utils/apiError';

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  role: 'citizen' | 'official' | 'contractor' | 'admin';
  avatar?: string | null;
  is_verified: boolean;
  organization_name?: string;
}

interface AuthState {
  user: User | null;
  /** True until a stored session has been checked once. */
  isChecking: boolean;
  isLoading: boolean;
  error: string | null;
}

const initialState: AuthState = {
  user: null,
  isChecking: typeof localStorage !== 'undefined' && Boolean(localStorage.getItem('token')),
  isLoading: false,
  error: null,
};

export const loginUser = createAsyncThunk(
  'auth/login',
  async (credentials: { email: string; password: string }, { rejectWithValue }) => {
    try {
      const { data } = await authAPI.login(credentials);
      saveSession(data.token, data.refresh);
      return data.user as User;
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error, 'Could not sign in. Please try again.'));
    }
  },
);

export const registerUser = createAsyncThunk(
  'auth/register',
  async (
    details: { email: string; password: string; firstName: string; lastName: string },
    { rejectWithValue },
  ) => {
    try {
      const { data } = await authAPI.register(details);
      saveSession(data.token, data.refresh);
      return data.user as User;
    } catch (error) {
      return rejectWithValue(
        getApiErrorMessage(error, 'Could not create the account. Please try again.'),
      );
    }
  },
);

export const getCurrentUser = createAsyncThunk(
  'auth/me',
  async () => (await authAPI.getCurrentUser()).data as User,
);

/** Ends the session on the server too, so a copied token stops working. */
export const logoutUser = createAsyncThunk('auth/logout', async () => {
  const refresh = localStorage.getItem('refreshToken');
  clearSession();
  if (refresh) await authAPI.logout(refresh).catch(() => undefined);
});

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    sessionEnded: (state) => {
      state.user = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(getCurrentUser.fulfilled, (state, action) => {
        state.user = action.payload;
        state.isChecking = false;
      })
      .addCase(getCurrentUser.rejected, (state) => {
        state.isChecking = false;
      })
      .addCase(logoutUser.pending, (state) => {
        state.user = null;
      })
      .addMatcher(isAnyOf(loginUser.pending, registerUser.pending), (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addMatcher(isAnyOf(loginUser.fulfilled, registerUser.fulfilled), (state, action) => {
        state.isLoading = false;
        state.user = action.payload;
      })
      .addMatcher(isAnyOf(loginUser.rejected, registerUser.rejected), (state, action) => {
        state.isLoading = false;
        state.error = (action.payload as string) ?? 'Something went wrong. Please try again.';
      });
  },
});

export const { clearError, sessionEnded } = authSlice.actions;
export default authSlice.reducer;
