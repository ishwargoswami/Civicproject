import React from 'react';
import { primaryButton } from '../ui/styles';

/** Shown instead of a blank page, for example when the connection drops while a
 * page is loading, or when a new version replaced the files this tab knows. */
class ErrorBoundary extends React.Component<{ children: React.ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <div className="min-h-screen bg-black flex items-center justify-center text-center px-4">
        <div role="alert">
          <h1 className="text-2xl font-bold text-white mb-2">This page did not load</h1>
          <p className="text-gray-400 mb-6">Check your connection, then try again.</p>
          <button type="button" className={primaryButton} onClick={() => window.location.reload()}>
            Try again
          </button>
        </div>
      </div>
    );
  }
}

export default ErrorBoundary;
