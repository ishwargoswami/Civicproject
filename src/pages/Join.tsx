import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import PlacePicker from '../components/area/PlacePicker';
import Footer from '../components/Footer';
import { ErrorNotice, Spinner } from '../components/ui/Feedback';
import Logo from '../components/ui/Logo';
import {
  inputClass,
  panelClass,
  primaryButton,
  secondaryButton,
  selectClass,
} from '../components/ui/styles';
import { useAsync } from '../hooks/useAsync';
import { type JoinKind, type JoinRequest, officialsAPI } from '../services/officialsApi';
import { useAppDispatch, useAppSelector } from '../store';
import { getCurrentUser } from '../store/slices/authSlice';
import { getApiErrorMessage } from '../utils/apiError';
import { APP_NAME } from '../utils/brand';
import { formatDate } from '../utils/formatters';
import type { MyArea } from '../utils/myArea';

const KINDS: Record<JoinKind, { label: string; position: string }> = {
  representative: { label: 'Ward member or other elected representative', position: 'Ward 4 member' },
  officer: { label: 'Municipal or panchayat officer', position: 'Ward engineer' },
  contractor: { label: 'Contractor', position: 'Site manager' },
  city_team: { label: 'City repair team', position: 'Team leader' },
};
const RADIUS_CHOICES = [2, 5, 10, 25, 50];

const labelClass = 'block text-sm font-medium text-gray-300';

const JoinForm: React.FC<{ onSent: (request: JoinRequest) => void }> = ({ onSent }) => {
  const [kind, setKind] = useState<JoinKind>('officer');
  const [position, setPosition] = useState('');
  const [organization, setOrganization] = useState('');
  const [proof, setProof] = useState('');
  const [place, setPlace] = useState<MyArea | null>(null);
  const [radius, setRadius] = useState(5);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');
  const isOfficial = kind === 'representative' || kind === 'officer';

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!place) {
      setError('Choose the place you work in.');
      return;
    }
    setIsSaving(true);
    setError('');
    try {
      const { data } = await officialsAPI.askToJoin({
        kind,
        position: position.trim(),
        organization_name: organization.trim(),
        proof: proof.trim(),
        area_name: place.name.slice(0, 120),
        area_latitude: place.latitude,
        area_longitude: place.longitude,
        area_radius_km: radius,
      });
      onSent(data.request);
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'Could not send your request.'));
      setIsSaving(false);
    }
  };

  return (
    <form onSubmit={submit} aria-label="Ask to join" className="space-y-5">
      <label className={labelClass}>
        I am a
        <select
          value={kind}
          onChange={(event) => setKind(event.target.value as JoinKind)}
          className={`${selectClass} mt-1.5`}
        >
          {Object.entries(KINDS).map(([value, { label }]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label className={labelClass}>
        {isOfficial ? 'Your office' : 'Name of your company or team'}
        <input
          required
          maxLength={isOfficial ? 100 : 150}
          value={organization}
          onChange={(event) => setOrganization(event.target.value)}
          placeholder={isOfficial ? 'For example Mandvi Municipality' : 'For example ABC Works'}
          className={`${inputClass} mt-1.5`}
        />
      </label>
      <label className={labelClass}>
        {isOfficial ? 'Your position' : 'Your position (optional)'}
        <input
          required={isOfficial}
          maxLength={100}
          value={position}
          onChange={(event) => setPosition(event.target.value)}
          placeholder={`For example ${KINDS[kind].position}`}
          className={`${inputClass} mt-1.5`}
        />
      </label>
      <fieldset className="space-y-3">
        <legend className={`${labelClass} mb-1.5`}>Where do you work?</legend>
        {place ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-sm text-white break-words">{place.name}, within</p>
            <select
              aria-label="How far your area reaches"
              value={radius}
              onChange={(event) => setRadius(Number(event.target.value))}
              className={`${selectClass} !w-auto`}
            >
              {RADIUS_CHOICES.map((km) => (
                <option key={km} value={km}>
                  {km} km
                </option>
              ))}
            </select>
            <button type="button" onClick={() => setPlace(null)} className={secondaryButton}>
              Change place
            </button>
          </div>
        ) : (
          <PlacePicker onPick={setPlace} />
        )}
      </fieldset>
      <label className={labelClass}>
        How can we check this?
        <textarea
          required
          rows={3}
          maxLength={500}
          value={proof}
          onChange={(event) => setProof(event.target.value)}
          placeholder="A web page that lists you, or an office phone number we can call"
          className={`${inputClass} mt-1.5`}
        />
        <span className="mt-1.5 block text-xs font-normal text-gray-400">
          Only administrators read this. Please do not write Aadhaar or other ID numbers.
        </span>
      </label>
      <ErrorNotice message={error} />
      <button type="submit" disabled={isSaving} className={primaryButton}>
        {isSaving ? 'Sending...' : 'Ask to join'}
      </button>
    </form>
  );
};

/** For signed-in people: where their request stands, or the form. */
const MyRequest: React.FC = () => {
  const dispatch = useAppDispatch();
  const user = useAppSelector((state) => state.auth.user)!;
  const { data, setData, error, isLoading, reload } = useAsync(
    officialsAPI.getMyJoinRequest,
    'Could not load your request.',
  );
  const request = data?.request;
  const hasAccess = user.role === 'admin' || (user.role !== 'citizen' && user.is_verified);

  // Approved while this page still had the old account in memory.
  const isNews = request?.status === 'approved' && !hasAccess;
  useEffect(() => {
    if (isNews) void dispatch(getCurrentUser());
  }, [dispatch, isNews]);

  if (hasAccess) {
    return (
      <div className="space-y-4">
        <p className="text-gray-200">Your account has access.</p>
        <Link to="/dashboard" className={primaryButton}>
          Open your work page
        </Link>
      </div>
    );
  }
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (isLoading || !data) return <Spinner label="Loading your request" />;
  if (request?.status === 'waiting') {
    return (
      <p role="status" className="text-gray-200">
        We got your request on {formatDate(request.created_at)} as {request.kind_label.toLowerCase()}{' '}
        for {request.organization_name}. An administrator checks it. You get a notification with
        the answer.
      </p>
    );
  }
  return (
    <div className="space-y-5">
      {request?.status === 'rejected' && (
        <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200 break-words">
          Your last request was not accepted. Reason: {request.note} You can send a new one.
        </p>
      )}
      <JoinForm onSent={(sent) => setData({ request: sent })} />
    </div>
  );
};

const BENEFITS = [
  {
    title: 'Ward members and officers',
    text: 'See the problems in your area in one list. Take one on, or pass it to the right officer or contractor. People see that it is moving, so they do not have to ask again and again.',
  },
  {
    title: 'Contractors and city teams',
    text: 'Get one list of jobs. Danger comes first, then the longest wait. Add a photo when the work is done, and build a record of good repairs.',
  },
  {
    title: 'What the public sees',
    text: 'Your name, your position, and how long each problem stayed with you. Averages appear only after five finished turns. The person who reported the problem confirms the repair.',
  },
];

const Join: React.FC = () => {
  const user = useAppSelector((state) => state.auth.user);
  const location = useLocation();
  return (
    <div className="min-h-screen bg-black text-white">
      <main className="max-w-3xl mx-auto px-4 py-8 sm:py-12 space-y-8">
        <Link to="/" className="inline-flex items-center gap-2 min-h-[44px] hover:opacity-80">
          <Logo className="h-8 w-8" />
          <span className="text-lg font-bold">{APP_NAME}</span>
        </Link>
        <div className="space-y-3">
          <h1 className="text-3xl sm:text-4xl font-bold">For officials and contractors</h1>
          <p className="text-gray-300">
            Citizens report potholes, garbage, blocked drains and dead streetlights here. Answer
            them where they already look. Joining is free. {APP_NAME} is independent and not a
            government website.
          </p>
        </div>
        <div className="space-y-5">
          {BENEFITS.map((item) => (
            <section key={item.title}>
              <h2 className="text-lg font-semibold">{item.title}</h2>
              <p className="mt-1 text-gray-300">{item.text}</p>
            </section>
          ))}
        </div>
        <section className={panelClass}>
          <h2 className="text-xl font-semibold">Ask to join</h2>
          <p className="mt-1 mb-5 text-sm text-gray-400">
            Tell us where you work. We check it, then your work page opens.
          </p>
          {user ? (
            <MyRequest />
          ) : (
            <div className="space-y-4">
              <p className="text-gray-200">First you need a free account.</p>
              <div className="flex flex-wrap gap-3">
                <Link to="/register" state={{ from: location }} className={primaryButton}>
                  Create an account
                </Link>
                <Link to="/login" state={{ from: location }} className={secondaryButton}>
                  Sign in
                </Link>
              </div>
            </div>
          )}
        </section>
      </main>
      <Footer />
    </div>
  );
};

export default Join;
