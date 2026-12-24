import React, { useCallback, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, MapPin, Share2 } from 'lucide-react';
import { useAppSelector } from '../store';
import { useAsync } from '../hooks/useAsync';
import { issuesAPI } from '../services/realApi';
import FixCheck from '../components/issues/FixCheck';
import { PriorityBadge, StatusBadge } from '../components/issues/IssueBadges';
import IssueAIPanel from '../components/issues/IssueAIPanel';
import IssueComments from '../components/issues/IssueComments';
import IssueTimeline from '../components/issues/IssueTimeline';
import OfficialActions from '../components/issues/OfficialActions';
import OfficialReference from '../components/issues/OfficialReference';
import ReportContentButton from '../components/issues/ReportContentButton';
import SupportButton from '../components/issues/SupportButton';
import PinPickerMap from '../components/maps/PinPickerMap';
import { ErrorNotice, Spinner } from '../components/ui/Feedback';
import { panelClass, secondaryButton } from '../components/ui/styles';
import { getApiErrorMessage } from '../utils/apiError';
import { formatDate } from '../utils/formatters';
import { listGuestReports, removeGuestReport } from '../utils/guestReports';
import { isOpen } from '../utils/issueStatus';
import { extractIssueCoordinates, formatAccuracyLabel } from '../utils/location';

const Photo: React.FC<{ src: string; label: string }> = ({ src, label }) => (
  <figure>
    <a href={src} target="_blank" rel="noreferrer">
      <img
        src={src}
        alt={label}
        className="w-full h-56 object-cover rounded-lg border border-white/10"
      />
    </a>
    <figcaption className="mt-1.5 text-sm text-gray-300">{label}</figcaption>
  </figure>
);

const IssueDetail: React.FC = () => {
  const { id = '' } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const user = useAppSelector((state) => state.auth.user);
  const [notice, setNotice] = useState('');

  const load = useCallback(async () => {
    const [issue, history, verifications] = await Promise.all([
      issuesAPI.getIssue(id),
      issuesAPI.getTimeline(id),
      issuesAPI.getVerifications(id),
    ]);
    return {
      data: { issue: issue.data, history: history.data, verifications: verifications.data },
    };
  }, [id]);
  const { data, error, isLoading, reload } = useAsync(load, 'Could not load this issue.');

  if (!data && isLoading) return <Spinner label="Loading issue" />;
  if (!data) {
    return (
      <div className="p-4 sm:p-6 max-w-4xl mx-auto space-y-4">
        <ErrorNotice message={error} onRetry={reload} />
        <Link to="/dashboard/issues" className="text-blue-400 underline">
          All issues
        </Link>
      </div>
    );
  }

  const { issue, history, verifications } = data;
  const isAdmin = user?.role === 'admin';
  const isOfficial = isAdmin || (user?.role === 'official' && user.is_verified);
  const canClaim = Boolean(user) && listGuestReports().some((report) => report.id === issue.id);
  const before = issue.before_photo ?? issue.images[0]?.image;
  const extraPhotos = issue.images.filter((item) => item.image !== before);
  const pin = extractIssueCoordinates(issue);
  const accuracy = formatAccuracyLabel(issue.accuracy_m);
  const isOverdue =
    isOpen(issue.status) && issue.sla_due_at !== null && new Date(issue.sla_due_at) < new Date();

  const share = async () => {
    const url = window.location.href;
    try {
      if (navigator.share) await navigator.share({ title: issue.title, url });
      else {
        await navigator.clipboard.writeText(url);
        setNotice('Link copied.');
      }
    } catch {
      // The person closed the share sheet.
    }
  };

  const claim = async () => {
    try {
      await issuesAPI.claim(issue.id);
      removeGuestReport(issue.id);
      setNotice('This report is now in your account.');
      await reload();
    } catch (cause) {
      setNotice(getApiErrorMessage(cause, 'Could not add this report to your account.'));
    }
  };

  const remove = async () => {
    if (!window.confirm('Delete this report for good? This cannot be undone.')) return;
    try {
      await issuesAPI.deleteIssue(issue.id);
      navigate('/dashboard/issues', { replace: true });
    } catch (cause) {
      setNotice(getApiErrorMessage(cause, 'Could not delete this report.'));
    }
  };

  return (
    <div className="p-4 sm:p-6 pb-24 max-w-4xl mx-auto space-y-6">
      <Link
        to="/dashboard/issues"
        className="min-h-[44px] inline-flex items-center gap-2 text-sm text-gray-400 hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" /> All issues
      </Link>

      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={issue.status} />
          <PriorityBadge priority={issue.priority} />
          <span className="text-sm text-gray-400">{issue.category_name}</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold text-white break-words">{issue.title}</h1>
        <p className="text-sm text-gray-400">
          <span className="font-mono">{issue.tracking_code}</span> · reported by{' '}
          {issue.reported_by_name} on {formatDate(issue.created_at)}
        </p>
        <div className="flex flex-wrap items-start gap-3">
          <button type="button" onClick={share} className={secondaryButton}>
            <Share2 className="h-4 w-4" /> Share
          </button>
          {canClaim && (
            <button type="button" onClick={claim} className={secondaryButton}>
              Add to my account
            </button>
          )}
        </div>
        {notice && <p role="status" className="text-sm text-emerald-300">{notice}</p>}
        {issue.is_hidden && (
          <p className="text-sm text-orange-300">A moderator has hidden this from the public.</p>
        )}
      </header>

      <FixCheck key={`check-${issue.updated_at}`} issue={issue} onDone={reload} />

      <section className={`${panelClass} space-y-6`}>
        <p className="text-gray-200 whitespace-pre-wrap break-words">{issue.description}</p>
        {(before || issue.after_photo) && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {before && <Photo src={before} label="Before" />}
            {issue.after_photo && <Photo src={issue.after_photo} label="After, from the official" />}
          </div>
        )}
        {extraPhotos.length > 0 && (
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
            {extraPhotos.map((item, index) => (
              <Photo key={item.id} src={item.image} label={`Photo ${index + 2}`} />
            ))}
          </div>
        )}
        <SupportButton issue={issue} onChange={reload} />
      </section>

      <section className={panelClass}>
        <h2 className="text-lg font-semibold text-white mb-1">What happened so far</h2>
        <p className="text-sm text-gray-400 mb-5">
          {issue.assigned_to_name
            ? `Responsible: ${issue.assigned_to_name}.`
            : 'No official has taken this on yet.'}{' '}
          {isOpen(issue.status) && issue.sla_due_at && (
            <span className={isOverdue ? 'text-red-300' : undefined}>
              {isOverdue ? 'Target date passed' : 'Target date'}: {formatDate(issue.sla_due_at)}.
            </span>
          )}
        </p>
        <IssueTimeline history={history} verifications={verifications} />
      </section>

      {isOfficial && (
        <OfficialActions
          key={`actions-${issue.status}`}
          issue={issue}
          isAdmin={isAdmin}
          onDone={reload}
        />
      )}

      <OfficialReference
        key={`reference-${issue.id}-${issue.official_token}`}
        issue={issue}
        canEdit={issue.is_reporter || isOfficial}
        onSaved={reload}
      />

      <section className={panelClass}>
        <h2 className="text-lg font-semibold text-white mb-2 flex items-center gap-2">
          <MapPin className="h-5 w-5 text-red-400" /> Location
        </h2>
        <p className="text-sm text-gray-300 mb-3">
          {[issue.area, issue.address].filter(Boolean).join(', ') ||
            (pin ? 'Pinned on the map' : 'No location given')}
        </p>
        {pin && (
          <>
            <PinPickerMap
              latitude={pin.latitude}
              longitude={pin.longitude}
              readOnly
              heightClassName="h-52"
              ariaLabel="Issue location on the map"
            />
            {accuracy && <p className="mt-2 text-xs text-gray-400">{accuracy}</p>}
          </>
        )}
      </section>

      {user && (
        <IssueAIPanel
          issueId={issue.id}
          currentPriority={issue.priority}
          canOverridePriority={issue.is_reporter || isOfficial}
          onPriorityUpdated={reload}
        />
      )}

      <IssueComments issueId={issue.id} />

      <footer className="flex flex-wrap items-start justify-between gap-4">
        {!issue.is_reporter && <ReportContentButton issue={issue.id} />}
        {user && (issue.is_reporter || isAdmin) && (
          <button
            type="button"
            onClick={remove}
            className="min-h-[36px] text-xs text-red-300 hover:text-red-200"
          >
            Delete this report
          </button>
        )}
      </footer>
    </div>
  );
};

export default IssueDetail;
