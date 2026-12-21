import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { AlertTriangle, Trash2, Droplets, Lightbulb, ArrowRight } from 'lucide-react';

import { CANONICAL_CATEGORIES } from '../utils/issueStatus';

const CATEGORY_STYLES = {
  road_pothole: { icon: AlertTriangle, accent: 'from-amber-500 to-orange-600' },
  garbage: { icon: Trash2, accent: 'from-emerald-500 to-green-600' },
  water_drainage: { icon: Droplets, accent: 'from-blue-500 to-cyan-600' },
  streetlight: { icon: Lightbulb, accent: 'from-purple-500 to-indigo-600' },
} as const;

const CategoriesSection: React.FC = () => {
  return (
    <section id="categories" className="py-20 bg-black">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <motion.div
          className="text-center mb-14"
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          viewport={{ once: true }}
        >
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4">
            What You Can{' '}
            <span className="bg-gradient-to-r from-blue-500 to-purple-600 bg-clip-text text-transparent">
              Report
            </span>
          </h2>
          <p className="text-xl text-gray-400 max-w-2xl mx-auto">
            Pick a category to report a problem in your neighbourhood with a photo and pin.
          </p>
        </motion.div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {CANONICAL_CATEGORIES.map((category, index) => {
            const style = CATEGORY_STYLES[category.slug];
            const Icon = style.icon;
            return (
              <motion.div
                key={category.slug}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: index * 0.08 }}
                viewport={{ once: true }}
              >
                <Link
                  to={`/dashboard/issues/new?category=${category.slug}`}
                  className="group block h-full bg-gradient-to-br from-white/5 to-white/10 border border-white/10 rounded-2xl p-6 hover:border-blue-500/40 transition-all duration-200"
                >
                  <div
                    className={`bg-gradient-to-r ${style.accent} w-12 h-12 rounded-xl flex items-center justify-center mb-4`}
                  >
                    <Icon className="h-6 w-6 text-white" />
                  </div>
                  <h3 className="text-xl font-semibold text-white mb-2 flex items-center justify-between">
                    <span>{category.name}</span>
                    <ArrowRight className="h-4 w-4 text-gray-400 group-hover:text-blue-400 group-hover:translate-x-1 transition-all" />
                  </h3>
                  <p className="text-gray-400 text-sm leading-relaxed">{category.description}</p>
                </Link>
              </motion.div>
            );
          })}
        </div>
      </div>
    </section>
  );
};

export default CategoriesSection;
