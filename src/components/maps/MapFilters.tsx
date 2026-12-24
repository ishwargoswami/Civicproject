import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { X, Filter, AlertTriangle, RotateCcw } from 'lucide-react';
import { useAppDispatch, useAppSelector } from '../../store';
import type { MapFilters as Filters } from '../../services/mapsApi';
import { fetchMapData } from '../../store/slices/mapsSlice';

interface MapFiltersProps {
  onClose: () => void;
}

const MapFilters: React.FC<MapFiltersProps> = ({ onClose }) => {
  const dispatch = useAppDispatch();
  const { filters } = useAppSelector((state) => state.maps);

  const [localFilters, setLocalFilters] = useState({
    issue_status: filters.issue_status || [],
    issue_priority: filters.issue_priority || [],
    date_from: filters.date_from || '',
    date_to: filters.date_to || '',
  });

  const issueStatusOptions = [
    { value: 'reported', label: 'Reported', color: 'bg-red-500' },
    { value: 'assigned', label: 'Assigned', color: 'bg-amber-500' },
    { value: 'in_progress', label: 'In Progress', color: 'bg-blue-500' },
    { value: 'resolved', label: 'Resolved', color: 'bg-emerald-500' },
    { value: 'reopened', label: 'Reopened', color: 'bg-orange-500' },
    { value: 'closed', label: 'Closed', color: 'bg-gray-500' },
  ];

  const issuePriorityOptions = [
    { value: 'low', label: 'Low', color: 'bg-gray-500' },
    { value: 'medium', label: 'Medium', color: 'bg-yellow-500' },
    { value: 'high', label: 'High', color: 'bg-orange-500' },
    { value: 'critical', label: 'Critical', color: 'bg-red-500' },
  ];

  const toggleArrayFilter = (
    key: 'issue_status' | 'issue_priority',
    value: string,
  ) => {
    setLocalFilters((prev) => {
      const current = prev[key];
      const next = current.includes(value)
        ? current.filter((item) => item !== value)
        : [...current, value];
      return { ...prev, [key]: next };
    });
  };

  const handleApplyFilters = () => {
    const nextFilters: Filters = { ...filters };
    if (localFilters.issue_status.length > 0) {
      nextFilters.issue_status = localFilters.issue_status;
    } else {
      delete nextFilters.issue_status;
    }

    if (localFilters.issue_priority.length > 0) {
      nextFilters.issue_priority = localFilters.issue_priority;
    } else {
      delete nextFilters.issue_priority;
    }

    if (localFilters.date_from) {
      nextFilters.date_from = localFilters.date_from;
    } else {
      delete nextFilters.date_from;
    }

    if (localFilters.date_to) {
      nextFilters.date_to = localFilters.date_to;
    } else {
      delete nextFilters.date_to;
    }

    void dispatch(fetchMapData(nextFilters));
    onClose();
  };

  const handleReset = () => {
    setLocalFilters({
      issue_status: [],
      issue_priority: [],
      date_from: '',
      date_to: '',
    });
    void dispatch(fetchMapData({}));
    onClose();
  };

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      className="bg-slate-900/95 backdrop-blur-md border border-white/20 rounded-xl p-5 max-h-[75vh] overflow-y-auto shadow-xl"
    >
      <div className="flex justify-between items-center mb-5">
        <h3 className="text-lg font-semibold text-white flex items-center space-x-2">
          <Filter className="h-5 w-5 text-blue-400" />
          <span>Filter Issues</span>
        </h3>
        <div className="flex items-center space-x-2">
          <button
            type="button"
            onClick={handleReset}
            className="flex items-center space-x-1 text-xs text-gray-300 hover:text-white px-2.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close filters"
            className="text-gray-400 hover:text-white transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="space-y-4">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="h-4 w-4 text-red-400" />
            <h4 className="text-sm font-medium text-white">Status</h4>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {issueStatusOptions.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => toggleArrayFilter('issue_status', option.value)}
                className={`flex items-center space-x-2 p-2 rounded-lg text-xs transition-colors ${
                  localFilters.issue_status.includes(option.value)
                    ? 'bg-white/15 text-white border border-white/25'
                    : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10'
                }`}
              >
                <div className={`w-2.5 h-2.5 rounded-full ${option.color}`} />
                <span>{option.label}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-4">
          <h4 className="text-sm font-medium text-white">Priority &amp; Dates</h4>
          <div className="grid grid-cols-2 gap-2">
            {issuePriorityOptions.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => toggleArrayFilter('issue_priority', option.value)}
                className={`flex items-center space-x-2 p-2 rounded-lg text-xs transition-colors ${
                  localFilters.issue_priority.includes(option.value)
                    ? 'bg-white/15 text-white border border-white/25'
                    : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10'
                }`}
              >
                <div className={`w-2.5 h-2.5 rounded-full ${option.color}`} />
                <span>{option.label}</span>
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2 pt-2">
            <input
              type="date"
              value={localFilters.date_from}
              onChange={(e) =>
                setLocalFilters((prev) => ({ ...prev, date_from: e.target.value }))
              }
              aria-label="Filter from date"
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <input
              type="date"
              value={localFilters.date_to}
              onChange={(e) =>
                setLocalFilters((prev) => ({ ...prev, date_to: e.target.value }))
              }
              aria-label="Filter to date"
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-white text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>
      </div>

      <div className="flex justify-end space-x-3 mt-6 pt-4 border-t border-white/10">
        <button
          type="button"
          onClick={onClose}
          className="px-4 py-2 text-sm text-gray-400 hover:text-white transition-colors"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={handleApplyFilters}
          className="px-5 py-2 text-sm bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 transition-all duration-200"
        >
          Apply Filters
        </button>
      </div>
    </motion.div>
  );
};

export default MapFilters;
