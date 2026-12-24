import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAppDispatch, useAppSelector } from '../../store';
import { loginUser } from '../../store/slices/authSlice';
import { ErrorNotice } from '../ui/Feedback';
import { inputClass, primaryButton } from '../ui/styles';
import AuthShell from './AuthShell';
import PasswordInput from './PasswordInput';

/** The router sends signed-in people on to the page they came from. */
const LoginForm: React.FC = () => {
  const dispatch = useAppDispatch();
  const location = useLocation();
  const { isLoading, error } = useAppSelector((state) => state.auth);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    void dispatch(loginUser({ email: email.trim(), password }));
  };

  return (
    <AuthShell title="Welcome back" subtitle="Sign in to support, comment and get updates">
      <form onSubmit={submit} className="space-y-5">
        <ErrorNotice message={error ?? ''} />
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
        <PasswordInput id="password" label="Password" value={password} onChange={setPassword} />
        <Link to="/forgot-password" className="inline-block text-sm text-blue-400 hover:text-blue-300">
          Forgot your password?
        </Link>
        <button type="submit" disabled={isLoading} className={`${primaryButton} w-full`}>
          {isLoading ? 'Signing in...' : 'Sign in'}
        </button>
        <p className="text-center text-sm text-gray-400">
          New here?{' '}
          <Link to="/register" state={location.state} className="text-blue-400 hover:text-blue-300">
            Create an account
          </Link>
        </p>
        <p className="text-center text-sm text-gray-400">
          You can also{' '}
          <Link to="/dashboard/issues/new" className="text-blue-400 hover:text-blue-300">
            report a problem without an account
          </Link>
          .
        </p>
      </form>
    </AuthShell>
  );
};

export default LoginForm;
