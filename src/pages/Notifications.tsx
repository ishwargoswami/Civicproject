import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Bell, Check, CheckCheck, ExternalLink, Loader2 } from 'lucide-react';
import PushInvite from '../components/notifications/PushInvite';
import { useAppDispatch, useAppSelector } from '../store';
import {
  fetchNotifications,
  markAllAsRead,
  markAsRead,
  notificationPath,
} from '../store/slices/notificationsSlice';

const Notifications: React.FC = () => {
  const dispatch = useAppDispatch();
  const { notifications, unreadCount, isLoading, error } = useAppSelector(
    (state) => state.notifications,
  );

  useEffect(() => {
    dispatch(fetchNotifications(50));
  }, [dispatch]);

  return (
    <div className="p-4 sm:p-6 pb-24 sm:pb-8 max-w-4xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <div className="min-w-0">
          <h1 className="text-2xl sm:text-3xl font-bold text-white mb-1 flex items-center gap-2">
            <Bell className="h-6 w-6 text-blue-400 shrink-0" />
            <span>Notifications</span>
          </h1>
          <p className="text-sm text-gray-400">
            {unreadCount > 0
              ? `${unreadCount} unread ${unreadCount === 1 ? 'notification' : 'notifications'}`
              : 'All caught up'}
          </p>
        </div>

        {notifications.length > 0 && unreadCount > 0 && (
          <button
            type="button"
            onClick={() => dispatch(markAllAsRead())}
            className="w-full sm:w-auto min-h-[44px] px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg text-sm font-medium transition-colors inline-flex items-center justify-center gap-2"
          >
            <CheckCheck className="h-4 w-4 text-emerald-400" />
            <span>Mark all as read</span>
          </button>
        )}
      </div>

      <PushInvite />

      {error && (
        <div
          role="alert"
          className="mb-4 rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300"
        >
          {error}
        </div>
      )}

      {isLoading ? (
        <div className="py-12 flex justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-blue-400" />
        </div>
      ) : notifications.length === 0 ? (
        <div className="bg-white/5 border border-white/10 rounded-xl p-8 text-center">
          <Bell className="h-12 w-12 text-gray-500 mx-auto mb-3" />
          <h2 className="text-lg font-semibold text-white mb-1">
            No notifications yet
          </h2>
          <p className="text-sm text-gray-400 mb-4">
            Status updates on issues you report or follow will appear here.
          </p>
          <Link
            to="/dashboard/issues"
            className="inline-flex items-center justify-center min-h-[44px] px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium transition-colors"
          >
            Browse Issues
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {notifications.map((item) => (
            <div
              key={item.id}
              className={`rounded-xl border p-4 transition-colors ${
                item.isRead
                  ? 'bg-white/5 border-white/10'
                  : 'bg-blue-500/10 border-blue-500/30'
              }`}
            >
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex items-center gap-2">
                    {!item.isRead && (
                      <span
                        className="h-2 w-2 rounded-full bg-blue-400 shrink-0"
                        aria-label="Unread"
                      />
                    )}
                    <h2 className="text-sm sm:text-base font-semibold text-white break-words">
                      {item.title}
                    </h2>
                  </div>
                  <p className="text-sm text-gray-300 break-words">
                    {item.message}
                  </p>
                  <p className="text-xs text-gray-500">
                    {item.createdAt
                      ? new Date(item.createdAt).toLocaleString()
                      : ''}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {notificationPath(item) && (
                    <Link
                      to={notificationPath(item)!}
                      onClick={() => !item.isRead && dispatch(markAsRead(item.id))}
                      className="min-h-[44px] px-3 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg text-xs font-medium inline-flex items-center gap-1.5 transition-colors"
                    >
                      <span>Open</span>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </Link>
                  )}
                  {!item.isRead && (
                    <button
                      type="button"
                      onClick={() => dispatch(markAsRead(item.id))}
                      aria-label={`Mark notification "${item.title}" as read`}
                      className="min-h-[44px] min-w-[44px] px-3 py-2 bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 rounded-lg text-xs font-medium inline-flex items-center justify-center gap-1 transition-colors"
                    >
                      <Check className="h-4 w-4" />
                      <span>Read</span>
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default Notifications;
