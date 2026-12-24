import React, { useEffect, useState } from 'react';
import { Camera, X } from 'lucide-react';
import { compressImage } from '../../utils/imageCompression';

/** One optional photo. On a phone this offers the camera. */
const PhotoInput: React.FC<{
  label: string;
  photo: File | null;
  onChange: (photo: File | null) => void;
}> = ({ label, photo, onChange }) => {
  const [preview, setPreview] = useState('');

  useEffect(() => {
    if (!photo) {
      setPreview('');
      return;
    }
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  if (photo && preview) {
    return (
      <div className="relative w-40">
        <img src={preview} alt="Selected" className="w-40 h-28 object-cover rounded-lg" />
        <button
          type="button"
          onClick={() => onChange(null)}
          aria-label="Remove photo"
          className="absolute -top-2 -right-2 bg-red-600 text-white rounded-full p-1.5"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    );
  }
  return (
    <label className="w-40 h-28 border-2 border-dashed border-white/20 rounded-lg flex flex-col items-center justify-center gap-1 cursor-pointer hover:border-white/40 focus-within:ring-2 focus-within:ring-blue-500">
      <Camera className="h-6 w-6 text-gray-400" />
      <span className="text-xs text-gray-300">{label}</span>
      <input
        type="file"
        accept="image/*"
        className="sr-only"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          event.target.value = '';
          if (file) onChange(await compressImage(file));
        }}
      />
    </label>
  );
};

export default PhotoInput;
