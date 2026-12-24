import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, Sparkles } from 'lucide-react';
import { BackgroundBeams } from './ui/BackgroundBeams';
import { TextGenerateEffect } from './ui/TextGenerateEffect';

const Hero = () => {
  return (
    <section id="home" className="relative min-h-screen flex items-center justify-center overflow-hidden bg-black pt-28 pb-24 sm:pt-32 sm:pb-20">
      <BackgroundBeams />
      
      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8 }}
          className="space-y-8"
        >
          <div className="inline-flex items-center space-x-2 bg-gradient-to-r from-blue-500/10 to-purple-500/10 border border-blue-500/20 rounded-full px-5 py-2">
            <Sparkles className="h-4 w-4 text-blue-400" />
            <span className="text-blue-400 text-sm font-medium">Photo, Support, Timeline, Proof</span>
          </div>

          <TextGenerateEffect
            words="Report neighbourhood problems with proof, not paperwork"
            className="text-3xl sm:text-5xl lg:text-6xl font-bold text-white max-w-4xl mx-auto"
          />

          <motion.p
            className="text-lg sm:text-xl text-gray-300 max-w-3xl mx-auto leading-relaxed"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.8, delay: 0.5 }}
          >
            Broken roads, uncollected garbage, blocked drains, or dead streetlights — upload a photo,
            rally neighbours behind the same issue, track every status update, and verify the fix with before/after proof.
          </motion.p>

          <motion.div
            className="flex flex-col sm:flex-row gap-4 justify-center items-center"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.8 }}
          >
            <motion.div
              whileHover={{ scale: 1.05, boxShadow: "0 20px 25px -5px rgba(59, 130, 246, 0.4)" }}
              whileTap={{ scale: 0.95 }}
            >
              <Link
                to="/dashboard/issues/new"
                className="bg-gradient-to-r from-blue-500 to-purple-600 text-white px-8 py-4 rounded-full font-semibold flex items-center space-x-2 hover:from-blue-600 hover:to-purple-700 transition-all duration-200 shadow-2xl"
              >
                <span>Report an Issue</span>
                <ArrowRight className="h-5 w-5" />
              </Link>
            </motion.div>

            <motion.div
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              <Link
                to="/dashboard/issues"
                className="border border-white/20 text-white px-8 py-4 rounded-full font-semibold hover:bg-white/10 transition-all duration-200 backdrop-blur-sm inline-block"
              >
                See what is reported
              </Link>
            </motion.div>
          </motion.div>

          <div className="text-sm text-gray-400">
            No account needed to report.{' '}
            <Link to="/dashboard/track" className="text-blue-400 hover:text-blue-300 underline underline-offset-4">
              Track a report
            </Link>{' '}
            or{' '}
            <Link to="/login" className="text-blue-400 hover:text-blue-300 underline underline-offset-4">
              sign in
            </Link>
          </div>

          <motion.div
            className="grid grid-cols-1 md:grid-cols-3 gap-8 mt-16 max-w-4xl mx-auto"
            initial={{ opacity: 0, y: 40 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 1.2 }}
          >
            <div className="text-center">
              <h3 className="text-3xl font-bold text-white mb-2">Photo-first</h3>
              <p className="text-gray-400">A photo and a pin are enough</p>
            </div>
            <div className="text-center">
              <h3 className="text-3xl font-bold text-white mb-2">Together</h3>
              <p className="text-gray-400">Neighbours back the same issue</p>
            </div>
            <div className="text-center">
              <h3 className="text-3xl font-bold text-white mb-2">Proof</h3>
              <p className="text-gray-400">Before/after photos verify the fix</p>
            </div>
          </motion.div>
        </motion.div>
      </div>

      {/* Gradient Overlay */}
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-black/50 to-black pointer-events-none" />
    </section>
  );
};

export default Hero;