import React, { useEffect, useRef, useState } from 'react';
import { Camera } from 'lucide-react';
import {
  cameraErrorMessage,
  openCamera,
  type Spot,
  type SpotPhoto,
  takePicture,
  watchSpot,
} from '../../utils/spotPhoto';
import { primaryButton, secondaryButton } from './styles';

/** The live camera. There is no gallery: a photo is taken here and now, or not at all. */
const CameraDialog: React.FC<{
  onPhoto: (photo: SpotPhoto) => void;
  onClose: () => void;
}> = ({ onPhoto, onClose }) => {
  const dialog = useRef<HTMLDialogElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [isLive, setIsLive] = useState(false);
  const [spot, setSpot] = useState<Spot | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [cameraError, setCameraError] = useState('');
  const [spotError, setSpotError] = useState('');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
  }, []);

  useEffect(() => {
    let isClosed = false;
    let stream: MediaStream | null = null;
    setCameraError('');
    setSpotError('');
    const stopWatching = watchSpot(
      (found) => {
        setSpot(found);
        setSpotError('');
      },
      setSpotError,
    );
    openCamera()
      .then((opened) => {
        stream = opened;
        if (isClosed || !video.current) {
          opened.getTracks().forEach((track) => track.stop());
          return;
        }
        video.current.srcObject = opened;
      })
      .catch((error) => {
        if (!isClosed) setCameraError(cameraErrorMessage(error));
      });
    return () => {
      isClosed = true;
      stopWatching();
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [attempt]);

  const take = async () => {
    if (!video.current || !spot) return;
    setIsSaving(true);
    try {
      onPhoto({ file: await takePicture(video.current), spot });
    } catch (error) {
      setCameraError(cameraErrorMessage(error));
      setIsSaving(false);
    }
  };

  // A location that was found once is good enough, even if a later update fails.
  const problem = cameraError || (spot ? '' : spotError);
  return (
    <dialog
      ref={dialog}
      aria-label="Take a photo"
      onClose={onClose}
      className="m-auto w-full max-w-2xl max-h-[100dvh] bg-slate-950 text-white p-4 sm:rounded-xl backdrop:bg-black/80"
    >
      <div className="space-y-4">
        {!cameraError && (
          <video
            ref={video}
            autoPlay
            playsInline
            muted
            onPlaying={() => setIsLive(true)}
            className="w-full max-h-[65dvh] min-h-[12rem] rounded-lg bg-black object-contain"
          />
        )}
        {problem ? (
          <p role="alert" className="text-sm text-red-300">{problem}</p>
        ) : (
          <p role="status" className="text-sm text-gray-300">
            {spot
              ? 'We use your location to check that the photo was taken here.'
              : 'Finding your location...'}
          </p>
        )}
        <div className="flex flex-wrap gap-3">
          {problem ? (
            <button
              type="button"
              onClick={() => setAttempt((count) => count + 1)}
              className={primaryButton}
            >
              Try again
            </button>
          ) : (
            <button
              type="button"
              onClick={take}
              disabled={!isLive || !spot || isSaving}
              className={primaryButton}
            >
              <Camera className="h-5 w-5" /> Take photo
            </button>
          )}
          <button type="button" onClick={onClose} className={secondaryButton}>
            Cancel
          </button>
        </div>
      </div>
    </dialog>
  );
};

export default CameraDialog;
