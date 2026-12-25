import { Link } from 'react-router-dom';
import { Github, Linkedin } from 'lucide-react';
import { APP_NAME, TAGLINE } from '../utils/brand';
import Logo from './ui/Logo';

const Footer = () => {
  const socialLinks = [
    {
      icon: Github,
      href: 'https://github.com/ishwargoswami/Civicproject',
      label: 'GitHub',
    },
    {
      icon: Linkedin,
      href: 'https://www.linkedin.com/in/ishwar-goswami',
      label: 'LinkedIn',
    },
  ];

  const footerSections = [
    {
      title: 'Support',
      links: [
        { label: 'Report Issue', to: '/dashboard/issues/new' },
        { label: 'Track a Report', to: '/dashboard/track' },
        { label: 'For Officials and Contractors', to: '/join' },
        { label: 'Terms of Service', to: '/terms' },
        { label: 'Privacy Policy', to: '/privacy' },
      ],
    },
  ];

  return (
    <footer className="bg-black border-t border-white/10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mb-8">
          {/* Brand Section */}
          <div className="md:col-span-2">
            <div className="flex items-center space-x-2 mb-4">
              <Logo className="h-7 w-7" />
              <span className="text-lg font-bold text-white">{APP_NAME}</span>
            </div>
            <p className="text-gray-400 mb-6">
              {TAGLINE}
            </p>
            <div className="flex space-x-4">
              {socialLinks.map((social) => (
                <a
                  key={social.label}
                  href={social.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-gray-400 hover:text-white transition-colors duration-200"
                  aria-label={social.label}
                >
                  <social.icon className="h-5 w-5" />
                </a>
              ))}
            </div>
          </div>

          {/* Footer Links */}
          {footerSections.map((section) => (
            <div key={section.title}>
              <h4 className="text-white font-semibold mb-4">{section.title}</h4>
              <ul className="space-y-2">
                {section.links.map((link) => (
                  <li key={link.label}>
                    <Link
                      to={link.to}
                      className="text-gray-400 hover:text-white transition-colors duration-200"
                    >
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="border-t border-white/10 pt-8 flex flex-col md:flex-row justify-between items-center">
          <p className="text-gray-400 text-sm">
            © {new Date().getFullYear()} {APP_NAME} All rights reserved.
          </p>
          <p className="text-gray-400 text-sm mt-4 md:mt-0">
            Built with ❤️ for positive social impact
          </p>
        </div>
      </div>
    </footer>
  );
};

export default Footer;