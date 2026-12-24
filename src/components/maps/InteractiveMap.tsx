import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import { Icon, Map as LeafletMap } from 'leaflet';
import MarkerClusterGroup from 'react-leaflet-cluster';
import { AlertTriangle, MapPin, Clock, ExternalLink } from 'lucide-react';
import type { MapBounds, MapData } from '../../services/mapsApi';
import {
  filterPinnedItems,
  formatAccuracyLabel,
  pickInitialMapViewport,
} from '../../utils/location';
import { formatDate, formatSupporters } from '../../utils/formatters';
import { STATUS_LABELS } from '../../utils/issueStatus';
import { attachCooperativeTouchGestures } from '../../utils/mapGestures';
import 'leaflet/dist/leaflet.css';
import 'react-leaflet-cluster/dist/assets/MarkerCluster.css';
import 'react-leaflet-cluster/dist/assets/MarkerCluster.Default.css';

export interface MapViewportTarget {
  center: [number, number];
  zoom: number;
  version: number;
}

interface InteractiveMapProps {
  mapData: MapData | null;
  viewport?: MapViewportTarget | null;
  onBoundsChange?: (bounds: MapBounds) => void;
}

const createCustomIcon = (color: string, label: string) => {
  const svgString = `
    <svg width="26" height="40" viewBox="0 0 26 40" xmlns="http://www.w3.org/2000/svg">
      <path d="M13 0C5.82 0 0 5.82 0 13c0 12 13 27 13 27s13-15 13-27C26 5.82 20.18 0 13 0z" fill="${color}"/>
      <circle cx="13" cy="13" r="7.5" fill="white"/>
      <text x="13" y="16.5" text-anchor="middle" font-family="Arial" font-size="10" font-weight="bold" fill="${color}">
        ${label}
      </text>
    </svg>
  `;

  return new Icon({
    iconUrl: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgString)}`,
    iconSize: [26, 40],
    iconAnchor: [13, 40],
    popupAnchor: [0, -34],
  });
};

const MapEventHandler: React.FC<{
  viewport?: MapViewportTarget | null;
  onShowGestureHint: (visible: boolean) => void;
  onBoundsChange?: (bounds: MapBounds) => void;
}> = ({ viewport, onShowGestureHint, onBoundsChange }) => {
  const map = useMap();
  const lastVersionRef = useRef<number>(-1);

  useEffect(() => {
    map.touchZoom.enable();
    map.doubleClickZoom.enable();
    map.scrollWheelZoom.enable();
    map.boxZoom.enable();
    map.keyboard.enable();

    const container = map.getContainer?.();
    const cleanupGestures = container
      ? attachCooperativeTouchGestures(container, map, onShowGestureHint)
      : () => {
          map.dragging.enable();
        };

    return cleanupGestures;
  }, [map, onShowGestureHint]);

  useEffect(() => {
    if (!onBoundsChange) return;
    const report = () => {
      const bounds = map.getBounds();
      onBoundsChange({
        north: bounds.getNorth(),
        south: bounds.getSouth(),
        east: bounds.getEast(),
        west: bounds.getWest(),
      });
    };
    map.on('moveend', report);
    return () => {
      map.off('moveend', report);
    };
  }, [map, onBoundsChange]);

  useEffect(() => {
    if (!viewport || viewport.version === lastVersionRef.current) {
      return;
    }
    lastVersionRef.current = viewport.version;
    // No animation: leaving the page during one makes Leaflet fail.
    map.setView(viewport.center, viewport.zoom, { animate: false });
  }, [map, viewport]);

  return null;
};

const getStatusBadgeClasses = (status: string) => {
  switch (status) {
    case 'resolved':
      return 'bg-emerald-100 text-emerald-700';
    case 'closed':
      return 'bg-gray-200 text-gray-700';
    case 'in_progress':
    case 'assigned':
      return 'bg-blue-100 text-blue-700';
    case 'reopened':
      return 'bg-orange-100 text-orange-700';
    default:
      return 'bg-red-100 text-red-700';
  }
};

const InteractiveMap: React.FC<InteractiveMapProps> = ({ mapData, viewport, onBoundsChange }) => {
  const mapRef = useRef<LeafletMap | null>(null);
  const [gestureHint, setGestureHint] = useState(false);

  const issueIcon = useMemo(() => createCustomIcon('#EF4444', '!'), []);
  const pinnedIssues = useMemo(
    () => filterPinnedItems(mapData?.issues),
    [mapData?.issues],
  );

  const initialViewport = useMemo(
    () => viewport || pickInitialMapViewport(mapData?.issues || [], null),
    // Initial mount center only; subsequent programmatic moves use `viewport`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [],
  );

  const renderIssueMarkers = () => {
    if (pinnedIssues.length === 0) {
      return null;
    }

    const markers = pinnedIssues.map(({ issue, latitude, longitude }) => {
      const accuracyText = formatAccuracyLabel(issue.accuracy_m);
      const primaryLocation =
        [issue.area, issue.address].filter(Boolean).join(', ') ||
        'Pinned location';

      return (
        <Marker
          key={`issue-${issue.id}`}
          position={[latitude, longitude]}
          icon={issueIcon}
        >
          <Popup maxWidth={260}>
            <div className="p-1 w-[228px] max-w-full text-gray-800 space-y-2">
              <div className="flex items-start gap-2 pr-5">
                <div
                  className={`p-1.5 rounded-lg shrink-0 ${
                    issue.priority === 'critical'
                      ? 'bg-red-100 text-red-600'
                      : issue.priority === 'high'
                      ? 'bg-orange-100 text-orange-600'
                      : issue.priority === 'medium'
                      ? 'bg-yellow-100 text-yellow-600'
                      : 'bg-gray-100 text-gray-600'
                  }`}
                >
                  <AlertTriangle className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <h3 className="font-semibold text-sm text-gray-900 leading-snug break-words">
                    {issue.title}
                  </h3>
                  <div className="flex flex-wrap items-center gap-1.5 mt-1 text-[11px] text-gray-600">
                    <span
                      className={`px-1.5 py-0.5 rounded-full font-medium ${getStatusBadgeClasses(
                        issue.status,
                      )}`}
                    >
                      {STATUS_LABELS[issue.status]}
                    </span>
                    <span className="capitalize">{issue.priority}</span>
                    <span>• {formatSupporters(issue.supporter_count)}</span>
                  </div>
                </div>
              </div>

              <div className="bg-gray-50 p-2 rounded text-xs space-y-1">
                <p className="flex items-start gap-1 font-medium text-gray-800">
                  <MapPin className="h-3.5 w-3.5 shrink-0 mt-0.5 text-red-500" />
                  <span className="break-words">{primaryLocation}</span>
                </p>
                <p className="pl-4 text-[11px] text-gray-500">
                  {latitude.toFixed(5)}, {longitude.toFixed(5)}
                  {accuracyText ? ` • ${accuracyText}` : ''}
                </p>
              </div>

              <p className="flex items-center gap-1 text-[11px] text-gray-500">
                <Clock className="h-3 w-3 shrink-0" />
                <span className="truncate">
                  Reported {formatDate(issue.created_at)}
                </span>
              </p>

              <div className="flex items-center gap-2 pt-1">
                <Link
                  to={`/dashboard/issues/${issue.id}`}
                  style={{ color: '#ffffff' }}
                  className="flex-1 min-h-[44px] inline-flex items-center justify-center gap-1 bg-blue-600 hover:bg-blue-700 !text-white px-2.5 py-1.5 rounded text-xs font-medium transition-colors"
                >
                  <span>View Issue</span>
                  <ExternalLink className="h-3 w-3" />
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    mapRef.current?.setView([latitude, longitude], 16);
                  }}
                  className="min-h-[44px] px-3 py-1.5 border border-gray-300 text-gray-700 hover:bg-gray-100 rounded text-xs transition-colors"
                >
                  Zoom
                </button>
              </div>
            </div>
          </Popup>
        </Marker>
      );
    });

    return <MarkerClusterGroup>{markers}</MarkerClusterGroup>;
  };

  return (
    <div className="w-full h-[460px] lg:h-full rounded-xl overflow-hidden relative">
      <MapContainer
        ref={mapRef}
        center={initialViewport.center}
        zoom={initialViewport.zoom}
        style={{ height: '100%', minHeight: '460px', width: '100%' }}
        className="z-10"
        scrollWheelZoom={true}
        dragging={true}
        touchZoom={true}
        doubleClickZoom={true}
        boxZoom={true}
        keyboard={true}
      >
        <MapEventHandler
          viewport={viewport}
          onShowGestureHint={setGestureHint}
          onBoundsChange={onBoundsChange}
        />

        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {mapData && renderIssueMarkers()}
      </MapContainer>

      {gestureHint && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-black/45 rounded-xl z-30 px-4">
          <span className="bg-slate-950/90 border border-white/20 text-white text-xs sm:text-sm font-medium px-3.5 py-2 rounded-full shadow-lg text-center">
            Use two fingers to move the map
          </span>
        </div>
      )}
    </div>
  );
};

export default InteractiveMap;
