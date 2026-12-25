import React from 'react';

/** For garbage in a city, the government's own app is the official complaint. */
const SwachhataTip: React.FC = () => (
  <p className="text-sm text-gray-300">
    Is this garbage in a city? Report it in the government&apos;s{' '}
    <a
      href="https://sbmurban.org/swachhtha-app"
      target="_blank"
      rel="noopener noreferrer"
      className="text-blue-400 underline"
    >
      Swachhata app
    </a>{' '}
    too. That makes it an official complaint. Then save the number they give you on your report here.
  </p>
);

export default SwachhataTip;
