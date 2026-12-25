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
              With an account we store your name, your email address for sign-in and updates, and the phone number, address and bio you choose to add. With a report we store its text, photos and map pin. If you report without an account, we do not ask who you are. Your browser keeps a private key that proves the report is yours. A report you write without internet stays only on your phone until it is sent. If you turn on phone notifications, we store the address your browser gives us for this phone, and its maker (for example Google or Apple) delivers them without being able to read them. Turn them off in Settings at any time.
            </p>
            <p className="text-sm text-gray-300 leading-relaxed">
              If you ask to join as an official or contractor, we store what you write in that form. Only administrators read it, to check that you work there. Once you are approved, your name, position, area and how long you keep each issue are public.
            </p>
            <p className="text-sm text-gray-300 leading-relaxed">
              Questions you send to the assistant are stored with its answers, so a chat can continue and mistakes can be corrected. If you chose an area, its name and rough position go along with the question. Voice typing is done by your browser. Some browsers, such as Chrome, send the sound to their own maker to turn it into text. Our server never receives the sound.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">How Location &amp; Contact Data Are Protected</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              Others see your first name, the first letter of your last name, and the issue pin. Your email address, phone number and official complaint number are never public. Camera and location details hidden inside photos are removed when you send them. We ask for your location only when you choose to share it or when you take a photo. With a photo, we use it once to check that the photo was taken at the place, and do not save it. If the report has no pin yet, it becomes the pin, which is public.
            </p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-semibold text-white">Managing Your Preferences</h2>
            <p className="text-sm text-gray-300 leading-relaxed">
              You can change your profile, turn off emails, and block people at any time in Settings.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
};

export default PrivacyPage;
