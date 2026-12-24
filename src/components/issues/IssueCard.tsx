import React from 'react';
import { Link } from 'react-router-dom';
import { Calendar, MapPin, MessageCircle, Users } from 'lucide-react';
import type { Issue } from '../../types/issue';
import { describeHolder, isLate } from '../../utils/chain';
import { formatDate } from '../../utils/formatters';
import { PriorityBadge, StatusBadge } from './IssueBadges';

const IssueCard: React.FC<{ issue: Issue; footer?: React.ReactNode }> = ({ issue, footer }) => {
  const photo = issue.before_photo ?? issue.images[0]?.image;
  return (
    <article className="bg-white/5 border border-white/10 rounded-xl p-4 hover:bg-white/10 transition-colors min-w-0">
      <Link to={`/dashboard/issues/${issue.id}`} className="flex gap-4 min-w-0">
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <StatusBadge status={issue.status} />
            <PriorityBadge priority={issue.priority} />
          </div>
          <h3 className="text-base font-semibold text-white break-words">{issue.title}</h3>
          <p className="mt-1 text-sm text-gray-400 line-clamp-2 break-words">{issue.description}</p>
          <p className="mt-3 flex items-center gap-1.5 text-sm text-gray-400 min-w-0">
            <MapPin className="h-4 w-4 shrink-0" />
            <span className="truncate">
              {issue.area || issue.address || (issue.latitude ? 'Pinned on the map' : 'No location given')}
            </span>
          </p>
          {issue.with_now && (
            <p
              className={`mt-1 text-sm break-words ${
                isLate(issue.with_now) ? 'text-red-300' : 'text-gray-300'
              }`}
            >
              {describeHolder(issue.with_now)}
              {isLate(issue.with_now) && ', late'}
            </p>
          )}
          <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-400">
            <span className="inline-flex items-center gap-1" title="Supporters">
              <Users className="h-3.5 w-3.5" /> {issue.supporter_count}
              <span className="sr-only">supporters</span>
            </span>
            <span className="inline-flex items-center gap-1" title="Comments">
              <MessageCircle className="h-3.5 w-3.5" /> {issue.comments_count}
              <span className="sr-only">comments</span>
            </span>
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5" /> {formatDate(issue.created_at)}
            </span>
          </p>
        </div>
        {photo && (
          <img
            src={photo}
            alt=""
            loading="lazy"
            className="w-20 h-20 sm:w-28 sm:h-28 object-cover rounded-lg shrink-0"
          />
        )}
      </Link>
      {footer && <div className="mt-4 pt-3 border-t border-white/10">{footer}</div>}
    </article>
  );
};

export default IssueCard;
