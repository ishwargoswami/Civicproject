import React, { useState } from 'react';
import { MapPin, Navigation, Sparkles } from 'lucide-react';
import { useAppDispatch } from '../../store';
import { askAssistant, openChat } from '../../store/slices/chatbotSlice';
import { ErrorNotice } from '../ui/Feedback';
import { inputClass, panelClass, primaryButton, secondaryButton } from '../ui/styles';
import {
  type ForwardGeocodeCandidate,
  forwardGeocodeNominatim,
  reverseGeocodeNominatim,
} from '../../utils/location';
import { setAreaScope, setMyArea, shortPlaceName, useAreaChoice } from '../../utils/myArea';

const GPS_OPTIONS: PositionOptions = { timeout: 10000, maximumAge: 600000 };

const AreaPicker: React.FC<{ onDone: () => void }> = ({ onDone }) => {
  const [text, setText] = useState('');
  const [places, setPlaces] = useState<ForwardGeocodeCandidate[]>([]);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState('');

  const locate = () => {
    if (!navigator.geolocation) {
      setError('This browser cannot share a location. Type your town instead.');
      return;
    }
    setIsBusy(true);
    setError('');
    navigator.geolocation.getCurrentPosition(
      async ({ coords }) => {
        const place = await reverseGeocodeNominatim(coords.latitude, coords.longitude);
        setMyArea({
          name: place?.area || 'your location',
          latitude: coords.latitude,
          longitude: coords.longitude,
        });
        onDone();
      },
      () => {
        setIsBusy(false);
        setError('We could not get your location. Type your town instead.');
      },
      GPS_OPTIONS,
    );
  };

  const search = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!text.trim()) return;
    setIsBusy(true);
    setError('');
    const found = await forwardGeocodeNominatim(text);
    setPlaces(found);
    if (found.length === 0) setError('No such place found. Try adding the district.');
    setIsBusy(false);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3">
        <button type="button" onClick={locate} disabled={isBusy} className={primaryButton}>
          <Navigation className="h-4 w-4" /> Use my location
        </button>
        <form onSubmit={search} className="flex flex-1 gap-2 min-w-0">
          <input
            aria-label="Your town, village or area"
            placeholder="Or type your town, village or area"
            value={text}
            onChange={(event) => setText(event.target.value)}
            className={inputClass}
          />
          <button type="submit" disabled={isBusy} className={secondaryButton}>
            Find
          </button>
        </form>
      </div>
      <ErrorNotice message={error} />
      {places.length > 0 && (
        <ul aria-label="Places found" className="divide-y divide-white/10">
          {places.map((place) => (
            <li key={`${place.latitude},${place.longitude}`}>
              <button
                type="button"
                onClick={() => {
                  setMyArea({
                    name: shortPlaceName(place.displayName),
                    latitude: place.latitude,
                    longitude: place.longitude,
                  });
                  onDone();
                }}
                className="w-full min-h-[44px] py-2 text-left text-sm text-white hover:underline"
              >
                {place.displayName}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

/** Shows which place the page is about, and lets the person change it. */
const AreaBar: React.FC<{ radius: number }> = ({ radius }) => {
  const { area, scope } = useAreaChoice();
  const dispatch = useAppDispatch();
  const [isPicking, setIsPicking] = useState(false);
  const mustAsk = !area && scope === 'near';

  if (mustAsk) {
    return (
      <section className={panelClass}>
        <h2 className="text-lg font-semibold text-white">Where do you live?</h2>
        <p className="mt-1 mb-4 text-sm text-gray-400">
          We will show problems near you first. The place is kept on this device only.
        </p>
        <AreaPicker onDone={() => setIsPicking(false)} />
        <button
          type="button"
          onClick={() => setAreaScope('all')}
          className="mt-3 min-h-[44px] text-sm text-blue-400 underline"
        >
          Not now, show all of India
        </button>
      </section>
    );
  }

  return (
    <section className={panelClass}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className="flex items-center gap-2 text-white min-w-0">
          <MapPin className="h-5 w-5 text-blue-400 shrink-0" />
          <span className="break-words">
            {scope === 'near' && area ? `Near ${area.name}, within ${radius} km` : 'All of India'}
          </span>
        </p>
        <div className="flex flex-wrap gap-2 sm:ml-auto">
          {area && scope === 'near' && (
            <button
              type="button"
              onClick={() => {
                dispatch(openChat());
                dispatch(askAssistant('Summary of my area'));
              }}
              className={secondaryButton}
            >
              <Sparkles className="h-4 w-4" /> Summary
            </button>
          )}
          {area && (
            <button
              type="button"
              onClick={() => setAreaScope(scope === 'near' ? 'all' : 'near')}
              className={secondaryButton}
            >
              {scope === 'near' ? 'Show all of India' : `Back to ${area.name}`}
            </button>
          )}
          <button
            type="button"
            aria-expanded={isPicking}
            onClick={() => setIsPicking(!isPicking)}
            className={secondaryButton}
          >
            {area ? 'Change place' : 'Choose my area'}
          </button>
        </div>
      </div>
      {isPicking && (
        <div className="mt-4">
          <AreaPicker onDone={() => setIsPicking(false)} />
        </div>
      )}
    </section>
  );
};

export default AreaBar;
