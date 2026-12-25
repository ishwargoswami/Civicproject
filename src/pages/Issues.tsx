import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import AreaBar from '../components/area/AreaBar';
import { useAsync } from '../hooks/useAsync';
import { useLocalArea } from '../hooks/useLocalArea';
import { issuesAPI } from '../services/realApi';
import IssueCard from '../components/issues/IssueCard';
import { ErrorNotice, Pagination, Spinner } from '../components/ui/Feedback';
import { inputClass, primaryButton, secondaryButton, selectClass } from '../components/ui/styles';
import type { AreaParams, Issue, Page } from '../types/issue';
import { CANONICAL_CATEGORIES, STATUS_LABELS } from '../utils/issueStatus';
import { setAreaScope } from '../utils/myArea';

const PAGE_SIZE = 20;
const NOT_READY = { data: null as Page<Issue> | null };

const FILTERS = [
  {
    name: 'category',
    label: 'Category',
    options: CANONICAL_CATEGORIES.map(({ slug, name }) => [slug, name]),
  },
  {
    name: 'status',
    label: 'Status',
    options: [['open', 'Not fixed yet'], ...Object.entries(STATUS_LABELS)],
  },
  {
    name: 'ordering',
    label: 'Sort',
    options: [['-supporter_count', 'Most supported']],
  },
];

/** Filters live in the address bar, so a view can be shared and survives "back". */
const Issues: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const query = params.toString();
  const search = params.get('search') ?? '';
  const [text, setText] = useState(search);
  const page = Math.max(1, Number(params.get('page')) || 1);

  const change = useCallback(
    (name: string, value: string) =>
      setParams((current) => {
        const next = new URLSearchParams(current);
        if (value) next.set(name, value);
        else next.delete(name);
        if (name !== 'page') next.delete('page');
        return next;
      }),
    [setParams],
  );

  useEffect(() => setText(search), [search]);
  useEffect(() => {
    if (text.trim() === search) return;
    const timer = setTimeout(() => change('search', text.trim()), 400);
    return () => clearTimeout(timer);
  }, [text, search, change]);

  // A contractor's queue is one list, wherever the reader lives.
  const isQueue = params.has('organization');
  const { isNear, isReady: isAreaReady, paramsKey, radius } = useLocalArea();
  const areaKey = isQueue ? '{}' : paramsKey;
  const isReady = isQueue || isAreaReady;
  const load = useCallback(
    async (): Promise<{ data: Page<Issue> | null }> =>
      isReady
        ? await issuesAPI.getIssues({
            ...Object.fromEntries(new URLSearchParams(query)),
            ...(JSON.parse(areaKey) as AreaParams),
            page_size: PAGE_SIZE,
          })
        : NOT_READY,
    [query, areaKey, isReady],
  );
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load issues.');

  // Page 3 of one place means nothing in another.
  const shownArea = useRef(areaKey);
  useEffect(() => {
    if (!isReady || shownArea.current === areaKey) return;
    shownArea.current = areaKey;
    if (page > 1) change('page', '');
  }, [areaKey, isReady, page, change]);

  return (
    <div className="p-4 sm:p-6 pb-24 max-w-6xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white">
            {isQueue ? 'Work queue' : 'Issues'}
          </h1>
          <p className="text-sm text-gray-400">
            {isQueue
              ? 'In the order the work should be done: danger, longest wait, most supporters'
              : 'What neighbours reported, and what happened next'}
          </p>
        </div>
        <Link to="/dashboard/issues/new" className={primaryButton}>
          <Plus className="h-4 w-4" /> Report an issue
        </Link>
      </div>

      <div className="mb-6">
        {isQueue ? (
          <Link to="/dashboard/issues" className={secondaryButton}>
            Show all issues
          </Link>
        ) : (
          <AreaBar radius={radius} />
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400 pointer-events-none" />
          <input
            type="search"
            aria-label="Search issues"
            placeholder="Search text, area or code"
            value={text}
            onChange={(event) => setText(event.target.value)}
            className={`${inputClass} !pl-9`}
          />
        </div>
        {FILTERS.map((filter) => (
          <select
            key={filter.name}
            aria-label={filter.label}
            value={params.get(filter.name) ?? ''}
            onChange={(event) => change(filter.name, event.target.value)}
            className={selectClass}
          >
            <option value="">{filter.name === 'ordering' ? 'Newest first' : `${filter.label}: all`}</option>
            {filter.options.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        ))}
      </div>

      <ErrorNotice message={error} onRetry={reload} />
      {isLoading || !isReady ? (
        <Spinner label="Loading issues" />
      ) : (
        data &&
        !error && (
          <>
            <p className="mb-3 text-sm text-gray-400">
              {data.count === 1 ? '1 issue' : `${data.count} issues`}
            </p>
            {data.count === 0 && (
              <div className="py-12 text-center text-gray-300 space-y-4">
                <p>
                  {query
                    ? 'Nothing matches here.'
                    : isNear
                      ? 'Nothing is reported near you yet. Report the first one.'
                      : 'No issues yet. Report the first one.'}
                </p>
                {isNear && !isQueue && (
                  <button
                    type="button"
                    onClick={() => setAreaScope('all')}
                    className={secondaryButton}
                  >
                    Look in all of India
                  </button>
                )}
              </div>
            )}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {data.results.map((issue) => (
                <IssueCard key={issue.id} issue={issue} />
              ))}
            </div>
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              count={data.count}
              onChange={(next) => change('page', next > 1 ? String(next) : '')}
            />
          </>
        )
      )}
    </div>
  );
};

export default Issues;
