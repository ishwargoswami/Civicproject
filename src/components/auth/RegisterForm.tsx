import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { authAPI } from '../../services/realApi';
import { useAppDispatch, useAppSelector } from '../../store';
import { clearError, registerUser } from '../../store/slices/authSlice';
import { getApiErrorMessage } from '../../utils/apiError';
import { ErrorNotice } from '../ui/Feedback';
import { inputClass, primaryButton } from '../ui/styles';
import AuthShell from './AuthShell';
import CodeInput from './CodeInput';
import PasswordInput from './PasswordInput';

const FIELDS = [
  { name: 'firstName', label: 'First name', type: 'text', autoComplete: 'given-name' },
  { name: 'lastName', label: 'Last name', type: 'text', autoComplete: 'family-name' },
  { name: 'email', label: 'Email address', type: 'email', autoComplete: 'email' },
] as const;

const RegisterForm: React.FC = () => {
  const dispatch = useAppDispatch();
  const location = useLocation();
  const { isLoading, error: registerError } = useAppSelector((state) => state.auth);
  const [step, setStep] = useState<'form' | 'code'>('form');
  const [form, setForm] = useState({ firstName: '', lastName: '', email: '', password: '' });
  const [code, setCode] = useState('');
  const [isEmailVerified, setIsEmailVerified] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    dispatch(clearError());
  }, [dispatch]);

  const run = async (action: () => Promise<unknown>, fallback: string) => {
    setIsSending(true);
    setError('');
    try {
      await action();
      return true;
    } catch (cause) {
      setError(getApiErrorMessage(cause, fallback));
      return false;
    } finally {
      setIsSending(false);
    }
  };

  const sendCode = () =>
    run(() => authAPI.sendOTP(form.email), 'Could not send the code. Please try again.');

  const submitForm = async (event: React.FormEvent) => {
    event.preventDefault();
    dispatch(clearError());
    if (isEmailVerified) await dispatch(registerUser(form));
    else if (await sendCode()) setStep('code');
  };

  const submitCode = async (event: React.FormEvent) => {
    event.preventDefault();
    const isRight = await run(
      () => authAPI.verifyOTP(form.email, code),
      'That code did not work. Please try again.',
    );
    if (!isRight) return;
    setIsEmailVerified(true);
    const result = await dispatch(registerUser(form));
    // For example a password that is too common: fix it without a new code.
    if (registerUser.rejected.match(result)) setStep('form');
  };

  const isBusy = isLoading || isSending;

  if (step === 'code') {
    return (
      <AuthShell title="Check your email" subtitle={`We sent a code to ${form.email}`}>
        <form onSubmit={submitCode} className="space-y-5">
          <ErrorNotice message={error} />
          <CodeInput value={code} onChange={setCode} onResend={sendCode} />
          <button type="submit" disabled={isBusy} className={`${primaryButton} w-full`}>
            {isBusy ? 'Checking...' : 'Create account'}
          </button>
          <button
            type="button"
            onClick={() => {
              setStep('form');
              setCode('');
              setError('');
            }}
            className="w-full min-h-[44px] text-sm text-gray-400 hover:text-white"
          >
            Change my details
          </button>
        </form>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Create your account" subtitle="Get updates and support your neighbours">
      <form onSubmit={submitForm} className="space-y-5">
        <ErrorNotice message={error || registerError || ''} />
        {FIELDS.map((field) => (
          <div key={field.name}>
            <label htmlFor={field.name} className="block text-sm font-medium text-gray-300 mb-2">
              {field.label}
            </label>
            <input
              id={field.name}
              type={field.type}
              autoComplete={field.autoComplete}
              required
              maxLength={150}
              value={form[field.name]}
              onChange={(event) => {
                if (field.name === 'email') setIsEmailVerified(false);
                setForm({ ...form, [field.name]: event.target.value });
              }}
              className={inputClass}
            />
          </div>
        ))}
        <PasswordInput
          id="password"
          label="Password"
          isNew
          value={form.password}
          onChange={(password) => setForm({ ...form, password })}
        />
        <p className="text-xs text-gray-400">
          Others see your first name and the first letter of your last name.
        </p>
        <label className="flex items-start gap-2 text-sm text-gray-300">
          <input type="checkbox" required className="mt-0.5 h-4 w-4" />
          <span>
            I agree to the{' '}
            <Link to="/terms" className="text-blue-400">
              Terms of Service
            </Link>{' '}
            and{' '}
            <Link to="/privacy" className="text-blue-400">
              Privacy Policy
            </Link>
          </span>
        </label>
        <button type="submit" disabled={isBusy} className={`${primaryButton} w-full`}>
          {isBusy ? 'Please wait...' : 'Continue'}
        </button>
        <p className="text-center text-sm text-gray-400">
          Already have an account?{' '}
          <Link to="/login" state={location.state} className="text-blue-400 hover:text-blue-300">
            Sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
};

export default RegisterForm;
