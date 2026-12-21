import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { issuesAPI } from '../../services/realApi';
import { getApiErrorMessage } from '../../utils/apiError';

export interface Issue {
  id: string;
  title: string;
  description: string;
  category: 'infrastructure' | 'environment' | 'safety' | 'transportation' | 'utilities' | 'other';
  priority: 'low' | 'medium' | 'high' | 'critical';
  status: 'open' | 'in_progress' | 'resolved' | 'closed';
  location: {
    latitude: number | null;
    longitude: number | null;
    accuracy_m?: number | null;
    area?: string;
    address: string;
  };
  area?: string;
  address?: string;
  latitude?: number | null;
  longitude?: number | null;
  accuracy_m?: number | null;
  coordinates?: {
    latitude: number;
    longitude: number;
  } | null;
  images: string[];
  reportedBy: {
    id: string;
    name: string;
    avatar?: string;
  };
  assignedTo?: {
    id: string;
    name: string;
    department: string;
  };
  is_voted?: boolean;
  votes: number;
  comments: number;
  createdAt: string;
  updatedAt: string;
  timeline: TimelineEvent[];
}

export interface TimelineEvent {
  id: string;
  type: 'created' | 'status_changed' | 'assigned' | 'comment' | 'resolved';
  description: string;
  user: {
    id: string;
    name: string;
    role: string;
  };
  timestamp: string;
  metadata?: Record<string, any>;
}

export interface IssueComment {
  id: string;
  content: string;
  user: {
    id: string;
    name: string;
    avatar?: string;
    role: string;
  };
  createdAt: string;
  updatedAt: string;
}

interface IssuesState {
  issues: Issue[];
  currentIssue: Issue | null;
  comments: IssueComment[];
  isLoading: boolean;
  isVoting: boolean;
  error: string | null;
  filters: {
    category: string;
    status: string;
    priority: string;
    location: string;
  };
  pagination: {
    currentPage: number;
    totalPages: number;
    totalItems: number;
  };
}

const initialState: IssuesState = {
  issues: [],
  currentIssue: null,
  comments: [],
  isLoading: false,
  isVoting: false,
  error: null,
  filters: {
    category: 'all',
    status: 'all',
    priority: 'all',
    location: 'all',
  },
  pagination: {
    currentPage: 1,
    totalPages: 1,
    totalItems: 0,
  },
};

// Async thunks
export const fetchIssues = createAsyncThunk(
  'issues/fetchIssues',
  async (params: {
    page?: number;
    limit?: number;
    category?: string;
    status?: string;
    priority?: string;
    location?: string;
  }, { rejectWithValue }) => {
    try {
      const response = await issuesAPI.getIssues(params);
      return response.data;
    } catch (error: any) {
      return rejectWithValue(getApiErrorMessage(error, 'Failed to fetch issues'));
    }
  }
);

export const fetchIssueById = createAsyncThunk(
  'issues/fetchIssueById',
  async (issueId: string, { rejectWithValue }) => {
    try {
      const [issueResponse, commentsResponse] = await Promise.all([
        issuesAPI.getIssueById(issueId),
        issuesAPI.getIssueComments(issueId)
      ]);
      
      return {
        issue: issueResponse.data,
        comments: commentsResponse.data || []
      };
    } catch (error: any) {
      return rejectWithValue(getApiErrorMessage(error, 'Failed to fetch issue'));
    }
  }
);

export const createIssue = createAsyncThunk(
  'issues/createIssue',
  async (issueData: {
    title: string;
    description: string;
    category: string;
    priority: string;
    location: {
      latitude: number | null;
      longitude: number | null;
      accuracy_m?: number | null;
      area?: string;
      address: string;
    };
    images: File[];
  }, { rejectWithValue }) => {
    try {
      const response = await issuesAPI.createIssue(issueData);
      return response.data;
    } catch (error: any) {
      // Log the full error for debugging
      console.error('Create issue error:', error.response?.data);
      return rejectWithValue(getApiErrorMessage(error, 'Failed to create issue. Please try again.'));
    }
  }
);

export const updateIssueStatus = createAsyncThunk(
  'issues/updateIssueStatus',
  async ({ issueId, status }: {
    issueId: string;
    status: string;
    comment?: string;
  }, { rejectWithValue }) => {
    try {
      // Use the correct backend endpoint: POST /issues/{id}/update_status/
      const response = await issuesAPI.updateStatus(issueId, status);
      return response.data;
    } catch (error: any) {
      return rejectWithValue(getApiErrorMessage(error, 'Failed to update issue status'));
    }
  }
);

export const voteOnIssue = createAsyncThunk(
  'issues/voteOnIssue',
  async (issueId: string, { rejectWithValue }) => {
    try {
      const response = await issuesAPI.voteOnIssue(issueId);
      return response.data;
    } catch (error: any) {
      return rejectWithValue(getApiErrorMessage(error, 'Failed to vote on issue'));
    }
  }
);

export const addComment = createAsyncThunk(
  'issues/addComment',
  async ({ issueId, content }: { issueId: string; content: string }, { rejectWithValue }) => {
    try {
      const response = await issuesAPI.addComment(issueId, content);
      return response.data;
    } catch (error: any) {
      return rejectWithValue(getApiErrorMessage(error, 'Failed to add comment'));
    }
  }
);

const issuesSlice = createSlice({
  name: 'issues',
  initialState,
  reducers: {
    setFilters: (state, action: PayloadAction<Partial<IssuesState['filters']>>) => {
      state.filters = { ...state.filters, ...action.payload };
    },
    clearCurrentIssue: (state) => {
      state.currentIssue = null;
      state.comments = [];
    },
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch issues
      .addCase(fetchIssues.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchIssues.fulfilled, (state, action) => {
        state.isLoading = false;
        // Handle Django REST framework pagination format (PAGE_SIZE = 20)
        state.issues = action.payload.results || action.payload.issues || [];
        state.pagination = {
          currentPage: 1,
          totalPages: Math.max(1, Math.ceil((action.payload.count || 0) / 20)),
          totalItems: action.payload.count || 0,
        };
      })
      .addCase(fetchIssues.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Fetch issue by ID
      .addCase(fetchIssueById.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchIssueById.fulfilled, (state, action) => {
        state.isLoading = false;
        // Handle the new response format with issue and comments
        if (action.payload.issue) {
          state.currentIssue = action.payload.issue;
          state.comments = action.payload.comments || [];
        } else {
          // Fallback for direct issue object
          state.currentIssue = action.payload;
          state.comments = [];
        }
      })
      .addCase(fetchIssueById.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Create issue
      .addCase(createIssue.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(createIssue.fulfilled, (state, action) => {
        state.isLoading = false;
        state.issues.unshift(action.payload);
      })
      .addCase(createIssue.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Update issue status
      .addCase(updateIssueStatus.fulfilled, (state, action) => {
        const updatedIssue = action.payload;
        const issueId = updatedIssue?.id || action.meta.arg.issueId;
        const newStatus = updatedIssue?.status || action.meta.arg.status;
        const index = state.issues.findIndex(issue => issue.id === issueId);
        if (index !== -1) {
          state.issues[index] = updatedIssue?.id
            ? updatedIssue
            : { ...state.issues[index], status: newStatus as Issue['status'] };
        }
        if (state.currentIssue?.id === issueId) {
          state.currentIssue = updatedIssue?.id
            ? updatedIssue
            : { ...state.currentIssue, status: newStatus as Issue['status'] };
        }
      })
      // Vote on issue (optimistic update, no full-page loading spinner)
      .addCase(voteOnIssue.pending, (state, action) => {
        state.isVoting = true;
        const issueId = action.meta.arg;
        if (state.currentIssue?.id === issueId) {
          const wasVoted = Boolean(state.currentIssue.is_voted);
          state.currentIssue.is_voted = !wasVoted;
          state.currentIssue.votes = Math.max(
            0,
            (state.currentIssue.votes || 0) + (wasVoted ? -1 : 1),
          );
        }
        const index = state.issues.findIndex(issue => issue.id === issueId);
        if (index !== -1) {
          const wasVoted = Boolean(state.issues[index].is_voted);
          state.issues[index].is_voted = !wasVoted;
          state.issues[index].votes = Math.max(
            0,
            (state.issues[index].votes || 0) + (wasVoted ? -1 : 1),
          );
        }
      })
      .addCase(voteOnIssue.fulfilled, (state, action) => {
        state.isVoting = false;
        const issueId = action.payload?.issueId || action.meta.arg;
        const { votes } = action.payload;
        const isVoted =
          typeof action.payload?.message === 'string'
            ? action.payload.message.toLowerCase().includes('added')
            : undefined;
        const index = state.issues.findIndex(issue => issue.id === issueId);
        if (index !== -1) {
          state.issues[index].votes = votes;
          if (isVoted !== undefined) state.issues[index].is_voted = isVoted;
        }
        if (state.currentIssue?.id === issueId) {
          state.currentIssue.votes = votes;
          if (isVoted !== undefined) state.currentIssue.is_voted = isVoted;
        }
      })
      .addCase(voteOnIssue.rejected, (state, action) => {
        state.isVoting = false;
        const issueId = action.meta.arg;
        if (state.currentIssue?.id === issueId) {
          const wasVoted = Boolean(state.currentIssue.is_voted);
          state.currentIssue.is_voted = !wasVoted;
          state.currentIssue.votes = Math.max(
            0,
            (state.currentIssue.votes || 0) + (wasVoted ? -1 : 1),
          );
        }
        const index = state.issues.findIndex(issue => issue.id === issueId);
        if (index !== -1) {
          const wasVoted = Boolean(state.issues[index].is_voted);
          state.issues[index].is_voted = !wasVoted;
          state.issues[index].votes = Math.max(
            0,
            (state.issues[index].votes || 0) + (wasVoted ? -1 : 1),
          );
        }
      })
      // Add comment
      .addCase(addComment.fulfilled, (state, action) => {
        state.comments.push(action.payload);
        // Update comment count in current issue
        if (state.currentIssue) {
          state.currentIssue.comments = (state.currentIssue.comments || 0) + 1;
        }
      });
  },
});

export const { setFilters, clearCurrentIssue, clearError } = issuesSlice.actions;
export default issuesSlice.reducer;
