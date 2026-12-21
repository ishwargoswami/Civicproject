import type LType from 'leaflet';

/**
 * Enable cooperative touch gestures on mobile/coarse-pointer devices so
 * single-finger vertical scrolling glides over the map without scroll-trapping,
 * while two fingers pan/pinch-zoom and single taps still interact with pins.
 */
export function attachCooperativeTouchGestures(
  container: HTMLElement,
  map: LType.Map,
  onShowHint: (visible: boolean) => void,
): () => void {
  if (typeof window === 'undefined') {
    return () => {};
  }

  const isCoarsePointer =
    window.matchMedia?.('(pointer: coarse)').matches ||
    'ontouchstart' in window ||
    navigator.maxTouchPoints > 0;

  if (!isCoarsePointer) {
    map.dragging.enable();
    return () => {};
  }

  container.classList.add('leaflet-touch-cooperative');
  map.dragging.disable();

  let hintTimer: ReturnType<typeof setTimeout> | null = null;
  let touchStartY = 0;

  const triggerHint = () => {
    onShowHint(true);
    if (hintTimer) clearTimeout(hintTimer);
    hintTimer = setTimeout(() => {
      onShowHint(false);
    }, 1800);
  };

  const handleTouchStart = (e: TouchEvent) => {
    if (e.touches.length >= 2) {
      map.dragging.enable();
      map.touchZoom.enable();
      onShowHint(false);
    } else {
      map.dragging.disable();
      touchStartY = e.touches[0]?.clientY ?? 0;
    }
  };

  const handleTouchMove = (e: TouchEvent) => {
    if (e.touches.length === 1) {
      const currentY = e.touches[0]?.clientY ?? touchStartY;
      if (Math.abs(currentY - touchStartY) > 12) {
        triggerHint();
      }
    }
  };

  const handleTouchEnd = (e: TouchEvent) => {
    if (e.touches.length < 2) {
      map.dragging.disable();
    }
  };

  container.addEventListener('touchstart', handleTouchStart, { passive: true });
  container.addEventListener('touchmove', handleTouchMove, { passive: true });
  container.addEventListener('touchend', handleTouchEnd, { passive: true });
  container.addEventListener('touchcancel', handleTouchEnd, { passive: true });

  return () => {
    container.classList.remove('leaflet-touch-cooperative');
    container.removeEventListener('touchstart', handleTouchStart);
    container.removeEventListener('touchmove', handleTouchMove);
    container.removeEventListener('touchend', handleTouchEnd);
    container.removeEventListener('touchcancel', handleTouchEnd);
    if (hintTimer) clearTimeout(hintTimer);
  };
}
