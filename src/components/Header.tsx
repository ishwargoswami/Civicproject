import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useSelector } from 'react-redux';
import { Menu, X, Heart } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { RootState } from '../store';

const Header = () => {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const { isAuthenticated, user } = useSelector((state: RootState) => state.auth);

  const hasToken = typeof localStorage !== 'undefined' ? localStorage.getItem('token') : null;
  const isUserAuthenticated = isAuthenticated && !!user && !!hasToken;

  const navItems = [
    { name: 'Home', href: '#home' },
    { name: 'How It Works', href: '#how-it-works' },
    { name: 'Categories', href: '#categories' },
  ];

  return (
    <header className="fixed top-0 left-0 right-0 z-50 bg-black/95 backdrop-blur-lg border-b border-white/10 safe-pt">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between items-center py-3 sm:py-4 gap-2">
          <motion.div
            className="flex items-center min-w-0"
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.5 }}
          >
            <Link
              to="/"
              className="flex items-center space-x-2 hover:opacity-80 transition-opacity min-h-[44px] min-w-0"
            >
              <Heart className="h-7 w-7 sm:h-8 sm:w-8 text-blue-500 shrink-0" />
              <span className="text-base sm:text-xl font-bold text-white truncate">
                Social Good &amp; Civic Tech
              </span>
            </Link>
          </motion.div>

          {/* Desktop Navigation */}
          <nav className="hidden md:flex items-center space-x-6 shrink-0">
            {navItems.map((item, index) => (
              <motion.a
                key={item.name}
                href={item.href}
                className="text-gray-300 hover:text-white transition-colors duration-200 relative group py-2"
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.1 }}
              >
                {item.name}
                <span className="absolute bottom-1 left-0 w-0 h-0.5 bg-blue-500 group-hover:w-full transition-all duration-300" />
              </motion.a>
            ))}
            <Link
              to="/dashboard/issues"
              className="text-gray-300 hover:text-white transition-colors duration-200 py-2"
            >
              Track Issues
            </Link>
            <Link
              to={isUserAuthenticated ? '/dashboard' : '/login'}
              className="text-gray-300 hover:text-white transition-colors duration-200 py-2"
            >
              {isUserAuthenticated ? 'Dashboard' : 'Sign in'}
            </Link>
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.5, delay: 0.3 }}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
            >
              <Link
                to="/dashboard/issues/new"
                className="bg-gradient-to-r from-blue-500 to-purple-600 text-white px-5 py-2.5 rounded-full hover:from-blue-600 hover:to-purple-700 transition-all duration-200 shadow-lg hover:shadow-xl inline-flex items-center min-h-[44px]"
              >
                Report an Issue
              </Link>
            </motion.div>
          </nav>

          {/* Mobile Menu Button */}
          <button
            type="button"
            aria-label={isMenuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={isMenuOpen}
            className="md:hidden text-white min-w-[44px] min-h-[44px] flex items-center justify-center rounded-lg hover:bg-white/10 transition-colors shrink-0"
            onClick={() => setIsMenuOpen(!isMenuOpen)}
          >
            {isMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Overlay + Drawer */}
      <AnimatePresence>
        {isMenuOpen && (
          <>
            <div
              onClick={() => setIsMenuOpen(false)}
              className="md:hidden fixed inset-0 top-[68px] bg-black/75 z-40"
              aria-hidden="true"
            />
            <motion.div
              className="md:hidden absolute top-full left-0 right-0 z-50 bg-gray-950 border-b border-white/15 shadow-2xl"
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.2 }}
            >
              <nav className="px-4 py-4 space-y-1">
                {navItems.map((item) => (
                  <a
                    key={item.name}
                    href={item.href}
                    className="flex items-center min-h-[44px] px-3 rounded-lg text-gray-200 hover:text-white hover:bg-white/10 transition-colors"
                    onClick={() => setIsMenuOpen(false)}
                  >
                    {item.name}
                  </a>
                ))}
                <Link
                  to="/dashboard/issues"
                  className="flex items-center min-h-[44px] px-3 rounded-lg text-gray-200 hover:text-white hover:bg-white/10 transition-colors"
                  onClick={() => setIsMenuOpen(false)}
                >
                  Track Issues
                </Link>
                <Link
                  to={isUserAuthenticated ? '/dashboard' : '/login'}
                  className="flex items-center min-h-[44px] px-3 rounded-lg text-gray-200 hover:text-white hover:bg-white/10 transition-colors"
                  onClick={() => setIsMenuOpen(false)}
                >
                  {isUserAuthenticated ? 'Dashboard' : 'Sign in'}
                </Link>
                <div className="pt-2">
                  <Link
                    to="/dashboard/issues/new"
                    className="w-full min-h-[44px] bg-gradient-to-r from-blue-500 to-purple-600 text-white px-6 py-3 rounded-full hover:from-blue-600 hover:to-purple-700 transition-all duration-200 flex items-center justify-center font-medium"
                    onClick={() => setIsMenuOpen(false)}
                  >
                    Report an Issue
                  </Link>
                </div>
              </nav>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </header>
  );
};

export default Header;
