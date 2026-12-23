import React, { useEffect, useState } from 'react';
import { useSelector } from 'react-redux';
import { Navigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Users,
  Shield,
  BarChart3,
  AlertTriangle,
  CheckCircle,
  Clock,
  Server,
} from 'lucide-react';
import { RootState } from '../store';
import { issuesAPI } from '../services/realApi';
import { countOpenIssues } from '../utils/issueStatus';
import AIInsightsPanel from '../components/issues/AIInsightsPanel';

interface IssueSummary {
  id: number | string;
  status?: string;
}

const AdminDashboard: React.FC = () => {
  const { user } = useSelector((state: RootState) => state.auth);
  const [activeTab, setActiveTab] = useState<'overview' | 'users' | 'content' | 'system'>('overview');
  const [issues, setIssues] = useState<IssueSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadIssues = async () => {
      try {
        const res = await issuesAPI.getIssues({ limit: 100 });
        if (!active) return;
        const data = Array.isArray(res.data) ? res.data : (res.data?.results ?? []);
        setIssues(data);
        setLoadError(null);
      } catch {
        if (active) {
          setLoadError('Unable to load live issue counts right now.');
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    };
    loadIssues();
    return () => {
      active = false;
    };
  }, []);

  if (!user || user.role !== 'admin') {
    return <Navigate to="/unauthorized" replace />;
  }

  const openCount = countOpenIssues(issues);
  const resolvedCount = issues.filter((i) => i.status === 'resolved').length;
  const closedCount = issues.filter((i) => i.status === 'closed').length;

  const platformStats = [
    {
      title: 'Total Issues',
      value: isLoading ? '...' : String(issues.length),
      icon: AlertTriangle,
      color: 'from-blue-500 to-blue-600',
      details: loadError ?? 'Fetched from live issues API',
    },
    {
      title: 'Open Issues',
      value: isLoading ? '...' : String(openCount),
      icon: Clock,
      color: 'from-yellow-500 to-orange-500',
      details: 'Reported, assigned, in progress, or reopened',
    },
    {
      title: 'Resolved / Closed',
      value: isLoading ? '...' : String(resolvedCount + closedCount),
      icon: CheckCircle,
      color: 'from-green-500 to-green-600',
      details: `Resolved: ${resolvedCount} | Closed: ${closedCount}`,
    },
    {
      title: 'User & System Telemetry',
      value: 'Not available yet',
      icon: Server,
      color: 'from-gray-600 to-gray-700',
      details: 'Admin analytics endpoints are not connected yet',
    },
  ];

  const tabs = [
    { id: 'overview', label: 'Overview', icon: BarChart3 },
    { id: 'users', label: 'User Management', icon: Users },
    { id: 'content', label: 'Content Moderation', icon: Shield },
    { id: 'system', label: 'System Health', icon: Server },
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
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white mb-2">Admin Control Center</h1>
          <p className="text-gray-400">Live issue counts and admin oversight status</p>
        </div>
      </motion.div>

      {/* Tabs */}
      <div className="mb-8">
        <div className="border-b border-white/10">
          <nav className="flex gap-4 sm:gap-8 overflow-x-auto pb-1">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as 'overview' | 'users' | 'content' | 'system')}
                className={`min-h-[44px] shrink-0 flex items-center py-3 px-1 border-b-2 font-medium text-sm whitespace-nowrap transition-colors ${
                  activeTab === tab.id
                    ? 'border-blue-500 text-blue-400'
                    : 'border-transparent text-gray-400 hover:text-gray-300'
                }`}
              >
                <tab.icon className="h-5 w-5 mr-2" />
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
            {platformStats.map((stat, index) => (
              <motion.div
                key={stat.title}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
                className="bg-white/5 border border-white/10 rounded-xl p-6"
              >
                <div className="flex items-center justify-between mb-4">
                  <div className={`p-3 bg-gradient-to-r ${stat.color} rounded-lg`}>
                    <stat.icon className="h-6 w-6 text-white" />
                  </div>
                </div>
                <h3 className="text-2xl font-bold text-white mb-1">{stat.value}</h3>
                <p className="text-gray-400 text-sm mb-2">{stat.title}</p>
                <p className="text-xs text-gray-500">{stat.details}</p>
              </motion.div>
            ))}
          </div>

          <div className="bg-white/5 border border-white/10 rounded-xl p-6">
            <h3 className="text-xl font-semibold text-white mb-3 flex items-center">
              <AlertTriangle className="h-6 w-6 mr-2 text-yellow-400" />
              System Alerts
            </h3>
            <p className="text-gray-400 text-sm">
              Not available yet — automated system alerts will appear here once connected to monitoring.
            </p>
          </div>

          <AIInsightsPanel />
        </div>
      )}

      {/* User Management Tab */}
      {activeTab === 'users' && (
        <div className="bg-white/5 border border-white/10 rounded-xl p-6">
          <h3 className="text-xl font-semibold text-white mb-3">User Management</h3>
          <p className="text-gray-400 text-sm">
            Not available yet — use Django Admin for user and official role approvals.
          </p>
        </div>
      )}

      {/* Content Moderation Tab */}
      {activeTab === 'content' && (
        <div className="bg-white/5 border border-white/10 rounded-xl p-6">
          <h3 className="text-xl font-semibold text-white mb-3">Moderation Queue</h3>
          <p className="text-gray-400 text-sm">
            Not available yet — no flagged-content queue endpoint is connected yet.
          </p>
        </div>
      )}

      {/* System Health Tab */}
      {activeTab === 'system' && (
        <div className="bg-white/5 border border-white/10 rounded-xl p-6">
          <h3 className="text-xl font-semibold text-white mb-3">System Health</h3>
          <p className="text-gray-400 text-sm">
            Not available yet — live infrastructure metrics are not exposed on this endpoint yet.
          </p>
        </div>
      )}
    </div>
  );
};

export default AdminDashboard;
