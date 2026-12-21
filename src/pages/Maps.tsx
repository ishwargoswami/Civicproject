import React, { useEffect, useMemo, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Filter,
  Layers,
  Search,
  BarChart3,
  X,
  AlertTriangle,
  Eye,
  EyeOff,
  Navigation,
  Loader2,
} from 'lucide-react';
import { useAppDispatch, useAppSelector } from '../store';
import {
  fetchMapData,
  fetchMapStatistics,
  setFilters,
  toggleLayer,
  clearError,
} from '../store/slices/mapsSlice';
import InteractiveMap, {
  MapViewportTarget,
} from '../components/maps/InteractiveMap';
import MapFilters from '../components/maps/MapFilters';
import MapStatistics from '../components/maps/MapStatistics';
import LayerControl from '../components/maps/LayerControl';
import {
  HIGH_ACCURACY_GEO_OPTIONS,
  LOCAL_MAP_ZOOM,
  filterPinnedItems,
  forwardGeocodeNominatim,
  getGeolocationErrorMessage,
  isValidCoordinatePair,
  pickInitialMapViewport,
} from '../utils/location';

const Maps: React.FC = () => {
  const dispatch = useAppDispatch();
  const { mapData, statistics, isLoading, error, selectedLayers, filters } =
    useAppSelector((state) => state.maps);

  const [showFilters, setShowFilters] = useState(false);
  const [showLayers, setShowLayers] = useState(false);
  const [showStats, setShowStats] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [isSearching, setIsSearching] = useState(false);
  const [isLocating, setIsLocating] = useState(false);
  const [mapNotice, setMapNotice] = useState<string | null>(null);
  const [userCoords, setUserCoords] = useState<{
    latitude: number;
    longitude: number;
  } | null>(null);
  const [viewportTarget, setViewportTarget] = useState<MapViewportTarget | null>(
    null,
  );
  const hasAutoCenteredRef = useRef(false);

  const pinnedIssues = useMemo(
    () => filterPinnedItems(mapData?.issues),
    [mapData?.issues],
  );

  const updateViewport = (center: [number, number], zoom: number) => {
    setViewportTarget((prev) => ({
      center,
      zoom,
      version: (prev?.version ?? 0) + 1,
    }));
  };

  useEffect(() => {
    dispatch(fetchMapData(filters));
    dispatch(fetchMapStatistics());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dispatch]);

  // Passive initial GPS center ONLY when geolocation permission is already granted
  // (avoids triggering an unsolicited browser prompt on page load).
  useEffect(() => {
    if (
      typeof navigator === 'undefined' ||
      !navigator.geolocation ||
      !navigator.permissions?.query
    ) {
      return;
    }

    let cancelled = false;
    navigator.permissions
      .query({ name: 'geolocation' as PermissionName })
      .then((status) => {
        if (cancelled || status.state !== 'granted') return;
        navigator.geolocation.getCurrentPosition(
          (position) => {
            if (cancelled) return;
            const { latitude, longitude } = position.coords;
            if (!isValidCoordinatePair(latitude, longitude)) return;
            setUserCoords({ latitude, longitude });
            hasAutoCenteredRef.current = true;
            updateViewport([latitude, longitude], LOCAL_MAP_ZOOM);
          },
          () => {
            // Silent when pre-granted check fails; user can click "Locate Me".
          },
          HIGH_ACCURACY_GEO_OPTIONS,
        );
      })
      .catch(() => {
        // Permissions API unavailable; fall back to issue center and explicit "Locate Me".
      });

    return () => {
      cancelled = true;
    };
  }, []);

  // Once real issues arrive and user hasn't centered via GPS or search, center on first pinned issue.
  useEffect(() => {
    if (hasAutoCenteredRef.current || pinnedIssues.length === 0) {
      return;
    }
    const nextViewport = pickInitialMapViewport(
      mapData?.issues || [],
      userCoords,
    );
    if (nextViewport.source !== 'fallback') {
      hasAutoCenteredRef.current = true;
      updateViewport(nextViewport.center, nextViewport.zoom);
    }
  }, [mapData?.issues, pinnedIssues.length, userCoords]);

  useEffect(() => {
    if (Object.keys(filters).length > 0) {
      dispatch(fetchMapData(filters));
    }
  }, [dispatch, filters]);

  const handleLocateMe = () => {
    setMapNotice(null);
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setMapNotice(getGeolocationErrorMessage(null));
      return;
    }

    setIsLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        const { latitude, longitude } = position.coords;
        setIsLocating(false);
        if (!isValidCoordinatePair(latitude, longitude)) {
          setMapNotice('Received invalid GPS coordinates from your device.');
          return;
        }
        hasAutoCenteredRef.current = true;
        setUserCoords({ latitude, longitude });
        updateViewport([latitude, longitude], LOCAL_MAP_ZOOM);
      },
      (geoError) => {
        setIsLocating(false);
        setMapNotice(getGeolocationErrorMessage(geoError, 'map'));
      },
      HIGH_ACCURACY_GEO_OPTIONS,
    );
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    setMapNotice(null);

    if (!trimmed) {
      const nextFilters = { ...filters };
      delete nextFilters.search;
      dispatch(setFilters(nextFilters));
      return;
    }

    dispatch(setFilters({ ...filters, search: trimmed }));

    const lower = trimmed.toLowerCase();
    const matchedIssue = pinnedIssues.find(({ issue }) => {
      const titleMatch = issue.title?.toLowerCase().includes(lower);
      const addrMatch = issue.address?.toLowerCase().includes(lower);
      const areaMatch = issue.area?.toLowerCase().includes(lower);
      return Boolean(titleMatch || addrMatch || areaMatch);
    });

    if (matchedIssue) {
      hasAutoCenteredRef.current = true;
      updateViewport(
        [matchedIssue.latitude, matchedIssue.longitude],
        LOCAL_MAP_ZOOM,
      );
      return;
    }

    setIsSearching(true);
    const placeCandidates = await forwardGeocodeNominatim(trimmed);
    setIsSearching(false);

    if (placeCandidates.length > 0) {
      const firstPlace = placeCandidates[0];
      hasAutoCenteredRef.current = true;
      updateViewport([firstPlace.latitude, firstPlace.longitude], 14);
    } else {
      setMapNotice(`No matching issues or places found for "${trimmed}".`);
    }
  };

  if (error) {
    return (
      <div className="p-6">
        <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-8 text-center">
          <AlertTriangle className="h-12 w-12 text-red-400 mx-auto mb-4" />
          <h3 className="text-xl font-semibold text-white mb-2">
            Error Loading Maps
          </h3>
          <p className="text-red-400 mb-4">{error}</p>
          <button
            type="button"
            onClick={() => {
              dispatch(clearError());
              dispatch(fetchMapData(filters));
            }}
            className="bg-red-500 text-white px-6 py-2 rounded-lg hover:bg-red-600 transition-colors"
          >
            Try Again
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen lg:h-screen flex flex-col">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="flex-shrink-0 p-4 sm:p-6 pb-3 sm:pb-4 space-y-3"
      >
        <div className="flex flex-col sm:flex-row sm:justify-between sm:items-start gap-3">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold text-white mb-1">
              Issue Map
            </h1>
            <p className="text-sm text-gray-400">
              Explore pinned civic issues near you
            </p>
          </div>

          {/* Action Buttons */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleLocateMe}
              disabled={isLocating}
              aria-label="Center map on my location"
              className="min-h-[44px] flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-blue-500 hover:bg-blue-600 disabled:bg-blue-500/50 text-white text-sm font-medium transition-colors"
            >
              {isLocating ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Navigation className="h-4 w-4" />
              )}
              <span>{isLocating ? 'Locating...' : 'Locate Me'}</span>
            </button>

            <button
              type="button"
              onClick={() => setShowStats(!showStats)}
              className={`min-w-[44px] min-h-[44px] flex items-center justify-center rounded-xl transition-all duration-200 ${
                showStats
                  ? 'bg-blue-500 text-white'
                  : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10'
              }`}
              title="Statistics"
              aria-label="Toggle issue statistics"
            >
              <BarChart3 className="h-5 w-5" />
            </button>

            <button
              type="button"
              onClick={() => setShowLayers(!showLayers)}
              className={`min-w-[44px] min-h-[44px] flex items-center justify-center rounded-xl transition-all duration-200 ${
                showLayers
                  ? 'bg-purple-500 text-white'
                  : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10'
              }`}
              title="Layers"
              aria-label="Toggle map layers"
            >
              <Layers className="h-5 w-5" />
            </button>

            <button
              type="button"
              onClick={() => setShowFilters(!showFilters)}
              className={`min-h-[44px] flex items-center space-x-1.5 px-3.5 py-2.5 rounded-xl text-sm transition-all duration-200 ${
                showFilters
                  ? 'bg-gradient-to-r from-blue-500 to-purple-600 text-white'
                  : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10'
              }`}
            >
              <Filter className="h-4 w-4" />
              <span>Filters</span>
            </button>
          </div>
        </div>

        {/* Search + Issues Toggle Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center gap-3">
          <form onSubmit={handleSearch} className="relative flex-1 max-w-md flex gap-2">
            <div className="flex-1 min-w-0 flex items-center gap-2 px-3 bg-white/5 border border-white/10 rounded-xl focus-within:ring-2 focus-within:ring-blue-500">
              <Search className="h-4 w-4 text-gray-400 shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search area, street, or issue..."
                className="w-full min-h-[44px] py-2 bg-transparent text-base sm:text-sm text-white placeholder-gray-400 focus:outline-none"
              />
              {searchQuery && (
                <button
                  type="button"
                  aria-label="Clear search"
                  onClick={() => {
                    setSearchQuery('');
                    setMapNotice(null);
                    const nextFilters = { ...filters };
                    delete nextFilters.search;
                    dispatch(setFilters(nextFilters));
                  }}
                  className="min-w-[36px] min-h-[36px] flex items-center justify-center text-gray-400 hover:text-white shrink-0"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>
            <button
              type="submit"
              disabled={isSearching}
              className="min-h-[44px] px-4 py-2.5 bg-white/10 hover:bg-white/20 text-white text-sm rounded-xl transition-colors shrink-0"
            >
              {isSearching ? '...' : 'Search'}
            </button>
          </form>

          <button
            type="button"
            onClick={() => dispatch(toggleLayer('issues'))}
            className={`self-start sm:self-auto min-h-[44px] flex items-center space-x-2 px-3 py-2 rounded-lg text-sm transition-all duration-200 ${
              selectedLayers.includes('issues')
                ? 'bg-white/10 text-white border border-white/20'
                : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10'
            }`}
          >
            {selectedLayers.includes('issues') ? (
              <Eye className="h-4 w-4" />
            ) : (
              <EyeOff className="h-4 w-4" />
            )}
            <AlertTriangle className="h-4 w-4 text-red-400" />
            <span>Pinned Issues</span>
            <span className="text-xs bg-white/10 px-1.5 py-0.5 rounded">
              {pinnedIssues.length}
            </span>
          </button>
        </div>

        {mapNotice && (
          <div
            role="status"
            className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs sm:text-sm text-amber-200 flex items-center justify-between gap-2"
          >
            <span>{mapNotice}</span>
            <button
              type="button"
              onClick={() => setMapNotice(null)}
              aria-label="Dismiss map notice"
              className="text-amber-300 hover:text-white shrink-0"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}
      </motion.div>

      {/* Map Container */}
      <div className="relative h-[520px] lg:flex-1 lg:h-auto lg:min-h-[540px] px-4 sm:px-6 pb-20 sm:pb-6">
        <InteractiveMap mapData={mapData} viewport={viewportTarget} />

        {!isLoading && pinnedIssues.length === 0 && (
          <div className="pointer-events-none absolute inset-x-0 bottom-24 sm:bottom-10 flex justify-center z-20 px-4">
            <div className="bg-slate-900/90 border border-white/15 text-gray-200 text-xs sm:text-sm px-4 py-2 rounded-full shadow-lg">
              No pinned civic issues match this view yet.
            </div>
          </div>
        )}

        {/* Side Panels */}
        <AnimatePresence>
          {showStats && (
            <motion.div
              initial={{ opacity: 0, x: 300 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 300 }}
              className="absolute top-4 right-4 sm:right-6 z-40"
            >
              <MapStatistics
                statistics={statistics}
                onClose={() => setShowStats(false)}
              />
            </motion.div>
          )}

          {showLayers && (
            <motion.div
              initial={{ opacity: 0, x: -300 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -300 }}
              className="absolute top-4 left-4 sm:left-6 z-40"
            >
              <LayerControl
                layers={mapData?.layers || []}
                onClose={() => setShowLayers(false)}
              />
            </motion.div>
          )}

          {showFilters && (
            <motion.div
              initial={{ opacity: 0, y: -40 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -40 }}
              className="absolute top-4 inset-x-4 sm:left-1/2 sm:right-auto sm:-translate-x-1/2 z-40 sm:w-full sm:max-w-xl"
            >
              <MapFilters onClose={() => setShowFilters(false)} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};

export default Maps;
