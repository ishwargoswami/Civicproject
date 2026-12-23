import React, { useEffect, useState } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Users,
  CheckCircle,
  Clock,
  Plus,
  BarChart3,
  Map,
  Bell,
  ThumbsUp,
  MessageCircle,
  Settings,
} from 'lucide-react';
import { RootState, AppDispatch } from '../store';
import { fetchIssues } from '../store/slices/issuesSlice';
import { countOpenIssues } from '../utils/issueStatus';
import AIInsightsPanel from '../components/issues/AIInsightsPanel';

const Dashboard: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const { user } = useSelector((state: RootState) => state.auth);
  const { issues } = useSelector((state: RootState) => state.issues);

  const [activeTab, setActiveTab] = useState<'overview' | 'my_activity' | 'local_updates'>('overview');

  useEffect(() => {
    dispatch(fetchIssues({ limit: 20 }));
  }, [dispatch]);

  const openCount = countOpenIssues(issues);
  const inProgressCount = issues.filter((i: any) => i.status === 'in_progress').length;
  const resolvedCount = issues.filter((i: any) => i.status === 'resolved').length;

  const personalStats = [
    {
      title: 'Issues Reported',
      value: issues.length,
      icon: AlertTriangle,
      color: 'text-red-400',
      bgColor: 'bg-red-500/10',
      borderColor: 'border-red-500/20',
      change: issues.length ? `${resolvedCount} resolved` : 'No issues yet',
      details: `Open: ${openCount} | Resolved: ${resolvedCount}`,
    },
    {
      title: 'Open Issues',
      value: openCount,
      icon: Clock,
      color: 'text-yellow-400',
      bgColor: 'bg-yellow-500/10',
      borderColor: 'border-yellow-500/20',
      change: openCount ? 'Active in queue' : 'All caught up',
      details: 'Reported, assigned, in progress, or reopened',
    },
    {
      title: 'In Progress',
      value: inProgressCount,
      icon: Users,
      color: 'text-blue-400',
      bgColor: 'bg-blue-500/10',
      borderColor: 'border-blue-500/20',
      change: inProgressCount ? 'Work underway' : 'None in progress',
      details: 'Currently being addressed',
    },
    {
      title: 'Resolved Issues',
      value: resolvedCount,
      icon: CheckCircle,
      color: 'text-green-400',
      bgColor: 'bg-green-500/10',
      borderColor: 'border-green-500/20',
      change: 'Verified outcomes',
      details: 'Counted from real issue data',
    },
  ];

  const myRecentIssues = issues.slice(0, 5).map((issue: any) => ({
    id: String(issue.id),
    title: issue.title,
    status: issue.status,
    priority: issue.priority,
    reportedDate: issue.created_at,
    department: issue.category_name || 'Civic issue',
    likes: issue.votes ?? 0,
    comments: issue.comments_count ?? 0,
  }));

  const localUpdates = issues.slice(0, 5).map((issue: any) => ({
    id: String(issue.id),
    title: issue.title,
    description: `${issue.address || 'Local area'} — status: ${String(issue.status).replace('_', ' ')}`,
    severity: issue.priority === 'high' || issue.priority === 'critical' ? 'high' : 'medium',
    timeAgo: new Date(issue.created_at).toLocaleDateString(),
  }));

  const tabs = [
    { id: 'overview', label: 'Overview', icon: BarChart3 },
    { id: 'my_activity', label: 'My Activity', icon: Users },
    { id: 'local_updates', label: 'Local Updates', icon: Bell },
  ];

  return (
    <div className="p-4 sm:p-6 pb-24 sm:pb-8 overflow-x-hidden">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="mb-6 sm:mb-8"
      >
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2 break-words">
              Welcome back, {user?.first_name || 'Citizen'}!
            </h1>
            <p className="text-sm sm:text-base text-gray-400">
              Report local issues, support neighbours, and track fixes through verification
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Link
              to="/dashboard/issues/new"
              className="flex-1 sm:flex-initial min-h-[44px] flex items-center justify-center px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors text-sm font-medium whitespace-nowrap"
            >
              <Plus className="h-4 w-4 mr-2 shrink-0" />
              Report Issue
            </Link>
            <Link
              to="/dashboard/issues"
              className="flex-1 sm:flex-initial min-h-[44px] flex items-center justify-center px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors text-sm font-medium whitespace-nowrap"
            >
              <AlertTriangle className="h-4 w-4 mr-2 shrink-0" />
              Browse Issues
            </Link>
          </div>
        </div>
      </motion.div>

      {/* Tabs */}
      <div className="mb-6 sm:mb-8">
        <div className="border-b border-white/10">
          <nav className="flex flex-wrap sm:flex-nowrap gap-x-4 gap-y-1 sm:gap-8">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as 'overview' | 'my_activity' | 'local_updates')}
                className={`min-h-[44px] flex items-center py-2.5 sm:py-3 px-1 border-b-2 font-medium text-xs sm:text-sm whitespace-nowrap transition-colors shrink-0 ${
                  activeTab === tab.id
                    ? 'border-blue-500 text-blue-400'
                    : 'border-transparent text-gray-400 hover:text-gray-300'
                }`}
              >
                <tab.icon className="h-4 w-4 sm:h-5 sm:w-5 mr-1.5 sm:mr-2 shrink-0" />
                {tab.label}
              </button>
            ))}
          </nav>
        </div>
      </div>

      {/* Overview Tab */}
      {activeTab === 'overview' && (
        <div className="space-y-8">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {personalStats.map((stat, index) => (
              <motion.div
                key={stat.title}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
                className={`${stat.bgColor} ${stat.borderColor} border rounded-xl p-4 sm:p-6 min-w-0`}
              >
                <div className="flex items-center justify-between mb-4">
                  <div className={`p-3 ${stat.bgColor} rounded-lg`}>
                    <stat.icon className={`h-6 w-6 ${stat.color}`} />
                  </div>
                </div>
                <h3 className="text-2xl font-bold text-white mb-1">{stat.value}</h3>
                <p className="text-gray-400 text-sm mb-2">{stat.title}</p>
                <p className="text-xs text-blue-400 mb-2">{stat.change}</p>
                <p className="text-xs text-gray-500">{stat.details}</p>
              </motion.div>
            ))}
          </div>

          {/* Quick Actions */}
          <div className="bg-white/5 border border-white/10 rounded-xl p-6">
            <h3 className="text-xl font-semibold text-white mb-6">Quick Actions</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Link
                to="/dashboard/issues/new"
                className="flex flex-col items-center p-4 bg-white/5 rounded-lg hover:bg-white/10 transition-colors"
              >
                <AlertTriangle className="h-8 w-8 text-red-400 mb-2" />
                <span className="text-white text-sm">Report Issue</span>
              </Link>
              <Link
                to="/dashboard/issues"
                className="flex flex-col items-center p-4 bg-white/5 rounded-lg hover:bg-white/10 transition-colors"
              >
                <Clock className="h-8 w-8 text-blue-400 mb-2" />
                <span className="text-white text-sm">Track Issues</span>
              </Link>
              <Link
                to="/dashboard/maps"
                className="flex flex-col items-center p-4 bg-white/5 rounded-lg hover:bg-white/10 transition-colors"
              >
                <Map className="h-8 w-8 text-purple-400 mb-2" />
                <span className="text-white text-sm">View Map</span>
              </Link>
              <Link
                to="/dashboard/settings"
                className="flex flex-col items-center p-4 bg-white/5 rounded-lg hover:bg-white/10 transition-colors"
              >
                <Settings className="h-8 w-8 text-gray-300 mb-2" />
                <span className="text-white text-sm">Settings</span>
              </Link>
            </div>
          </div>

          <AIInsightsPanel />
        </div>
      )}

      {/* My Activity Tab */}
      {activeTab === 'my_activity' && (
        <div className="space-y-8">
          <div className="bg-white/5 border border-white/10 rounded-xl p-6">
            <h3 className="text-xl font-semibold text-white mb-6 flex items-center">
              <AlertTriangle className="h-6 w-6 mr-2 text-red-400" />
              Recent Issues
            </h3>
            <div className="space-y-4">
              {myRecentIssues.length === 0 && (
                <p className="text-gray-400 text-sm">
                  No issues reported yet — report the first one near you.
                </p>
              )}
              {myRecentIssues.map((issue) => (
                <div key={issue.id} className="bg-white/5 rounded-lg p-4 border border-white/10">
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="flex-1 min-w-0">
                      <div className="flex flex-wrap items-center gap-2 mb-2">
                        <span
                          className={`px-2 py-1 rounded-full text-xs ${
                            issue.status === 'resolved'
                              ? 'bg-green-500/20 text-green-400'
                              : issue.status === 'in_progress'
                                ? 'bg-blue-500/20 text-blue-400'
                                : 'bg-gray-500/20 text-gray-400'
                          }`}
                        >
                          {issue.status.replace('_', ' ')}
                        </span>
                        <span
                          className={`px-2 py-1 rounded-full text-xs ${
                            issue.priority === 'high'
                              ? 'bg-red-500/20 text-red-400'
                              : issue.priority === 'medium'
                                ? 'bg-yellow-500/20 text-yellow-400'
                                : 'bg-gray-500/20 text-gray-400'
                          }`}
                        >
                          {issue.priority} priority
                        </span>
                      </div>
                      <h4 className="text-white font-medium mb-1">{issue.title}</h4>
                      <p className="text-gray-400 text-sm">Category: {issue.department}</p>
                      <p className="text-gray-500 text-xs">
                        Reported: {new Date(issue.reportedDate).toLocaleDateString()}
                      </p>
                      <div className="flex items-center space-x-4 mt-2 text-xs text-gray-400">
                        <span className="flex items-center">
                          <ThumbsUp className="h-3 w-3 mr-1" />
                          {issue.likes}
                        </span>
                        <span className="flex items-center">
                          <MessageCircle className="h-3 w-3 mr-1" />
                          {issue.comments}
                        </span>
                      </div>
                    </div>
                    <Link
                      to={`/dashboard/issues/${issue.id}`}
                      className="min-h-[44px] px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm inline-flex items-center justify-center shrink-0"
                    >
                      View Details
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Local Updates Tab */}
      {activeTab === 'local_updates' && (
        <div className="space-y-8">
          <div className="bg-white/5 border border-white/10 rounded-xl p-6">
            <h3 className="text-xl font-semibold text-white mb-6 flex items-center">
              <Bell className="h-6 w-6 mr-2 text-yellow-400" />
              Local Issue Updates
            </h3>
            <div className="space-y-4">
              {localUpdates.length === 0 && (
                <p className="text-gray-400 text-sm">No local updates yet.</p>
              )}
              {localUpdates.map((update) => (
                <div key={update.id} className="bg-white/5 rounded-lg p-4 border border-white/10">
                  <div className="flex items-start gap-3">
                    <div
                      className={`p-2 rounded-full shrink-0 ${
                        update.severity === 'high'
                          ? 'bg-red-500/20 text-red-400'
                          : 'bg-yellow-500/20 text-yellow-400'
                      }`}
                    >
                      <AlertTriangle className="h-4 w-4" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <h4 className="text-white font-medium mb-1 break-words">{update.title}</h4>
                      <p className="text-gray-400 text-sm mb-2 break-words">{update.description}</p>
                      <p className="text-gray-500 text-xs">{update.timeAgo}</p>
                    </div>
                    <span
                      className={`px-2 py-1 rounded-full text-xs ${
                        update.severity === 'high'
                          ? 'bg-red-500/20 text-red-400'
                          : 'bg-yellow-500/20 text-yellow-400'
                      }`}
                    >
                      {update.severity}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Dashboard;
