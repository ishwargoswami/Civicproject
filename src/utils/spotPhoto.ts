import { HIGH_ACCURACY_GEO_OPTIONS } from './location';

export interface Spot {
  latitude: number;
  longitude: number;
  accuracy: number;
}

/** A photo taken in the app, with the place where the phone was at that moment. */
export interface SpotPhoto {
  file: File;
  spot: Spot;
}

const MAX_SIDE = 1600;

export const formatSpot = ({ latitude, longitude, accuracy }: Spot): string =>
  [latitude.toFixed(6), longitude.toFixed(6), Math.ceil(accuracy)].join(',');

export function isSpotPhoto(value: unknown): value is SpotPhoto {
  return typeof value === 'object' && value !== null && 'spot' in value && 'file' in value;
}

export function cameraErrorMessage(error: unknown): string {
  const name = error instanceof Error ? error.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return 'The camera is blocked. Allow the camera for this site in your browser settings, then try again.';
  }
  if (name === 'NotFoundError' || name === 'OverconstrainedError') {
    return 'No camera was found on this device. Please use your phone.';
  }
  if (name === 'NotReadableError') {
    return 'Another app is using the camera. Close it and try again.';
  }
  return 'The camera did not open. Please open this page in Chrome or Safari and try again.';
}

export function spotErrorMessage(error: Pick<GeolocationPositionError, 'code'> | null): string {
  return error?.code === 1
    ? 'Your location is blocked. Allow location for this site, so we know the photo was taken here.'
    : 'We could not find your location. Switch on GPS, step outside and try again.';
}

export async function openCamera(): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) throw new Error('No camera support');
  return navigator.mediaDevices.getUserMedia({
    audio: false,
    video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } },
  });
}

/** Follows the phone's position while the camera is open. Returns a function that stops it. */
export function watchSpot(
  onSpot: (spot: Spot) => void,
  onError: (message: string) => void,
): () => void {
  if (!navigator.geolocation) {
    onError(spotErrorMessage(null));
    return () => {};
  }
  const id = navigator.geolocation.watchPosition(
    ({ coords }) =>
      onSpot({
        latitude: coords.latitude,
        longitude: coords.longitude,
        accuracy: coords.accuracy,
      }),
    (error) => onError(spotErrorMessage(error)),
    HIGH_ACCURACY_GEO_OPTIONS,
  );
  return () => navigator.geolocation.clearWatch(id);
}

/** The current camera picture as a JPEG small enough for mobile data. */
export async function takePicture(video: HTMLVideoElement): Promise<File> {
  const scale = Math.min(1, MAX_SIDE / Math.max(video.videoWidth, video.videoHeight));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  canvas.getContext('2d')?.drawImage(video, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, 'image/jpeg', 0.85),
  );
  if (!blob) throw new Error('The picture could not be saved');
  return new File([blob], `photo-${Date.now()}.jpg`, { type: 'image/jpeg' });
}
