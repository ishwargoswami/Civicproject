import React from 'react';
import { motion } from 'framer-motion';
import { X, AlertTriangle, CheckCircle, TrendingUp } from 'lucide-react';
import { MapStatistics as MapStatsType } from '../../services/mapsApi';

interface MapStatisticsProps {
  statistics: MapStatsType | null;
  onClose: () => void;
}

const MapStatistics: React.FC<MapStatisticsProps> = ({ statistics, onClose }) => {
  if (!statistics) {
    return (
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.9 }}
        className="bg-slate-950/95 backdrop-blur-md border border-white/20 rounded-xl p-5 w-72 max-w-[calc(100vw-2rem)] shadow-2xl"
      >
        <div className="flex justify-between items-center mb-4">
          <h3 className="text-lg font-semibold text-white">Issue Statistics</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close statistics"
            className="min-w-[44px] min-h-[44px] flex items-center justify-center text-gray-400 hover:text-white transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="text-center py-6">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500 mx-auto mb-3" />
          <p className="text-gray-400 text-sm">Loading statistics...</p>
        </div>
      </motion.div>
    );
  }

  const resolvedIssues = Math.max(0, statistics.total_issues - statistics.open_issues);
  const issueResolutionRate =
    statistics.total_issues > 0
      ? Math.round((resolvedIssues / statistics.total_issues) * 100)
      : 0;

  const stats = [
    {
      label: 'Total Pinned Issues',
      value: statistics.total_issues,
      icon: AlertTriangle,
      color: 'text-red-400',
      bgColor: 'bg-red-400/10',
    },
    {
      label: 'Open Issues',
      value: statistics.open_issues,
      icon: AlertTriangle,
      color: 'text-orange-400',
      bgColor: 'bg-orange-400/10',
    },
    {
      label: 'Resolved / Closed',
      value: resolvedIssues,
      icon: CheckCircle,
      color: 'text-emerald-400',
      bgColor: 'bg-emerald-400/10',
    },
  ];

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9 }}
      className="bg-slate-950/95 backdrop-blur-md border border-white/20 rounded-xl p-5 w-72 max-w-[calc(100vw-2rem)] shadow-2xl"
    >
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold text-white">Issue Statistics</h3>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close statistics"
          className="min-w-[44px] min-h-[44px] flex items-center justify-center text-gray-400 hover:text-white transition-colors"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="space-y-3 mb-5">
        {stats.map((stat) => (
          <div
            key={stat.label}
            className="flex items-center space-x-3 p-3 bg-white/5 rounded-lg"
          >
            <div className={`p-2 rounded-lg ${stat.bgColor}`}>
              <stat.icon className={`h-4 w-4 ${stat.color}`} />
            </div>
            <div className="flex-1">
              <p className="text-xs text-gray-400">{stat.label}</p>
              <p className="text-lg font-semibold text-white">{stat.value}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="p-3 bg-white/5 rounded-lg">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs text-gray-400">Issue Resolution Rate</span>
          <span className="text-xs font-semibold text-white">{issueResolutionRate}%</span>
        </div>
        <div className="w-full bg-gray-700 rounded-full h-2">
          <div
            className="bg-gradient-to-r from-green-500 to-emerald-500 h-2 rounded-full transition-all duration-500"
            style={{ width: `${issueResolutionRate}%` }}
          />
        </div>
      </div>

      {statistics.open_issues > 0 && (
        <div className="mt-4 p-3 bg-blue-500/10 rounded-lg border border-blue-500/20 flex items-center gap-2 text-xs text-blue-300">
          <TrendingUp className="h-4 w-4 shrink-0" />
          <span>{statistics.open_issues} active issues awaiting resolution</span>
        </div>
      )}
    </motion.div>
  );
};

export default MapStatistics;
