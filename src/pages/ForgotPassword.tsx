import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import AuthShell from '../components/auth/AuthShell';
import CodeInput from '../components/auth/CodeInput';
import PasswordInput from '../components/auth/PasswordInput';
import { ErrorNotice } from '../components/ui/Feedback';
import { inputClass, primaryButton } from '../components/ui/styles';
import { authAPI } from '../services/realApi';
import { getApiErrorMessage } from '../utils/apiError';

const ForgotPassword: React.FC = () => {
  const [step, setStep] = useState<'email' | 'reset' | 'done'>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isBusy, setIsBusy] = useState(false);

  const run = async (action: () => Promise<unknown>, next: 'reset' | 'done') => {
    setIsBusy(true);
    setError('');
    try {
      await action();
      setStep(next);
    } catch (cause) {
      setError(getApiErrorMessage(cause, 'That did not work. Please try again.'));
    } finally {
      setIsBusy(false);
    }
  };
  const requestCode = () => run(() => authAPI.requestPasswordReset(email.trim()), 'reset');

  if (step === 'done') {
    return (
      <AuthShell title="Password changed" subtitle="All other devices were signed out">
        <Link to="/login" className={`${primaryButton} w-full`}>
          Sign in
        </Link>
      </AuthShell>
    );
  }

  if (step === 'reset') {
    return (
      <AuthShell
        title="Set a new password"
        subtitle={`If ${email} has an account, a code is on its way`}
      >
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void run(() => authAPI.confirmPasswordReset(email.trim(), code, password), 'done');
          }}
          className="space-y-5"
        >
          <ErrorNotice message={error} />
          <CodeInput value={code} onChange={setCode} onResend={requestCode} />
          <PasswordInput
            id="new-password"
            label="New password"
            isNew
            value={password}
            onChange={setPassword}
          />
          <button type="submit" disabled={isBusy} className={`${primaryButton} w-full`}>
            {isBusy ? 'Saving...' : 'Change password'}
          </button>
        </form>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Forgot your password?" subtitle="We will email you a code to set a new one">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          void requestCode();
        }}
        className="space-y-5"
      >
        <ErrorNotice message={error} />
        <div>
          <label htmlFor="email" className="block text-sm font-medium text-gray-300 mb-2">
            Email address
          </label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={inputClass}
          />
        </div>
        <button type="submit" disabled={isBusy} className={`${primaryButton} w-full`}>
          {isBusy ? 'Sending...' : 'Send the code'}
        </button>
        <p className="text-center text-sm">
          <Link to="/login" className="text-blue-400 hover:text-blue-300">
            Back to sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
};

export default ForgotPassword;
