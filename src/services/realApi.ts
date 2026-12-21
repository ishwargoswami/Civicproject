import axios from 'axios';

// Base API configuration. Production sets VITE_API_BASE_URL in Vercel to
// the deployed Django backend; localhost is only the dev fallback.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor to add auth token
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

const PUBLIC_PATHS = ['/login', '/register', '/terms', '/privacy', '/unauthorized', '/'];

const clearStoredSessionAndMaybeRedirect = (requestUrl?: string) => {
  localStorage.removeItem('token');
  localStorage.removeItem('refreshToken');
  localStorage.removeItem('user');

  const isAuthBootMe = Boolean(requestUrl?.includes('/auth/me/'));
  const currentPath =
    typeof window !== 'undefined' ? window.location.pathname : '/';
  const isPublicPage = PUBLIC_PATHS.includes(currentPath);

  if (!isAuthBootMe && !isPublicPage && typeof window !== 'undefined') {
    window.location.href = '/login';
  }
};

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl: string | undefined = error.config?.url;
    // Handle 401 errors while never recursing on login, register, or token refresh endpoints
    if (
      error.response?.status === 401 &&
      !requestUrl?.includes('/auth/login/') &&
      !requestUrl?.includes('/auth/register/') &&
      !requestUrl?.includes('/auth/token/refresh/')
    ) {
      const refreshToken = localStorage.getItem('refreshToken');
      if (refreshToken && !error.config?._retry) {
        error.config._retry = true;

        return apiClient
          .post('/auth/token/refresh/', { refresh: refreshToken }, { _retry: true } as Record<string, unknown>)
          .then((response) => {
            const newToken = response.data.access;
            localStorage.setItem('token', newToken);

            // Retry the original request with new token
            error.config.headers.Authorization = `Bearer ${newToken}`;
            return apiClient(error.config);
          })
          .catch((refreshError) => {
            clearStoredSessionAndMaybeRedirect(requestUrl);
            return Promise.reject(refreshError);
          });
      }

      clearStoredSessionAndMaybeRedirect(requestUrl);
    }
    return Promise.reject(error);
  },
);

// Real Authentication API
export const authAPI = {
  login: (credentials: { email: string; password: string }) => {
    return apiClient.post('/auth/login/', credentials);
  },

  register: (userData: {
    email: string;
    password: string;
    firstName: string;
    lastName: string;
    role?: 'citizen';
  }) => {
    // Transform frontend data to match Django backend (citizen self-registration only)
    const backendData = {
      email: userData.email,
      password: userData.password,
      password_confirm: userData.password,
      first_name: userData.firstName,
      last_name: userData.lastName,
      username: userData.email.split('@')[0], // Use email prefix as username
      role: 'citizen',
    };
    return apiClient.post('/auth/register/', backendData);
  },

  getCurrentUser: () => {
    return apiClient.get('/auth/me/');
  },

  logout: () => {
    const refreshToken = localStorage.getItem('refreshToken');
    return apiClient.post('/auth/logout/', { refresh: refreshToken });
  },

  refreshToken: (refreshToken: string) => {
    return apiClient.post('/auth/token/refresh/', { refresh: refreshToken });
  },

  // OTP Verification
  sendOTP: (data: { email: string; purpose: 'registration' | 'login' | 'password_reset' }) => {
    return apiClient.post('/auth/otp/send/', data);
  },

  verifyOTP: (data: { email: string; otp_code: string; purpose: string }) => {
    return apiClient.post('/auth/otp/verify/', data);
  },

  changePassword: (currentPassword: string, newPassword: string, newPasswordConfirm?: string) => {
    return apiClient.post('/auth/password/change/', {
      current_password: currentPassword,
      new_password: newPassword,
      new_password_confirm: newPasswordConfirm ?? newPassword,
    });
  },
};

// Canonical Phase 1 core-loop issue types
export type IssueCategorySlug =
  | 'road_pothole'
  | 'garbage'
  | 'water_drainage'
  | 'streetlight';

export type IssueCoreStatus =
  | 'reported'
  | 'assigned'
  | 'in_progress'
  | 'resolved'
  | 'reopened'
  | 'closed';

export interface IssueStatusHistoryEntry {
  id: number;
  from_status: IssueCoreStatus | null;
  to_status: IssueCoreStatus;
  actor: number | null;
  actor_name: string;
  actor_role: string | null;
  note: string;
  created_at: string;
}

// Real Issues API
export const issuesAPI = {
  // Get all issues with filtering
  getIssues: (params?: {
    page?: number;
    category?: string;
    status?: string;
    priority?: string;
    area?: string;
    search?: string;
    lat?: number;
    lng?: number;
    radius?: number;
    location?: string;
    limit?: number;
  }) => {
    // Filter out 'all' values and undefined/null values
    const cleanParams: Record<string, any> = {};
    
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== 'all') {
          cleanParams[key] = value;
        }
      });
    }
    
    return apiClient.get('/issues/', { params: cleanParams });
  },

  // Get issue categories
  getCategories: () => {
    return apiClient.get('/issues/categories/');
  },

  // Get single issue by ID
  getIssueById: (issueId: string) => {
    return apiClient.get(`/issues/${issueId}/`);
  },

  // Create new issue
  createIssue: (issueData: {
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
  }) => {
    // Map legacy frontend category keys to canonical backend category slugs while
    // passing canonical slugs (road_pothole, garbage, water_drainage, streetlight) directly.
    const categoryMap: { [key: string]: string } = {
      infrastructure: 'road_pothole',
      environment: 'garbage',
      safety: 'streetlight',
      transportation: 'road_pothole',
      utilities: 'water_drainage',
      other: 'road_pothole',
    };
    const resolvedCategory = categoryMap[issueData.category] || issueData.category || 'road_pothole';

    // Create FormData for multipart upload
    const formData = new FormData();
    formData.append('title', issueData.title);
    formData.append('description', issueData.description);
    formData.append('category', resolvedCategory);
    formData.append('priority', issueData.priority);

    const { latitude, longitude, accuracy_m, area, address } = issueData.location;
    const hasCoords =
      latitude !== null &&
      latitude !== undefined &&
      longitude !== null &&
      longitude !== undefined &&
      Number.isFinite(latitude) &&
      Number.isFinite(longitude) &&
      !(latitude === 0 && longitude === 0);

    if (hasCoords) {
      formData.append('latitude', String(latitude));
      formData.append('longitude', String(longitude));
    }
    if (
      accuracy_m !== null &&
      accuracy_m !== undefined &&
      Number.isFinite(accuracy_m)
    ) {
      formData.append('accuracy_m', String(accuracy_m));
    }
    if (area && area.trim()) {
      formData.append('area', area.trim());
    }

    formData.append('address', address || '');
    
    // Don't send tags if empty - let backend use default
    // Sending JSON string in FormData can cause parsing issues
    
    // Add images to FormData (multiple files with same key)
    issueData.images.forEach((image) => {
      formData.append('images', image);
    });
    
    return apiClient.post('/issues/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
  },

  // Update issue (for officials/admins)
  updateIssue: (issueId: string, updateData: {
    status?: string;
    priority?: string;
    assigned_to?: string;
  }) => {
    return apiClient.patch(`/issues/${issueId}/`, updateData);
  },

  // Vote on issue
  voteOnIssue: (issueId: string) => {
    return apiClient.post(`/issues/${issueId}/vote/`);
  },

  // Subscribe to issue updates
  subscribeToIssue: (issueId: string) => {
    return apiClient.post(`/issues/${issueId}/subscribe/`);
  },

  // Get issue comments
  getIssueComments: (issueId: string) => {
    return apiClient.get(`/issues/${issueId}/comments/`);
  },

  // Add comment to issue
  addComment: (issueId: string, content: string, parentId?: string) => {
    return apiClient.post(`/issues/${issueId}/add_comment/`, {
      content,
      parent: parentId,
    });
  },

  // Get issue timeline
  getIssueTimeline: (issueId: string) => {
    return apiClient.get(`/issues/${issueId}/timeline/`);
  },

  // Support / unsupport (Phase 1 core loop)
  supportIssue: (issueId: string) => {
    return apiClient.post(`/issues/${issueId}/support/`);
  },

  unsupportIssue: (issueId: string) => {
    return apiClient.delete(`/issues/${issueId}/support/`);
  },

  // Verify resolved issue (Phase 1 core loop)
  verifyIssue: (
    issueId: string,
    payload: { actually_fixed: boolean; photo?: File; note?: string },
  ) => {
    if (payload.photo) {
      const formData = new FormData();
      formData.append('actually_fixed', String(payload.actually_fixed));
      formData.append('photo', payload.photo);
      if (payload.note) formData.append('note', payload.note);
      return apiClient.post(`/issues/${issueId}/verify/`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
    }
    return apiClient.post(`/issues/${issueId}/verify/`, {
      actually_fixed: payload.actually_fixed,
      note: payload.note ?? '',
    });
  },

  // Duplicate check (Phase 1 core loop)
  getNearbyIssues: (params: {
    lat: number;
    lng: number;
    category: IssueCategorySlug | string;
    radius_m?: number;
  }) => {
    return apiClient.get('/issues/nearby/', { params });
  },

  // Update issue status (for officials)
  updateStatus: (
    issueId: string,
    status: IssueCoreStatus | string,
    options?: {
      note?: string;
      official_token?: string;
      after_photo?: File;
      assigned_to?: string | number;
    },
  ) => {
    if (options?.after_photo) {
      const formData = new FormData();
      formData.append('status', status);
      formData.append('after_photo', options.after_photo);
      if (options.note) formData.append('note', options.note);
      if (options.official_token) formData.append('official_token', options.official_token);
      if (options.assigned_to !== undefined) formData.append('assigned_to', String(options.assigned_to));
      return apiClient.post(`/issues/${issueId}/update_status/`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
    }
    return apiClient.post(`/issues/${issueId}/update_status/`, {
      status,
      ...options,
    });
  },

  // Get issue statistics
  getStats: () => {
    return apiClient.get('/issues/stats/');
  },
};

// Forum API — real Django endpoints (/api/forum/...).
// IDs are normalised to strings: reducers compare with === against
// route params, while Django returns numeric IDs.
const withStringId = <T extends { id: unknown }>(item: T): T => ({
  ...item,
  id: String(item.id),
});

export const forumAPI = {
  getCategories: async () => {
    const response = await apiClient.get('/forum/categories/');
    const data = response.data.results ?? response.data;
    return { ...response, data: data.map(withStringId) };
  },

  getPosts: async (params?: {
    page?: number;
    limit?: number;
    category?: string;
    post_type?: string;
    ordering?: string;
    search?: string;
    tags?: string;
  }) => {
    const clean: Record<string, unknown> = {};
    Object.entries(params ?? {}).forEach(([key, value]) => {
      if (value !== undefined && value !== '' && value !== 'all') {
        clean[key === 'limit' ? 'page_size' : key] = value;
      }
    });
    const response = await apiClient.get('/forum/posts/', { params: clean });
    const data = response.data;
    return {
      ...response,
      data: {
        results: (data.results ?? data).map(withStringId),
        count: data.count ?? (data.results ?? data).length,
        page: params?.page ?? 1,
        limit: params?.limit ?? 10,
      },
    };
  },

  getPostById: async (postId: string) => {
    const response = await apiClient.get(`/forum/posts/${postId}/`);
    return { ...response, data: withStringId(response.data) };
  },

  createPost: async (postData: {
    title: string;
    content: string;
    category: string;
    post_type: string;
    tags: string[];
    poll_data?: unknown;
    petition_data?: unknown;
  }) => {
    const response = await apiClient.post('/forum/posts/', {
      ...postData,
      category: Number(postData.category),
    });
    // Create serializer returns fewer fields; refetch the full post so
    // the list shows author/category/poll immediately.
    return forumAPI.getPostById(String(response.data.id));
  },

  voteOnPost: async (postId: string, voteType: 'up' | 'down') => {
    const response = await apiClient.post(`/forum/posts/${postId}/vote/`, {
      vote_type: voteType,
    });
    return { ...response, data: { ...response.data, postId } };
  },

  // Backend returns the updated poll/petition only; reducers expect the
  // full post, so refetch it.
  voteOnPoll: async (postId: string, optionIds: string[]) => {
    await apiClient.post(`/forum/posts/${postId}/vote_on_poll/`, {
      option_ids: optionIds.map(Number),
    });
    return forumAPI.getPostById(postId);
  },

  signPetition: async (postId: string) => {
    await apiClient.post(`/forum/posts/${postId}/sign_petition/`, {});
    return forumAPI.getPostById(postId);
  },

  getPostComments: async (postId: string) => {
    const response = await apiClient.get(`/forum/posts/${postId}/comments/`);
    const data = response.data.results ?? response.data;
    return { ...response, data: data.map(withStringId) };
  },

  addComment: (postId: string, content: string) =>
    apiClient.post(`/forum/posts/${postId}/add_comment/`, { content }),
};

// Notifications API — implemented in backend/notifications (PR 1).
export const notificationsAPI = {
  getNotifications: (params: { page?: number; limit?: number; unreadOnly?: boolean }) =>
    apiClient.get('/notifications/', { params }),

  markAsRead: (notificationId: string) =>
    apiClient.patch(`/notifications/${notificationId}/read/`),

  markAllAsRead: () => apiClient.patch('/notifications/read-all/'),

  updateSettings: (settings: Record<string, boolean>) =>
    apiClient.patch('/notifications/settings/', settings),
};

// Transparency API — real Django endpoints.
export const transparencyAPI = {
  getDashboardStats: () => apiClient.get('/transparency/dashboard/overview/'),
  getBudgetOverview: () => apiClient.get('/transparency/dashboard/budget_overview/'),
  getDepartments: () => apiClient.get('/transparency/departments/'),
  getCategories: () => apiClient.get('/transparency/categories/'),
  getPublicSpending: (params?: Record<string, unknown>) =>
    apiClient.get('/transparency/spending/', { params }),
  getSpendingDetails: (id: string) =>
    apiClient.get(`/transparency/spending/${id}/`),
  getSpendingByDepartment: (year?: number) =>
    apiClient.get('/transparency/spending/by_department/', { params: { year } }),
  getSpendingByCategory: (year?: number) =>
    apiClient.get('/transparency/spending/by_category/', { params: { year } }),
  getSpendingTrends: (year?: number) =>
    apiClient.get('/transparency/spending/trends/', { params: { year } }),
  getPublicProjects: (params?: Record<string, unknown>) =>
    apiClient.get('/transparency/projects/', { params }),
  getProjectDetails: (id: string) =>
    apiClient.get(`/transparency/projects/${id}/`),
  getProjectStatusDistribution: () =>
    apiClient.get('/transparency/projects/status_distribution/'),
  getOverdueProjects: () => apiClient.get('/transparency/projects/overdue/'),
  getOverBudgetProjects: () =>
    apiClient.get('/transparency/projects/over_budget/'),
  getPerformanceMetrics: (params?: Record<string, unknown>) =>
    apiClient.get('/transparency/metrics/', { params }),
  getPublicDocuments: (params?: Record<string, unknown>) =>
    apiClient.get('/transparency/documents/', { params }),
  downloadDocument: (id: string) =>
    apiClient.get(`/transparency/documents/${id}/download/`, {
      responseType: 'blob',
    }),
};

export default apiClient;
