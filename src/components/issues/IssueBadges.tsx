import React from 'react';
import type { IssuePriority, IssueStatus } from '../../types/issue';
import { PRIORITY_STYLES, STATUS_LABELS, STATUS_STYLES } from '../../utils/issueStatus';

export const StatusBadge: React.FC<{ status: IssueStatus }> = ({ status }) => (
  <span className={`px-2.5 py-1 rounded-full text-xs font-medium border ${STATUS_STYLES[status]}`}>
    {STATUS_LABELS[status]}
  </span>
);

export const PriorityBadge: React.FC<{ priority: IssuePriority }> = ({ priority }) => (
  <span className={`px-2 py-1 rounded text-xs capitalize ${PRIORITY_STYLES[priority]}`}>
    {priority}
  </span>
);
