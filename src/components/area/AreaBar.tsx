import React, { useState } from 'react';
import { MapPin, Sparkles } from 'lucide-react';
import { useAppDispatch } from '../../store';
import { askAssistant, openChat } from '../../store/slices/chatbotSlice';
import { panelClass, secondaryButton } from '../ui/styles';
import { type MyArea, setAreaScope, setMyArea, useAreaChoice } from '../../utils/myArea';
import PlacePicker from './PlacePicker';

/** Shows which place the page is about, and lets the person change it. */
const AreaBar: React.FC<{ radius: number }> = ({ radius }) => {
  const { area, scope } = useAreaChoice();
  const dispatch = useAppDispatch();
  const [isPicking, setIsPicking] = useState(false);
  const mustAsk = !area && scope === 'near';
  const pick = (place: MyArea) => {
    setMyArea(place);
    setIsPicking(false);
  };

  if (mustAsk) {
    return (
      <section className={panelClass}>
        <h2 className="text-lg font-semibold text-white">Where do you live?</h2>
        <p className="mt-1 mb-4 text-sm text-gray-400">
          We will show problems near you first. The place is kept on this device only.
        </p>
        <PlacePicker onPick={pick} />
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
          <PlacePicker onPick={pick} />
        </div>
      )}
    </section>
  );
};

export default AreaBar;
