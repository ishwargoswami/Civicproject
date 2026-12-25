import React, { lazy, Suspense, useEffect } from 'react';
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom';
import ErrorBoundary from '../components/common/ErrorBoundary';
import ProtectedRoute from '../components/common/ProtectedRoute';
import DashboardLayout from '../components/layout/DashboardLayout';
import { FullPageSpinner } from '../components/ui/Feedback';
import LandingPage from '../pages/LandingPage';
import NotFoundPage from '../pages/NotFoundPage';
import PageMeta from '../seo/PageMeta';
import { useAppDispatch, useAppSelector } from '../store';
import { getCurrentUser } from '../store/slices/authSlice';
import { keepPushInStep } from '../utils/push';

// Loaded when first opened, so a phone on slow data does not download the
// dashboards and the map just to report a pothole.
const AdminDashboard = lazy(() => import('../pages/AdminDashboard'));
const ChatWidget = lazy(() => import('../components/chatbot/ChatWidget'));
const ContractorDashboard = lazy(() => import('../pages/ContractorDashboard'));
const CreateIssue = lazy(() => import('../pages/CreateIssue'));
const Dashboard = lazy(() => import('../pages/Dashboard'));
const ForgotPassword = lazy(() => import('../pages/ForgotPassword'));
const IssueDetail = lazy(() => import('../pages/IssueDetail'));
const Issues = lazy(() => import('../pages/Issues'));
const Join = lazy(() => import('../pages/Join'));
const LoginForm = lazy(() => import('../components/auth/LoginForm'));
const Maps = lazy(() => import('../pages/Maps'));
const Notifications = lazy(() => import('../pages/Notifications'));
const OfficialDashboard = lazy(() => import('../pages/OfficialDashboard'));
const PrivacyPage = lazy(() => import('../pages/PrivacyPage'));
const RegisterForm = lazy(() => import('../components/auth/RegisterForm'));
const Reply = lazy(() => import('../pages/Reply'));
const Settings = lazy(() => import('../pages/Settings'));
const TermsPage = lazy(() => import('../pages/TermsPage'));
const TrackRecords = lazy(() => import('../pages/TrackRecords'));
const TrackReport = lazy(() => import('../pages/TrackReport'));

const UnauthorizedPage: React.FC = () => (
  <div className="min-h-screen bg-black flex items-center justify-center text-center px-4">
    <div>
      <h1 className="text-4xl font-bold text-white mb-4">403</h1>
      <p className="text-gray-400 mb-8">You don't have permission to access this page.</p>
      <Link to="/dashboard" className="text-blue-400 underline">
        Back to your dashboard
      </Link>
    </div>
  </div>
);

/** Each role starts on its own page. Guests start at the public issue list. */
const HomeForRole: React.FC = () => {
  const user = useAppSelector((state) => state.auth.user);
  if (!user) return <Navigate to="/dashboard/issues" replace />;
  return <Navigate to={`/dashboard/${user.role}`} replace />;
};

/** Sign-in pages. Once signed in, go back to where the person was. */
const SignedOutOnly: React.FC = () => {
  const user = useAppSelector((state) => state.auth.user);
  const location = useLocation();
  if (user) return <Navigate to={location.state?.from ?? '/dashboard'} replace />;
  return <Outlet />;
};

const RequireAccount: React.FC = () => (
  <ProtectedRoute>
    <Outlet />
  </ProtectedRoute>
);

const AppRouter: React.FC = () => {
  const dispatch = useAppDispatch();
  const isChecking = useAppSelector((state) => state.auth.isChecking);
  const isSignedIn = useAppSelector((state) => state.auth.user !== null);

  useEffect(() => {
    if (isSignedIn) return;
    const checkSession = () => {
      if (localStorage.getItem('token')) void dispatch(getCurrentUser());
    };
    checkSession();
    // Opened without internet, the app could not ask who this is.
    window.addEventListener('online', checkSession);
    return () => window.removeEventListener('online', checkSession);
  }, [dispatch, isSignedIn]);

  useEffect(() => {
    if (!isChecking) void keepPushInStep();
  }, [isChecking, isSignedIn]);

  if (isChecking) return <FullPageSpinner />;

  return (
    <BrowserRouter>
      <PageMeta />
      <ErrorBoundary>
        <Suspense fallback={<FullPageSpinner />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/terms" element={<TermsPage />} />
            <Route path="/privacy" element={<PrivacyPage />} />
            <Route path="/join" element={<Join />} />
            <Route path="/reply" element={<Reply />} />
            <Route path="/unauthorized" element={<UnauthorizedPage />} />
            <Route element={<SignedOutOnly />}>
              <Route path="/login" element={<LoginForm />} />
              <Route path="/register" element={<RegisterForm />} />
              <Route path="/forgot-password" element={<ForgotPassword />} />
            </Route>

            <Route path="/dashboard" element={<DashboardLayout />}>
              <Route index element={<HomeForRole />} />

              {/* Open to everyone */}
              <Route path="issues" element={<Issues />} />
              <Route path="issues/new" element={<CreateIssue />} />
              <Route path="issues/:id" element={<IssueDetail />} />
              <Route path="maps" element={<Maps />} />
              <Route path="track" element={<TrackReport />} />
              <Route path="records" element={<TrackRecords />} />

              <Route element={<RequireAccount />}>
                <Route path="citizen" element={<Dashboard />} />
                <Route path="notifications" element={<Notifications />} />
                <Route path="settings" element={<Settings />} />
              </Route>
              <Route
                path="official"
                element={
                  <ProtectedRoute requiredRole="official">
                    <OfficialDashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="contractor"
                element={
                  <ProtectedRoute requiredRole="contractor">
                    <ContractorDashboard />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin"
                element={
                  <ProtectedRoute requiredRole="admin">
                    <AdminDashboard />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<NotFoundPage />} />
            </Route>

            {/* Short addresses that are easy to type or print */}
            <Route path="/issues" element={<Navigate to="/dashboard/issues" replace />} />
            <Route path="/report" element={<Navigate to="/dashboard/issues/new" replace />} />
            <Route path="/track" element={<Navigate to="/dashboard/track" replace />} />
            <Route path="/maps" element={<Navigate to="/dashboard/maps" replace />} />
            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </Suspense>
      </ErrorBoundary>
      <Suspense fallback={null}>
        <ChatWidget />
      </Suspense>
    </BrowserRouter>
  );
};

export default AppRouter;
