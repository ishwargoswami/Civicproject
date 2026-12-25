import CategoriesSection from '../components/CategoriesSection';
import Faq from '../components/Faq';
import Footer from '../components/Footer';
import Header from '../components/Header';
import Hero from '../components/Hero';
import Impact from '../components/Impact';

const LandingPage = () => (
  <div className="min-h-screen bg-black text-white">
    <Header />
    <main>
      <Hero />
      <Impact />
      <CategoriesSection />
      <Faq />
    </main>
    <Footer />
  </div>
);

export default LandingPage;
