import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, FileText } from 'lucide-react';
import { APP_NAME } from '../utils/brand';

const TermsPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-black text-white px-4 py-8 sm:py-12">
      <div className="max-w-3xl mx-auto space-y-6">
        <Link
          to="/register"
          className="inline-flex items-center gap-2 min-h-[44px] px-3 py-2 text-sm text-blue-400 hover:text-blue-300"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Back to Sign Up</span>
        </Link>

        <div className="bg-white/5 border border-white/10 rounded-xl p-5 sm:p-8 space-y-5">
          <div className="flex items-center gap-3">
            <FileText className="h-6 w-6 text-blue-400 shrink-0" />
            <h1 className="text-2xl sm:text-3xl font-bold text-white">Terms of Service</h1>
          </div>

          <p className="text-sm text-gray-300 leading-relaxed">
            {APP_NAME} is a service that lets residents document local infrastructure, sanitation, water, and streetlighting issues using photos, location pins, and community verification.
          </p>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">Accurate Reporting</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              Submit honest reports backed by genuine photos and accurate map pins. Do not upload harmful, misleading, or unrelated personal media.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">Public Civic Visibility</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              Everything in a report is public: title, description, photos, map pin, and what happened to it. You do not need an account to report. A report you file without one shows no name, and only the device you used can confirm the fix.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">Moderation and Conduct</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              Anyone can report an issue or a comment that is abusive, false, or shows private information. Moderators may hide it and suspend its author. Keep your login credentials secure, and do not pretend to be an official.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
};

export default TermsPage;
