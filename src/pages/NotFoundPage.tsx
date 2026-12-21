import React from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Home } from 'lucide-react';

const NotFoundPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-black text-white flex items-center justify-center px-4 py-12">
      <div className="max-w-md w-full text-center space-y-5 bg-white/5 border border-white/10 rounded-xl p-6 sm:p-8">
        <div className="mx-auto w-14 h-14 rounded-full bg-amber-500/15 border border-amber-500/30 flex items-center justify-center">
          <AlertTriangle className="h-7 w-7 text-amber-400" />
        </div>
        <div className="space-y-2">
          <h1 className="text-3xl font-bold text-white">404</h1>
          <h2 className="text-xl font-semibold text-white">Page not found</h2>
          <p className="text-sm text-gray-400">
            The page you requested does not exist or may have moved.
          </p>
        </div>
        <div className="flex flex-col sm:flex-row gap-3 justify-center pt-2">
          <Link
            to="/"
            className="min-h-[44px] px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm font-medium inline-flex items-center justify-center gap-2 transition-colors"
          >
            <Home className="h-4 w-4" />
            <span>Back to Home</span>
          </Link>
          <Link
            to="/dashboard"
            className="min-h-[44px] px-5 py-2.5 border border-white/20 hover:bg-white/10 text-white rounded-lg text-sm font-medium inline-flex items-center justify-center transition-colors"
          >
            Open Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
};

export default NotFoundPage;
