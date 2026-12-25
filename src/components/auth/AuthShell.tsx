import React from 'react';
import { Link } from 'react-router-dom';
import { Heart } from 'lucide-react';
import { APP_NAME } from '../../utils/brand';

/** Frame shared by the sign-in, sign-up and password screens. */
const AuthShell: React.FC<{ title: string; subtitle: string; children: React.ReactNode }> = ({
  title,
  subtitle,
  children,
}) => (
  <div className="min-h-screen bg-black flex items-center justify-center px-4 py-8 pb-24 sm:pb-12">
    <div className="max-w-md w-full space-y-8">
      <div className="text-center">
        <Link to="/" className="inline-flex items-center gap-2 mb-4 hover:opacity-80">
          <Heart className="h-10 w-10 text-blue-500" />
          <span className="text-2xl font-bold text-white">{APP_NAME}</span>
        </Link>
        <h1 className="text-3xl font-bold text-white">{title}</h1>
        <p className="mt-2 text-gray-400">{subtitle}</p>
      </div>
      {children}
    </div>
  </div>
);

export default AuthShell;
