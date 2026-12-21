import React, { useEffect, useRef, useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useSelector, useDispatch } from 'react-redux';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Home,
  AlertTriangle,
  Map,
  Bell,
  Settings,
  LogOut,
  Menu,
  X,
  Heart,
  Sun,
  Moon,
  Check,
  CheckCheck,
} from 'lucide-react';
import { RootState, AppDispatch } from '../../store';
import { logout } from '../../store/slices/authSlice';
import {
  fetchNotifications,
  markAllAsRead,
  markAsRead,
} from '../../store/slices/notificationsSlice';
import { useTheme } from '../../hooks/useTheme';
import { getInitials } from '../../utils/formatters';

const DashboardLayout: React.FC = () => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const bellWrapperRef = useRef<HTMLDivElement | null>(null);

  const location = useLocation();
  const navigate = useNavigate();
  const dispatch = useDispatch<AppDispatch>();

  const { user } = useSelector((state: RootState) => state.auth);
  const notificationsState = useSelector((state: RootState) => state.notifications);
  const notifications = notificationsState?.notifications ?? [];
  const unreadCount = notificationsState?.unreadCount ?? 0;

  const { theme, setTheme } = useTheme();
  const isLightTheme = theme === 'light';

  useEffect(() => {
    if (user) {
      dispatch(fetchNotifications({ limit: 10 }));
    }
  }, [dispatch, user]);

  useEffect(() => {
    if (!notificationsOpen) return;
    const handleOutsideClick = (event: MouseEvent) => {
      if (
        bellWrapperRef.current &&
        !bellWrapperRef.current.contains(event.target as Node)
      ) {
        setNotificationsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [notificationsOpen]);

  const navigationItems = [
    {
      name: 'Dashboard',
      href: '/dashboard',
      icon: Home,
      roles: ['citizen', 'official', 'admin'],
    },
    {
      name: 'Report Issue',
      href: '/dashboard/issues/new',
      icon: AlertTriangle,
      roles: ['citizen', 'official', 'admin'],
    },
    {
      name: 'Issues',
      href: '/dashboard/issues',
      icon: AlertTriangle,
      roles: ['citizen', 'official', 'admin'],
    },
    {
      name: 'Maps',
      href: '/dashboard/maps',
      icon: Map,
      roles: ['citizen', 'official', 'admin'],
    },
    {
      name: 'Notifications',
      href: '/dashboard/notifications',
      icon: Bell,
      roles: ['citizen', 'official', 'admin'],
    },
    {
      name: 'Settings',
      href: '/dashboard/settings',
      icon: Settings,
      roles: ['citizen', 'official', 'admin'],
    },
  ];

  const filteredNavigation = navigationItems.filter(
    (item) => user?.role && item.roles.includes(user.role),
  );

  const initials = getInitials(user?.first_name, user?.last_name, user?.email);

  const handleLogout = () => {
    dispatch(logout());
    navigate('/');
  };

  const handleToggleTheme = () => {
    setTheme(isLightTheme ? 'dark' : 'light');
  };

  return (
    <div className="min-h-screen bg-black text-white flex overflow-x-hidden">
      {/* Opaque Sidebar */}
      <aside
        aria-label="Sidebar navigation"
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-gray-950 border-r border-white/10 transform transition-transform duration-300 ease-in-out lg:translate-x-0 lg:static lg:inset-0 shadow-2xl flex flex-col ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between p-4 sm:p-6 border-b border-white/10 shrink-0">
          <button
            type="button"
            onClick={() => {
              navigate('/');
              setSidebarOpen(false);
            }}
            className="flex items-center space-x-2 hover:opacity-80 transition-opacity cursor-pointer min-h-[44px]"
          >
            <Heart className="h-7 w-7 text-blue-500 shrink-0" />
            <span className="text-lg font-bold text-white">Civic Platform</span>
          </button>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
            className="lg:hidden text-gray-300 hover:text-white min-w-[44px] min-h-[44px] flex items-center justify-center rounded-lg hover:bg-white/10"
          >
            <X className="h-6 w-6" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-4 px-3">
          <div className="space-y-1">
            {filteredNavigation.map((item) => {
              const isActive =
                location.pathname === item.href ||
                (item.href === '/dashboard/issues' &&
                  location.pathname.startsWith('/dashboard/issues') &&
                  location.pathname !== '/dashboard/issues/new');

              return (
                <button
                  type="button"
                  key={item.name}
                  onClick={() => {
                    navigate(item.href);
                    setSidebarOpen(false);
                  }}
                  className={`w-full min-h-[44px] flex items-center px-4 py-2.5 text-left rounded-xl transition-all duration-200 group relative ${
                    isActive
                      ? 'bg-gradient-to-r from-blue-500/25 to-purple-500/25 text-white border border-blue-500/35 shadow-lg'
                      : 'text-gray-300 hover:bg-white/10 hover:text-white'
                  }`}
                >
                  <item.icon
                    className={`h-5 w-5 mr-3 shrink-0 transition-colors ${
                      isActive ? 'text-blue-400' : 'text-gray-400 group-hover:text-white'
                    }`}
                  />
                  <span className="font-medium truncate">{item.name}</span>

                  {item.name === 'Notifications' && unreadCount > 0 && (
                    <span className="ml-auto bg-blue-500 text-white text-xs font-semibold px-2 py-0.5 rounded-full">
                      {unreadCount > 99 ? '99+' : unreadCount}
                    </span>
                  )}

                  {isActive && item.name !== 'Notifications' && (
                    <div className="ml-auto w-2 h-2 bg-blue-400 rounded-full shrink-0" />
                  )}
                </button>
              );
            })}
          </div>
        </nav>

        <div className="p-4 border-t border-white/10 bg-gray-950 shrink-0 safe-pb">
          <div className="flex items-center space-x-3 mb-3 min-w-0">
            <div
              className="w-10 h-10 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full flex items-center justify-center text-sm font-bold text-white shrink-0"
              aria-hidden="true"
            >
              {initials}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-white truncate">
                {user?.first_name} {user?.last_name}
              </p>
              <p className="text-xs text-gray-400 capitalize truncate">
                {user?.role}
              </p>
            </div>
          </div>

          <div className="flex space-x-2">
            <button
              type="button"
              onClick={() => {
                navigate('/dashboard/settings');
                setSidebarOpen(false);
              }}
              aria-label="Open settings"
              className="flex-1 min-h-[44px] flex items-center justify-center px-3 py-2 text-gray-300 hover:text-white hover:bg-white/10 rounded-lg transition-colors"
            >
              <Settings className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={handleLogout}
              aria-label="Log out"
              className="flex-1 min-h-[44px] flex items-center justify-center px-3 py-2 text-gray-300 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top bar */}
        <header className="bg-gray-950 border-b border-white/10 px-4 sm:px-6 py-3 shadow-lg safe-pt relative z-30">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center space-x-2 sm:space-x-4 min-w-0">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open navigation menu"
                aria-expanded={sidebarOpen}
                className="lg:hidden min-w-[44px] min-h-[44px] flex items-center justify-center text-gray-300 hover:text-white hover:bg-white/10 rounded-xl transition-all duration-200 shrink-0"
              >
                <Menu className="h-6 w-6" />
              </button>

              <Link
                to="/dashboard"
                className="lg:hidden text-sm font-semibold text-white truncate"
              >
                Civic Platform
              </Link>

              <div className="hidden lg:block min-w-0">
                <h2 className="text-lg font-semibold text-white truncate">
                  Welcome back, {user?.first_name}
                </h2>
                <p className="text-sm text-gray-400">
                  {new Date().toLocaleDateString('en-US', {
                    weekday: 'long',
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric',
                  })}
                </p>
              </div>
            </div>

            <div className="flex items-center space-x-1.5 sm:space-x-3 shrink-0">
              {/* Notifications Bell */}
              <div className="relative" ref={bellWrapperRef}>
                <button
                  type="button"
                  onClick={() => {
                    const next = !notificationsOpen;
                    setNotificationsOpen(next);
                    if (next) {
                      dispatch(fetchNotifications({ limit: 10 }));
                    }
                  }}
                  aria-label="Notifications"
                  aria-expanded={notificationsOpen}
                  className="relative min-w-[44px] min-h-[44px] flex items-center justify-center text-gray-300 hover:text-white hover:bg-white/10 rounded-xl transition-colors"
                >
                  <Bell className="h-5 w-5" />
                  {unreadCount > 0 && (
                    <span className="absolute top-1.5 right-1.5 min-w-[18px] h-[18px] px-1 bg-blue-500 text-white text-[10px] font-bold rounded-full flex items-center justify-center">
                      {unreadCount > 9 ? '9+' : unreadCount}
                    </span>
                  )}
                </button>

                {notificationsOpen && (
                  <div
                    role="region"
                    aria-label="Recent notifications"
                    className="fixed sm:absolute right-4 sm:right-0 top-16 sm:top-full sm:mt-2 w-[min(360px,calc(100vw-2rem))] bg-gray-950 border border-white/15 rounded-xl shadow-2xl z-50 overflow-hidden"
                  >
                    <div className="flex items-center justify-between px-4 py-3 border-b border-white/10">
                      <span className="text-sm font-semibold text-white">
                        Notifications
                      </span>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={() => dispatch(markAllAsRead())}
                          className="text-xs text-blue-400 hover:text-blue-300 inline-flex items-center gap-1 py-1 px-2 rounded"
                        >
                          <CheckCheck className="h-3.5 w-3.5" />
                          <span>Mark all read</span>
                        </button>
                      )}
                    </div>

                    <div className="max-h-72 overflow-y-auto divide-y divide-white/10">
                      {notifications.length === 0 ? (
                        <p className="p-4 text-sm text-gray-400 text-center">
                          No notifications yet.
                        </p>
                      ) : (
                        notifications.slice(0, 6).map((item) => (
                          <div
                            key={item.id}
                            className={`p-3 flex items-start gap-2.5 ${
                              item.isRead ? 'bg-transparent' : 'bg-blue-500/10'
                            }`}
                          >
                            <div className="min-w-0 flex-1">
                              <p className="text-xs sm:text-sm font-medium text-white break-words">
                                {item.title}
                              </p>
                              <p className="text-xs text-gray-400 mt-0.5 break-words line-clamp-2">
                                {item.message}
                              </p>
                            </div>
                            {!item.isRead && (
                              <button
                                type="button"
                                onClick={() => dispatch(markAsRead(item.id))}
                                aria-label={`Mark notification ${item.title} as read`}
                                className="min-w-[36px] min-h-[36px] flex items-center justify-center text-blue-400 hover:text-blue-300 rounded-lg hover:bg-white/10 shrink-0"
                              >
                                <Check className="h-4 w-4" />
                              </button>
                            )}
                          </div>
                        ))
                      )}
                    </div>

                    <div className="border-t border-white/10 p-2 bg-white/5">
                      <Link
                        to="/dashboard/notifications"
                        onClick={() => setNotificationsOpen(false)}
                        className="w-full min-h-[44px] flex items-center justify-center text-sm font-medium text-blue-400 hover:text-blue-300 rounded-lg hover:bg-white/5 transition-colors"
                      >
                        View all notifications
                      </Link>
                    </div>
                  </div>
                )}
              </div>

              {/* Theme Toggle */}
              <button
                type="button"
                onClick={handleToggleTheme}
                aria-label={isLightTheme ? 'Switch to dark theme' : 'Switch to light theme'}
                className="min-w-[44px] min-h-[44px] flex items-center justify-center text-gray-300 hover:text-white hover:bg-white/10 rounded-xl transition-colors"
              >
                {isLightTheme ? (
                  <Moon className="h-5 w-5" />
                ) : (
                  <Sun className="h-5 w-5" />
                )}
              </button>

              {/* Profile Initials */}
              <Link
                to="/dashboard/settings"
                aria-label="Profile and settings"
                className="min-w-[44px] min-h-[44px] flex items-center justify-center"
              >
                <span className="w-9 h-9 bg-gradient-to-r from-blue-500 to-purple-600 rounded-full flex items-center justify-center text-xs font-bold text-white border border-white/20">
                  {initials}
                </span>
              </Link>

              {/* Quick action CTA (desktop) */}
              <button
                type="button"
                onClick={() => navigate('/dashboard/issues/new')}
                className="hidden sm:flex items-center space-x-2 px-4 min-h-[44px] bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-xl hover:from-blue-600 hover:to-purple-700 transition-all duration-200 shadow-lg"
              >
                <AlertTriangle className="h-4 w-4" />
                <span className="text-sm font-medium">Report Issue</span>
              </button>
            </div>
          </div>
        </header>

        {/* Page content */}
        <main className="flex-1 min-w-0 overflow-x-hidden overflow-y-auto safe-pb">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ duration: 0.3 }}
              className="min-h-full"
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>

      {/* Opaque Sidebar Backdrop for Mobile */}
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 bg-black/80 backdrop-blur-sm z-40 lg:hidden"
          aria-hidden="true"
        />
      )}
    </div>
  );
};

export default DashboardLayout;
