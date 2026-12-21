import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Shield } from 'lucide-react';

const PrivacyPage: React.FC = () => {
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
            <Shield className="h-6 w-6 text-emerald-400 shrink-0" />
            <h1 className="text-2xl sm:text-3xl font-bold text-white">Privacy Policy</h1>
          </div>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">Information We Collect</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              We store your account name, email address for authentication and OTP verification, optional phone number if you enable WhatsApp alerts, and the location coordinates and photos you explicitly submit with an issue report.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">How Location &amp; Contact Data Are Protected</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              Public issue feeds show your display name and the confirmed issue pin. Your email address and phone number are never exposed on public issue responses. Location capture only runs when you choose to share GPS coordinates or place a pin on the map.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">Managing Your Preferences</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              You can update your profile details, remove a verified phone number, or change notification settings at any time in Dashboard Settings.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
};

export default PrivacyPage;
