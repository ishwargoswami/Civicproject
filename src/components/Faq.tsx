import { FAQ } from '../seo/faq';

const Faq = () => (
  <section id="questions" aria-labelledby="questions-title" className="py-20 bg-black">
    <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8">
      <h2 id="questions-title" className="text-4xl md:text-5xl font-bold text-white text-center mb-10">
        Common questions
      </h2>
      <div className="space-y-8">
        {FAQ.map(({ question, answer }) => (
          <div key={question}>
            <h3 className="text-xl font-semibold text-white mb-2">{question}</h3>
            <p className="text-gray-300 leading-relaxed">{answer}</p>
          </div>
        ))}
      </div>
    </div>
  </section>
);

export default Faq;
