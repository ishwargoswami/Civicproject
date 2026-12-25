import React, { useState } from 'react';
import { Navigation } from 'lucide-react';
import {
  type ForwardGeocodeCandidate,
  forwardGeocodeNominatim,
  reverseGeocodeNominatim,
} from '../../utils/location';
import { type MyArea, shortPlaceName } from '../../utils/myArea';
import { ErrorNotice } from '../ui/Feedback';
import { inputClass, primaryButton, secondaryButton } from '../ui/styles';

const GPS_OPTIONS: PositionOptions = { timeout: 10000, maximumAge: 600000 };

/** Finds a town by name or by GPS. Has no form of its own, so it can sit inside one. */
const PlacePicker: React.FC<{ onPick: (place: MyArea) => void }> = ({ onPick }) => {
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
        setIsBusy(false);
        onPick({
          name: place?.area || 'your location',
          latitude: coords.latitude,
          longitude: coords.longitude,
        });
      },
      () => {
        setIsBusy(false);
        setError('We could not get your location. Type your town instead.');
      },
      GPS_OPTIONS,
    );
  };

  const search = async () => {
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
        <div className="flex flex-1 gap-2 min-w-0">
          <input
            aria-label="Your town, village or area"
            placeholder="Or type your town, village or area"
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== 'Enter') return;
              event.preventDefault();
              void search();
            }}
            className={inputClass}
          />
          <button type="button" onClick={search} disabled={isBusy} className={secondaryButton}>
            Find
          </button>
        </div>
      </div>
      <ErrorNotice message={error} />
      {places.length > 0 && (
        <ul aria-label="Places found" className="divide-y divide-white/10">
          {places.map((place) => (
            <li key={`${place.latitude},${place.longitude}`}>
              <button
                type="button"
                onClick={() => {
                  setPlaces([]);
                  onPick({
                    name: shortPlaceName(place.displayName),
                    latitude: place.latitude,
                    longitude: place.longitude,
                  });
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

export default PlacePicker;
