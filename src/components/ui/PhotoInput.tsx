import React, { useEffect, useMemo, useState } from 'react';
import { Camera, X } from 'lucide-react';
import type { SpotPhoto } from '../../utils/spotPhoto';
import CameraDialog from './CameraDialog';

const tileClass = 'w-40 h-28 rounded-lg';

/** Photos taken with the live camera, up to `max`. */
export const PhotosInput: React.FC<{
  label: string;
  photos: SpotPhoto[];
  max: number;
  onChange: (photos: SpotPhoto[]) => void;
}> = ({ label, photos, max, onChange }) => {
  const [isOpen, setIsOpen] = useState(false);
  const previews = useMemo(() => photos.map(({ file }) => URL.createObjectURL(file)), [photos]);
  useEffect(() => () => previews.forEach((url) => URL.revokeObjectURL(url)), [previews]);

  return (
    <div className="flex flex-wrap gap-4">
      {previews.map((url, index) => (
        <div key={url} className="relative">
          <img src={url} alt={`Photo ${index + 1}`} className={`${tileClass} object-cover`} />
          <button
            type="button"
            onClick={() => onChange(photos.filter((_, position) => position !== index))}
            aria-label={`Remove photo ${index + 1}`}
            className="absolute -top-2 -right-2 bg-red-600 text-white rounded-full p-1.5"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      ))}
      {photos.length < max && (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          className={`${tileClass} border-2 border-dashed border-white/20 flex flex-col items-center justify-center gap-1 hover:border-white/40 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500`}
        >
          <Camera className="h-6 w-6 text-gray-400" />
          <span className="text-xs text-gray-300">{label}</span>
        </button>
      )}
      {isOpen && (
        <CameraDialog
          onPhoto={(photo) => {
            onChange([...photos, photo]);
            setIsOpen(false);
          }}
          onClose={() => setIsOpen(false)}
        />
      )}
    </div>
  );
};

/** One photo. */
const PhotoInput: React.FC<{
  label: string;
  photo: SpotPhoto | null;
  onChange: (photo: SpotPhoto | null) => void;
}> = ({ label, photo, onChange }) => {
  const photos = useMemo(() => (photo ? [photo] : []), [photo]);
  return (
    <PhotosInput
      label={label}
      photos={photos}
      max={1}
      onChange={(next) => onChange(next[0] ?? null)}
    />
  );
};

export default PhotoInput;
