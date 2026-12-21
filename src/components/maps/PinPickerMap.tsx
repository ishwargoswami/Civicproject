import React, { useEffect, useRef, useState } from 'react';
import type LType from 'leaflet';
import { attachCooperativeTouchGestures } from '../../utils/mapGestures';

interface PinPickerMapProps {
  latitude: number | null;
  longitude: number | null;
  initialCenter?: [number, number];
  initialZoom?: number;
  readOnly?: boolean;
  heightClassName?: string;
  ariaLabel?: string;
  onPinChange?: (latitude: number, longitude: number) => void;
}

const DEFAULT_FALLBACK_CENTER: [number, number] = [23.0225, 72.5714];

const createPinHtml = (readOnly: boolean) => `
  <div style="
    width: 28px;
    height: 28px;
    border-radius: 9999px 9999px 9999px 0;
    transform: rotate(-45deg);
    background: ${readOnly ? '#3b82f6' : '#ef4444'};
    border: 3px solid #ffffff;
    box-shadow: 0 4px 12px rgba(0,0,0,0.45);
    display: flex;
    align-items: center;
    justify-content: center;
  ">
    <div style="
      width: 8px;
      height: 8px;
      border-radius: 9999px;
      background: #ffffff;
      transform: rotate(45deg);
    "></div>
  </div>
`;

const PinPickerMap: React.FC<PinPickerMapProps> = ({
  latitude,
  longitude,
  initialCenter = DEFAULT_FALLBACK_CENTER,
  initialZoom = 14,
  readOnly = false,
  heightClassName = 'h-64',
  ariaLabel = 'Interactive map for confirming issue location pin',
  onPinChange,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<LType.Map | null>(null);
  const markerRef = useRef<LType.Marker | null>(null);
  const leafletRef = useRef<typeof LType | null>(null);
  const [gestureHint, setGestureHint] = useState(false);
  const cleanupGesturesRef = useRef<(() => void) | null>(null);
  const onPinChangeRef = useRef(onPinChange);
  onPinChangeRef.current = onPinChange;

  const hasValidPin =
    latitude !== null &&
    longitude !== null &&
    Number.isFinite(latitude) &&
    Number.isFinite(longitude) &&
    !(latitude === 0 && longitude === 0);

  useEffect(() => {
    if (typeof window === 'undefined' || !containerRef.current) {
      return;
    }

    let cancelled = false;

    const initMap = async () => {
      const [{ default: L }] = await Promise.all([
        import('leaflet'),
        import('leaflet/dist/leaflet.css'),
      ]);
      if (cancelled || !containerRef.current) return;

      leafletRef.current = L;
      const startCenter: [number, number] = hasValidPin
        ? [latitude as number, longitude as number]
        : initialCenter;

      const map = L.map(containerRef.current, {
        center: startCenter,
        zoom: hasValidPin ? Math.max(initialZoom, 15) : initialZoom,
        zoomControl: true,
        scrollWheelZoom: false,
      });

      cleanupGesturesRef.current = attachCooperativeTouchGestures(
        containerRef.current,
        map,
        setGestureHint,
      );

      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 19,
      }).addTo(map);

      if (!readOnly) {
        map.on('click', (event: LType.LeafletMouseEvent) => {
          const clickedLat = Number(event.latlng.lat.toFixed(6));
          const clickedLng = Number(event.latlng.lng.toFixed(6));
          onPinChangeRef.current?.(clickedLat, clickedLng);
        });
      }

      mapRef.current = map;

      if (hasValidPin) {
        const icon = L.divIcon({
          className: 'civic-pin-marker',
          html: createPinHtml(readOnly),
          iconSize: [28, 28],
          iconAnchor: [14, 28],
        });
        const marker = L.marker([latitude as number, longitude as number], {
          icon,
          draggable: !readOnly,
        }).addTo(map);

        if (!readOnly) {
          marker.on('dragend', () => {
            const pos = marker.getLatLng();
            onPinChangeRef.current?.(
              Number(pos.lat.toFixed(6)),
              Number(pos.lng.toFixed(6)),
            );
          });
        }
        markerRef.current = marker;
      }
    };

    void initMap();

    return () => {
      cancelled = true;
      cleanupGesturesRef.current?.();
      cleanupGesturesRef.current = null;
      if (markerRef.current) {
        markerRef.current.remove();
        markerRef.current = null;
      }
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
    // Initialize map once per mount/readOnly mode; coordinate updates sync below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readOnly]);

  useEffect(() => {
    const map = mapRef.current;
    const L = leafletRef.current;
    if (!map || !L) return;

    if (!hasValidPin) {
      if (markerRef.current) {
        markerRef.current.remove();
        markerRef.current = null;
      }
      return;
    }

    const nextLatLng: [number, number] = [latitude as number, longitude as number];
    if (markerRef.current) {
      markerRef.current.setLatLng(nextLatLng);
    } else {
      const icon = L.divIcon({
        className: 'civic-pin-marker',
        html: createPinHtml(readOnly),
        iconSize: [28, 28],
        iconAnchor: [14, 28],
      });
      const marker = L.marker(nextLatLng, {
        icon,
        draggable: !readOnly,
      }).addTo(map);

      if (!readOnly) {
        marker.on('dragend', () => {
          const pos = marker.getLatLng();
          onPinChangeRef.current?.(
            Number(pos.lat.toFixed(6)),
            Number(pos.lng.toFixed(6)),
          );
        });
      }
      markerRef.current = marker;
    }

    map.setView(nextLatLng, Math.max(map.getZoom(), 15));
  }, [hasValidPin, latitude, longitude, readOnly]);

  return (
    <div className="space-y-2">
      <div className="relative">
        <div
          ref={containerRef}
          data-testid="pin-picker-map"
          role="region"
          aria-label={ariaLabel}
          className={`w-full ${heightClassName} rounded-lg overflow-hidden border border-white/15 bg-slate-800/80 z-0`}
        />
        {gestureHint && (
          <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-black/45 rounded-lg z-20 px-4">
            <span className="bg-slate-950/90 border border-white/20 text-white text-xs sm:text-sm font-medium px-3.5 py-2 rounded-full shadow-lg text-center">
              Use two fingers to move the map
            </span>
          </div>
        )}
      </div>
      {!readOnly && (
        <p className="text-xs text-gray-400">
          {hasValidPin
            ? `Pin confirmed (${Number(latitude).toFixed(5)}, ${Number(longitude).toFixed(5)}). Drag the pin or tap the map to adjust.`
            : 'Tap anywhere on the map or use Current Location to drop a pin.'}
        </p>
      )}
    </div>
  );
};

export default PinPickerMap;
