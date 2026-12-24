import React, { useCallback, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAppSelector } from '../../store';
import { useAsync } from '../../hooks/useAsync';
import { issuesAPI, moderationAPI } from '../../services/realApi';
import type { IssueComment } from '../../types/issue';
import { getApiErrorMessage } from '../../utils/apiError';
import { formatDate } from '../../utils/formatters';
import { ErrorNotice, Pagination, Spinner } from '../ui/Feedback';
import { inputClass, panelClass, primaryButton } from '../ui/styles';
import ReportContentButton from './ReportContentButton';

const PAGE_SIZE = 20;

const CommentItem: React.FC<{
  comment: IssueComment;
  viewerId?: number;
  onBlock: (comment: IssueComment) => void;
}> = ({ comment, viewerId, onBlock }) => (
  <li className="py-4">
    <p className="text-sm">
      <span className="font-medium text-white">{comment.user_name}</span>{' '}
      <span className="text-gray-400">· {formatDate(comment.created_at)}</span>
    </p>
    <p className="mt-1 text-sm text-gray-300 whitespace-pre-wrap break-words">{comment.content}</p>
    {viewerId !== comment.user && (
      <div className="mt-1 flex flex-wrap items-start gap-x-5">
        <ReportContentButton comment={comment.id} />
        {viewerId && (
          <button
            type="button"
            onClick={() => onBlock(comment)}
            className="min-h-[36px] text-xs text-gray-400 hover:text-white"
          >
            Block {comment.user_name}
          </button>
        )}
      </div>
    )}
    {comment.replies.length > 0 && (
      <ul className="ml-4 pl-4 border-l border-white/10">
        {comment.replies.map((reply) => (
          <CommentItem key={reply.id} comment={reply} viewerId={viewerId} onBlock={onBlock} />
        ))}
      </ul>
    )}
  </li>
);

const IssueComments: React.FC<{ issueId: string }> = ({ issueId }) => {
  const user = useAppSelector((state) => state.auth.user);
  const location = useLocation();
  const [page, setPage] = useState(1);
  const [text, setText] = useState('');
  const [isPosting, setIsPosting] = useState(false);
  const [actionError, setActionError] = useState('');
  const load = useCallback(() => issuesAPI.getComments(issueId, page), [issueId, page]);
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load comments.');

  const post = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsPosting(true);
    setActionError('');
    try {
      await issuesAPI.addComment(issueId, text.trim());
      setText('');
      // Oldest first, so a new comment is on the last page.
      const last = Math.ceil(((data?.count ?? 0) + 1) / PAGE_SIZE);
      if (last === page) await reload();
      else setPage(last);
    } catch (cause) {
      setActionError(getApiErrorMessage(cause, 'Could not post your comment.'));
    } finally {
      setIsPosting(false);
    }
  };

  const block = async (comment: IssueComment) => {
    if (!window.confirm(`Hide everything ${comment.user_name} writes? You can undo this in Settings.`)) {
      return;
    }
    try {
      await moderationAPI.block(comment.user);
      if (page === 1) await reload();
      else setPage(1);
    } catch (cause) {
      setActionError(getApiErrorMessage(cause, 'Could not block this person.'));
    }
  };

  return (
    <section className={panelClass}>
      <h2 className="text-lg font-semibold text-white mb-4">Comments</h2>
      {user ? (
        <form onSubmit={post} className="flex flex-col sm:flex-row gap-3">
          <textarea
            aria-label="Add a comment"
            rows={2}
            maxLength={2000}
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="Add useful detail, for example when it is worst"
            className={inputClass}
          />
          <button type="submit" disabled={!text.trim() || isPosting} className={primaryButton}>
            {isPosting ? 'Posting...' : 'Post'}
          </button>
        </form>
      ) : (
        <p className="text-sm text-gray-400">
          <Link to="/login" state={{ from: location }} className="text-blue-400 underline">
            Sign in
          </Link>{' '}
          to comment.
        </p>
      )}
      <div className="mt-3">
        <ErrorNotice message={actionError || error} />
      </div>
      {isLoading && !data && <Spinner label="Loading comments" />}
      {data && data.count === 0 && <p className="py-4 text-sm text-gray-400">No comments yet.</p>}
      {data && (
        <>
          <ul className="divide-y divide-white/10">
            {data.results.map((comment) => (
              <CommentItem key={comment.id} comment={comment} viewerId={user?.id} onBlock={block} />
            ))}
          </ul>
          <Pagination page={page} pageSize={PAGE_SIZE} count={data.count} onChange={setPage} />
        </>
      )}
    </section>
  );
};

export default IssueComments;
