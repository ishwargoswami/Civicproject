import React from 'react';
import { motion } from 'framer-motion';
import { BarChart3, TrendingUp, MapPin, Zap, Users } from 'lucide-react';

const Impact = () => {
  const impactMetrics = [
    {
      icon: Users,
      title: "Report With a Photo",
      value: "Step 1",
      description: "Photo, location and category — no long forms",
      color: "from-blue-500 to-cyan-500"
    },
    {
      icon: Zap,
      title: "Neighbours Back It",
      value: "Step 2",
      description: "One issue, many households behind it",
      color: "from-purple-500 to-pink-500"
    },
    {
      icon: TrendingUp,
      title: "Track the Timeline",
      value: "Step 3",
      description: "Reported, assigned, in progress, resolved",
      color: "from-green-500 to-emerald-500"
    },
    {
      icon: MapPin,
      title: "Verify the Fix",
      value: "Step 4",
      description: "Before/after proof, confirmed by citizens",
      color: "from-orange-500 to-red-500"
    }
  ];

  // Illustrative journeys (not claimed results): how one report moves
  // through the proof-and-escalation loop.
  const caseStudies = [
    {
      title: "Broken road near your house",
      description: "Photo and location go in, neighbours support the same issue, and the ward office sees one complaint backed by many households — not scattered calls.",
      impact: "Example journey",
      image: "https://images.pexels.com/photos/466685/pexels-photo-466685.jpeg"
    },
    {
      title: "Garbage not collected for days",
      description: "The issue stays open on a public timeline until an after-photo is uploaded and residents confirm the spot is actually clean.",
      impact: "Example journey",
      image: "https://images.pexels.com/photos/159711/books-bookstore-book-reading-159711.jpeg"
    },
    {
      title: "Streetlight dead on a dark stretch",
      description: "If the complaint is closed without a fix, one tap reopens it with a new photo and escalates it with proof.",
      impact: "Example journey",
      image: "https://images.pexels.com/photos/1089549/pexels-photo-1089549.jpeg"
    }
  ];

  return (
    <section id="impact" className="py-20 bg-gradient-to-b from-gray-900 to-black">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <motion.div
          className="text-center mb-16"
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8 }}
          viewport={{ once: true }}
        >
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-6">
            How It <span className="bg-gradient-to-r from-blue-500 to-purple-600 bg-clip-text text-transparent">Works</span>
          </h2>
          <p className="text-xl text-gray-400 max-w-3xl mx-auto">
            How a single report becomes a verified fix — proof and collective pressure, not another complaint form.
          </p>
        </motion.div>

        {/* Impact Metrics */}
        <motion.div
          className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-20"
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
          viewport={{ once: true }}
        >
          {impactMetrics.map((metric, index) => (
            <motion.div
              key={metric.title}
              className="bg-gradient-to-br from-white/5 to-white/10 border border-white/10 rounded-2xl p-6 backdrop-blur-sm hover:border-white/20 transition-all duration-300"
              whileHover={{ scale: 1.05, y: -5 }}
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: index * 0.1 }}
              viewport={{ once: true }}
            >
              <div className={`bg-gradient-to-r ${metric.color} w-12 h-12 rounded-xl flex items-center justify-center mb-4`}>
                <metric.icon className="h-6 w-6 text-white" />
              </div>
              <h3 className="text-3xl font-bold text-white mb-2">{metric.value}</h3>
              <h4 className="text-lg font-semibold text-gray-300 mb-1">{metric.title}</h4>
              <p className="text-gray-500 text-sm">{metric.description}</p>
            </motion.div>
          ))}
        </motion.div>

        {/* Case Studies */}
        <motion.div
          initial={{ opacity: 0, y: 40 }}
          whileInView={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.4 }}
          viewport={{ once: true }}
        >
          <h3 className="text-3xl font-bold text-white text-center mb-12">How an Issue Gets Fixed</h3>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {caseStudies.map((study, index) => (
              <motion.div
                key={study.title}
                className="bg-gradient-to-br from-white/5 to-white/10 border border-white/10 rounded-2xl overflow-hidden backdrop-blur-sm hover:border-white/20 transition-all duration-300"
                whileHover={{ scale: 1.02, y: -10 }}
                initial={{ opacity: 0, y: 30 }}
                whileInView={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.6, delay: index * 0.2 }}
                viewport={{ once: true }}
              >
                <div 
                  className="h-48 bg-cover bg-center relative"
                  style={{ backgroundImage: `url(${study.image})` }}
                >
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 to-transparent" />
                  <div className="absolute bottom-4 left-4 right-4">
                    <span className="bg-green-500 text-white px-3 py-1 rounded-full text-sm font-medium">
                      {study.impact}
                    </span>
                  </div>
                </div>
                <div className="p-6">
                  <h4 className="text-xl font-bold text-white mb-3">{study.title}</h4>
                  <p className="text-gray-400">{study.description}</p>
                </div>
              </motion.div>
            ))}
          </div>
        </motion.div>
      </div>
    </section>
  );
};

export default Impact;