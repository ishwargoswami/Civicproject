import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowLeft,
  MapPin,
  AlertTriangle,
  Camera,
  X,
  Loader2,
  Navigation,
  CheckCircle2,
  Info,
} from 'lucide-react';
import { useAppSelector } from '../store';
import { issuesAPI } from '../services/realApi';
import type { CreatedIssue } from '../types/issue';
import { getApiErrorMessage } from '../utils/apiError';
import { saveGuestReport } from '../utils/guestReports';
import { getAreaChoice, setMyArea } from '../utils/myArea';
import NearbyIssues from '../components/issues/NearbyIssues';
import ReportSubmitted from '../components/issues/ReportSubmitted';
import { aiAPI, AISuggestionResponse } from '../services/ai';
import AISuggestionCard from '../components/issues/AISuggestionCard';
import { applySuggestionToForm } from '../utils/aiSuggestion';
import { CANONICAL_CATEGORIES } from '../utils/issueStatus';
import { compressImages } from '../utils/imageCompression';
import PinPickerMap from '../components/maps/PinPickerMap';
import VoiceInput from '../components/ui/VoiceInput';
import { appendSpeech } from '../utils/speech';
import {
  HIGH_ACCURACY_GEO_OPTIONS,
  formatAccuracyLabel,
  getGeolocationErrorMessage,
  isCoarseAccuracy,
  isValidCoordinatePair,
  reverseGeocodeNominatim,
  validateIssueLocationSubmission,
} from '../utils/location';

const resolveInitialCategory = (param: string | null): string =>
  CANONICAL_CATEGORIES.find(({ slug }) => slug === param)?.slug ?? CANONICAL_CATEGORIES[0].slug;

const CreateIssue: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  // Words the person already told the assistant.
  const told = (useLocation().state as { description?: string } | null)?.description ?? '';
  const user = useAppSelector((state) => state.auth?.user);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<{ issue: CreatedIssue; isSaved: boolean } | null>(null);

  const [formData, setFormData] = useState({
    title: '',
    description: told,
    category: resolveInitialCategory(searchParams.get('category')),
    priority: 'medium',
    location: {
      latitude: null as number | null,
      longitude: null as number | null,
      accuracy_m: null as number | null,
      area: '',
      address: '',
    },
  });

  const [pinSource, setPinSource] = useState<'gps' | 'manual' | null>(null);
  const [addressEditedAfterPin, setAddressEditedAfterPin] = useState(false);
  const [geocodeNote, setGeocodeNote] = useState('');
  const [isGeocoding, setIsGeocoding] = useState(false);
  const [images, setImages] = useState<File[]>([]);
  const imagePreviews = useMemo(() => images.map((file) => URL.createObjectURL(file)), [images]);
  const [imageError, setImageError] = useState('');
  const [locationError, setLocationError] = useState('');
  const [submitError, setSubmitError] = useState('');
  const [isGettingLocation, setIsGettingLocation] = useState(false);
  const [aiSuggestion, setAiSuggestion] = useState<AISuggestionResponse | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState('');
  const [aiDismissed, setAiDismissed] = useState(false);

  const geocodeAbortRef = useRef<AbortController | null>(null);
  const geocodeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const aiAbortRef = useRef<AbortController | null>(null);
  const aiTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastAnalyzedPhotoRef = useRef<{
    file: File;
    photoQuality: AISuggestionResponse['photo_quality'];
  } | null>(null);
  const addressEditedRef = useRef(false);
  const pinRequestSeqRef = useRef(0);

  useEffect(
    () => () => imagePreviews.forEach((url) => URL.revokeObjectURL(url)),
    [imagePreviews],
  );

  useEffect(() => {
    return () => {
      if (geocodeTimerRef.current) {
        clearTimeout(geocodeTimerRef.current);
      }
      if (aiTimerRef.current) {
        clearTimeout(aiTimerRef.current);
      }
      geocodeAbortRef.current?.abort();
      aiAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (aiDismissed) {
      return;
    }

    const trimmedTitle = formData.title.trim();
    const trimmedDesc = formData.description.trim();
    const primaryPhoto = images[0] || null;

    if (trimmedTitle.length + trimmedDesc.length < 4 && !primaryPhoto) {
      setAiSuggestion(null);
      setAiError('');
      setAiLoading(false);
      return;
    }

    if (aiTimerRef.current) {
      clearTimeout(aiTimerRef.current);
    }

    aiTimerRef.current = setTimeout(async () => {
      aiAbortRef.current?.abort();
      const controller = new AbortController();
      aiAbortRef.current = controller;

      setAiLoading(true);
      setAiError('');
      try {
        const cachedForSamePhoto =
          primaryPhoto && lastAnalyzedPhotoRef.current?.file === primaryPhoto
            ? lastAnalyzedPhotoRef.current.photoQuality
            : null;

        const result = await aiAPI.suggestReport(
          {
            title: trimmedTitle,
            description: trimmedDesc,
            area: formData.location.area,
            address: formData.location.address,
            latitude: formData.location.latitude,
            longitude: formData.location.longitude,
            photo: cachedForSamePhoto ? null : primaryPhoto,
          },
          controller.signal,
        );
        if (!controller.signal.aborted) {
          if (primaryPhoto && !cachedForSamePhoto) {
            lastAnalyzedPhotoRef.current = {
              file: primaryPhoto,
              photoQuality: result.photo_quality,
            };
          } else if (!primaryPhoto) {
            lastAnalyzedPhotoRef.current = null;
          }
          const finalSuggestion =
            cachedForSamePhoto && !result.photo_quality.checked
              ? { ...result, photo_quality: cachedForSamePhoto }
              : result;
          setAiSuggestion(finalSuggestion);
        }
      } catch (err: unknown) {
        if (controller.signal.aborted) {
          return;
        }
        const message =
          err && typeof err === 'object' && 'response' in err
            ? 'Could not load assistant suggestions right now. You can still submit normally.'
            : 'Assistant suggestions unavailable offline. You can still submit normally.';
        setAiError(message);
      } finally {
        if (!controller.signal.aborted) {
          setAiLoading(false);
        }
      }
    }, 550);

    return () => {
      if (aiTimerRef.current) {
        clearTimeout(aiTimerRef.current);
      }
    };
  }, [
    aiDismissed,
    formData.title,
    formData.description,
    formData.location.area,
    formData.location.address,
    formData.location.latitude,
    formData.location.longitude,
    images,
  ]);

  const hasConfirmedPin = isValidCoordinatePair(
    formData.location.latitude,
    formData.location.longitude,
  );
  const accuracyLabel = formatAccuracyLabel(formData.location.accuracy_m);
  const coarseGpsWarning = isCoarseAccuracy(formData.location.accuracy_m);

  const runReverseGeocode = async (
    latitude: number,
    longitude: number,
    requestSeq: number,
  ) => {
    geocodeAbortRef.current?.abort();
    const controller = new AbortController();
    geocodeAbortRef.current = controller;

    setIsGeocoding(true);
    setGeocodeNote('');

    const result = await reverseGeocodeNominatim(latitude, longitude, controller.signal);
    if (controller.signal.aborted || pinRequestSeqRef.current !== requestSeq) {
      return;
    }

    setIsGeocoding(false);

    if (!result) {
      setGeocodeNote(
        'Pin saved. Could not look up street details automatically — you can type the address or landmark manually.',
      );
      return;
    }

    if (!addressEditedRef.current) {
      setFormData((prev) => ({
        ...prev,
        location: {
          ...prev.location,
          address: prev.location.address.trim()
            ? prev.location.address
            : result.address || '',
          area: prev.location.area.trim()
            ? prev.location.area
            : result.area || '',
        },
      }));
    }
  };

  const scheduleReverseGeocode = (
    latitude: number,
    longitude: number,
    requestSeq: number,
    delayMs = 400,
  ) => {
    if (geocodeTimerRef.current) {
      clearTimeout(geocodeTimerRef.current);
      geocodeTimerRef.current = null;
    }
    geocodeAbortRef.current?.abort();
    if (delayMs <= 0) {
      void runReverseGeocode(latitude, longitude, requestSeq);
      return;
    }
    geocodeTimerRef.current = setTimeout(() => {
      geocodeTimerRef.current = null;
      void runReverseGeocode(latitude, longitude, requestSeq);
    }, delayMs);
  };

  const handleInputChange = (
    e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>,
  ) => {
    const { name, value } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: value,
    }));
  };

  const handleLocationChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { value } = e.target;
    setFormData((prev) => ({
      ...prev,
      location: {
        ...prev.location,
        address: value,
      },
    }));
    if (hasConfirmedPin) {
      addressEditedRef.current = true;
      setAddressEditedAfterPin(true);
    }
    setLocationError('');
  };

  const handleAreaChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { value } = e.target;
    setFormData((prev) => ({
      ...prev,
      location: {
        ...prev.location,
        area: value,
      },
    }));
    if (hasConfirmedPin) {
      addressEditedRef.current = true;
      setAddressEditedAfterPin(true);
    }
  };

  const handleMapPinChange = (latitude: number, longitude: number) => {
    if (!isValidCoordinatePair(latitude, longitude)) {
      return;
    }
    const requestSeq = ++pinRequestSeqRef.current;
    addressEditedRef.current = false;
    setAddressEditedAfterPin(false);
    setPinSource('manual');
    setLocationError('');

    // Clear GPS accuracy when citizen manually drops or drags the pin.
    setFormData((prev) => ({
      ...prev,
      location: {
        ...prev.location,
        latitude,
        longitude,
        accuracy_m: null,
      },
    }));

    scheduleReverseGeocode(latitude, longitude, requestSeq, 400);
  };

  const getCurrentLocation = () => {
    setLocationError('');
    setGeocodeNote('');

    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setLocationError(getGeolocationErrorMessage(null));
      return;
    }

    setIsGettingLocation(true);

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const { latitude, longitude, accuracy } = position.coords;
        setIsGettingLocation(false);

        if (!isValidCoordinatePair(latitude, longitude)) {
          setLocationError(
            'Your device returned an invalid location. Please retry or drop a pin manually on the map.',
          );
          return;
        }

        const requestSeq = ++pinRequestSeqRef.current;
        const normalizedAccuracy =
          typeof accuracy === 'number' && Number.isFinite(accuracy) && accuracy >= 0
            ? Math.round(accuracy * 10) / 10
            : null;

        addressEditedRef.current = false;
        setAddressEditedAfterPin(false);
        setPinSource('gps');

        setFormData((prev) => ({
          ...prev,
          location: {
            ...prev.location,
            latitude,
            longitude,
            accuracy_m: normalizedAccuracy,
          },
        }));

        scheduleReverseGeocode(latitude, longitude, requestSeq, 0);
      },
      (error) => {
        setIsGettingLocation(false);
        setLocationError(getGeolocationErrorMessage(error));
      },
      HIGH_ACCURACY_GEO_OPTIONS,
    );
  };

  const handleImageUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    setImageError('');

    if (files.length + images.length > 5) {
      setImageError('You can upload at most 5 photos per issue.');
      return;
    }

    e.target.value = '';
    setImages([...images, ...files]);
    setAiDismissed(false);
  };

  const handleAcceptAISuggestion = (suggestion: AISuggestionResponse) => {
    setFormData((prev) => applySuggestionToForm(prev, suggestion));
    if (suggestion.decision_log_id) {
      void aiAPI.submitDecisionFeedback(suggestion.decision_log_id, true).catch(() => {});
    }
  };

  const handleDismissAISuggestion = () => {
    if (aiSuggestion?.decision_log_id) {
      void aiAPI.submitDecisionFeedback(aiSuggestion.decision_log_id, false).catch(() => {});
    }
    setAiDismissed(true);
    setAiSuggestion(null);
    setAiError('');
  };

  const handleApplyCleanTitle = (cleanTitle: string) => {
    setFormData((prev) => ({
      ...prev,
      title: cleanTitle,
    }));
  };

  const removeImage = (index: number) => {
    setImages(images.filter((_, i) => i !== index));
    setImageError('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    const locationValidationError = validateIssueLocationSubmission(formData.location);
    if (locationValidationError) {
      setLocationError(locationValidationError);
      return;
    }

    setSubmitError('');
    setIsSubmitting(true);
    try {
      const { data } = await issuesAPI.createIssue({
        ...formData,
        images: await compressImages(images),
      });
      const isSaved =
        !data.guest_key ||
        saveGuestReport({
          id: data.id,
          key: data.guest_key,
          code: data.tracking_code,
          title: data.title,
        });
      const { latitude, longitude, area } = formData.location;
      // Somebody who never chose a place most likely lives near what they report.
      if (!getAreaChoice().area && latitude !== null && longitude !== null) {
        setMyArea({ name: area.trim() || 'your report', latitude, longitude });
      }
      setSubmitted({ issue: data, isSaved });
    } catch (error) {
      setSubmitError(getApiErrorMessage(error, 'Your issue could not be saved. Please try again.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  if (submitted) return <ReportSubmitted {...submitted} />;

  return (
    <div className="p-4 sm:p-6 pb-24 sm:pb-8 max-w-4xl mx-auto">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="flex items-center mb-6 sm:mb-8"
      >
        <button
          type="button"
          onClick={() => navigate('/dashboard/issues')}
          aria-label="Back to issues"
          className="mr-3 p-2 text-gray-400 hover:text-white transition-colors"
        >
          <ArrowLeft className="h-6 w-6" />
        </button>
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-white mb-1">Report an Issue</h1>
          <p className="text-sm sm:text-base text-gray-400">
            {user
              ? 'Pin the exact spot so neighbours and officials can find it quickly'
              : 'No account needed. You get a code to follow what happens.'}
          </p>
        </div>
      </motion.div>

      {/* Form */}
      <motion.form
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.1 }}
        onSubmit={handleSubmit}
        className="bg-white/5 border border-white/10 rounded-xl p-5 sm:p-8 space-y-6"
      >
        {submitError && (
          <div
            role="alert"
            className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300"
          >
            {submitError}
          </div>
        )}

        {/* Title */}
        <div>
          <label htmlFor="title" className="block text-sm font-medium text-gray-300 mb-2">
            Issue Title *
          </label>
          <input
            type="text"
            id="title"
            name="title"
            required
            maxLength={200}
            value={formData.title}
            onChange={handleInputChange}
            className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="Briefly describe the issue"
          />
        </div>

        {/* Description */}
        <div>
          <label htmlFor="description" className="block text-sm font-medium text-gray-300 mb-2">
            Description *
          </label>
          <textarea
            id="description"
            name="description"
            required
            maxLength={5000}
            rows={4}
            value={formData.description}
            onChange={handleInputChange}
            className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
            placeholder="Provide detailed information about the issue"
          />
          <div className="mt-2">
            <VoiceInput
              onText={(spoken) =>
                setFormData((prev) => ({
                  ...prev,
                  description: appendSpeech(prev.description, spoken, 5000),
                }))
              }
            />
          </div>
        </div>

        <AISuggestionCard
          suggestion={aiSuggestion}
          isLoading={aiLoading}
          error={aiError}
          currentTitle={formData.title}
          onAccept={handleAcceptAISuggestion}
          onDismiss={handleDismissAISuggestion}
          onApplyCleanTitle={handleApplyCleanTitle}
        />

        {/* Category and Priority */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div>
            <label htmlFor="category" className="block text-sm font-medium text-gray-300 mb-2">
              Category *
            </label>
            <select
              id="category"
              name="category"
              value={formData.category}
              onChange={handleInputChange}
              className="w-full px-4 py-3 bg-slate-900 border border-white/10 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              {CANONICAL_CATEGORIES.map((option) => (
                <option key={option.slug} value={option.slug}>
                  {option.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="priority" className="block text-sm font-medium text-gray-300 mb-2">
              How urgent is it? *
            </label>
            <select
              id="priority"
              name="priority"
              value={formData.priority}
              onChange={handleInputChange}
              className="w-full px-4 py-3 bg-slate-900 border border-white/10 rounded-lg text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="critical">Critical</option>
            </select>
          </div>
        </div>

        {/* Location */}
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <label htmlFor="location" className="block text-sm font-medium text-gray-300">
                Pin Location *
              </label>
              <p className="text-xs text-gray-400">
                Capture your GPS fix or tap/drag on the map to set the exact pin
              </p>
            </div>
            <button
              type="button"
              onClick={getCurrentLocation}
              disabled={isGettingLocation}
              aria-label="Use current GPS location"
              className="w-full sm:w-auto min-h-[44px] px-4 py-2.5 bg-blue-500 hover:bg-blue-600 disabled:bg-blue-500/50 text-white text-sm font-medium rounded-lg transition-colors flex items-center justify-center gap-2 shrink-0"
            >
              {isGettingLocation ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Navigation className="h-4 w-4" />
              )}
              <span>{isGettingLocation ? 'Locating...' : 'Use Current Location'}</span>
            </button>
          </div>

          <PinPickerMap
            latitude={formData.location.latitude}
            longitude={formData.location.longitude}
            onPinChange={handleMapPinChange}
          />

          {/* Accuracy & Pin Status */}
          {accuracyLabel && (
            <div
              className={`rounded-lg border px-3 py-2 text-xs sm:text-sm flex items-start gap-2 ${
                coarseGpsWarning
                  ? 'border-amber-500/40 bg-amber-500/10 text-amber-200'
                  : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
              }`}
            >
              {coarseGpsWarning ? (
                <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
              ) : (
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
              )}
              <div>
                <p className="font-medium">{accuracyLabel}</p>
                {coarseGpsWarning && (
                  <p className="text-amber-300 mt-0.5">
                    GPS accuracy is coarse (over 100m). Drag the pin or tap the map above to move it to the exact spot.
                  </p>
                )}
              </div>
            </div>
          )}

          {!accuracyLabel && pinSource === 'manual' && hasConfirmedPin && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs sm:text-sm text-emerald-200 flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
              <span>Manual map pin confirmed — submitted coordinates come from your map pin.</span>
            </div>
          )}

          {isGeocoding && (
            <p className="text-xs text-gray-400 flex items-center gap-1.5">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Looking up street and area name...</span>
            </p>
          )}

          {geocodeNote && !isGeocoding && (
            <p className="text-xs text-blue-300 flex items-start gap-1.5">
              <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>{geocodeNote}</span>
            </p>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="area" className="block text-sm font-medium text-gray-300 mb-1.5">
                Area / Locality
              </label>
              <input
                type="text"
                id="area"
                name="area"
                value={formData.location.area}
                onChange={handleAreaChange}
                className="w-full min-h-[44px] px-4 py-2.5 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 text-base sm:text-sm"
                placeholder="Neighbourhood or locality (e.g. Navrangpura)"
              />
            </div>

            <div>
              <label htmlFor="location" className="block text-sm font-medium text-gray-300 mb-1.5">
                Address or Nearby Landmark
              </label>
              <div className="flex items-center gap-2.5 px-3 bg-white/5 border border-white/10 rounded-lg focus-within:ring-2 focus-within:ring-blue-500">
                <MapPin className="h-4 w-4 text-gray-400 shrink-0 pointer-events-none" />
                <input
                  type="text"
                  id="location"
                  value={formData.location.address}
                  onChange={handleLocationChange}
                  className="w-full min-h-[44px] py-2.5 bg-transparent text-white placeholder-gray-400 focus:outline-none text-base sm:text-sm"
                  placeholder="Street, building, or landmark"
                />
              </div>
            </div>
          </div>

          {addressEditedAfterPin && hasConfirmedPin && (
            <p className="text-xs text-amber-300 flex items-start gap-1.5">
              <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>
                Address text edited manually — submitted coordinates remain at the confirmed map pin unless you drag or tap the map to move it.
              </span>
            </p>
          )}

          {locationError && (
            <p role="alert" className="text-red-400 text-sm">
              {locationError}
            </p>
          )}
        </div>

        <NearbyIssues
          latitude={formData.location.latitude}
          longitude={formData.location.longitude}
          category={formData.category}
        />

        {/* Image Upload */}
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-2">
            Photos (Optional)
          </label>
          <p className="text-gray-400 text-sm mb-4">
            Upload up to 5 photos to help illustrate the issue
          </p>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-2">
            {imagePreviews.map((preview, index) => (
              <div key={index} className="relative">
                <img
                  src={preview}
                  alt={`Preview ${index + 1}`}
                  className="w-full h-24 object-cover rounded-lg"
                />
                <button
                  type="button"
                  onClick={() => removeImage(index)}
                  aria-label={`Remove photo ${index + 1}`}
                  className="absolute -top-2 -right-2 bg-red-500 text-white rounded-full p-1 hover:bg-red-600 transition-colors"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ))}

            {images.length < 5 && (
              <label className="w-full h-24 border-2 border-dashed border-white/20 rounded-lg flex flex-col items-center justify-center cursor-pointer hover:border-white/40 transition-colors">
                <Camera className="h-6 w-6 text-gray-400 mb-1" />
                <span className="text-gray-400 text-xs">Add Photo</span>
                <input
                  type="file"
                  multiple
                  accept="image/*"
                  onChange={handleImageUpload}
                  className="hidden"
                />
              </label>
            )}
          </div>

          {imageError && (
            <p role="alert" className="text-red-400 text-sm mt-2">
              {imageError}
            </p>
          )}
        </div>

        {/* Submit Button */}
        <div className="flex flex-col-reverse sm:flex-row justify-end gap-3 sm:space-x-4 pt-2">
          <button
            type="button"
            onClick={() => navigate('/dashboard/issues')}
            className="w-full sm:w-auto px-6 py-3 border border-white/20 text-white rounded-lg hover:bg-white/5 transition-colors"
          >
            Cancel
          </button>
          <motion.button
            type="submit"
            disabled={isSubmitting}
            className="w-full sm:w-auto px-6 py-3 bg-gradient-to-r from-blue-500 to-purple-600 text-white rounded-lg hover:from-blue-600 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 flex items-center justify-center space-x-2"
            whileHover={{ scale: isSubmitting ? 1 : 1.02 }}
            whileTap={{ scale: isSubmitting ? 1 : 0.98 }}
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                <span>Submitting...</span>
              </>
            ) : (
              <>
                <AlertTriangle className="h-5 w-5" />
                <span>Report Issue</span>
              </>
            )}
          </motion.button>
        </div>
      </motion.form>
    </div>
  );
};

export default CreateIssue;
