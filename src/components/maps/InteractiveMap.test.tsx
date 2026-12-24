import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';

vi.mock('../../store', async () => {
  const redux = await import('react-redux');
  return {
    useAppDispatch: redux.useDispatch,
    useAppSelector: redux.useSelector,
  };
});
vi.mock('leaflet/dist/leaflet.css', () => ({}));
vi.mock('leaflet', () => ({
  Icon: class MockIcon {
    options: unknown;
    constructor(options: unknown) {
      this.options = options;
    }
  },
}));
vi.mock('react-leaflet-cluster', () => ({
  default: ({ children }: { children: ReactNode }) => (
    <div data-testid="cluster-group">{children}</div>
  ),
}));
vi.mock('react-leaflet', () => ({
  MapContainer: ({
    center,
    zoom,
    children,
  }: {
    center: [number, number];
    zoom: number;
    children: ReactNode;
  }) => (
    <div
      data-testid="map-container"
      data-center={JSON.stringify(center)}
      data-zoom={String(zoom)}
    >
      {children}
    </div>
  ),
  TileLayer: () => <div data-testid="tile-layer" />,
  Marker: ({
    position,
    children,
  }: {
    position: [number, number];
    children: ReactNode;
  }) => (
    <div data-testid="issue-marker" data-position={JSON.stringify(position)}>
      {children}
    </div>
  ),
  Popup: ({
    maxWidth,
    children,
  }: {
    maxWidth?: number;
    children: ReactNode;
  }) => (
    <div data-testid="marker-popup" data-max-width={String(maxWidth ?? '')}>
      {children}
    </div>
  ),
  useMap: () => ({
    dragging: { enable: vi.fn() },
    touchZoom: { enable: vi.fn() },
    doubleClickZoom: { enable: vi.fn() },
    scrollWheelZoom: { enable: vi.fn() },
    boxZoom: { enable: vi.fn() },
    keyboard: { enable: vi.fn() },
    on: vi.fn(),
    off: vi.fn(),
    setView: vi.fn(),
  }),
}));

import InteractiveMap from './InteractiveMap';
import { filterPinnedItems } from '../../utils/location';
import type { MapData } from '../../services/mapsApi';

describe('InteractiveMap issue-only rendering and popups', () => {
  it('filters out null and (0,0) sentinel coordinates while keeping valid zero-axis coordinates', () => {
    const sample: MapData = {
      issues: [
        {
          id: 'issue-1',
          title: 'Deep pothole near school',
          category_name: 'Road & Pothole',
          category_color: '#EF4444',
          priority: 'high',
          status: 'reported',
          latitude: '23.022500',
          longitude: 72.5714,
          accuracy_m: 14,
          area: 'Navrangpura',
          address: 'CG Road',
          supporter_count: 3,
          created_at: '2026-12-01T10:00:00Z',
        },
        {
          id: 'issue-eq',
          title: 'Equator benchmark',
          category_name: 'Road & Pothole',
          category_color: '#EF4444',
          priority: 'medium',
          status: 'reported',
          latitude: 0,
          longitude: 72.5,
          address: 'Equator Way',
          supporter_count: 1,
          created_at: '2026-12-01T10:00:00Z',
        },
        {
          id: 'issue-null',
          title: 'Missing coordinates issue',
          category_name: 'Garbage',
          category_color: '#10B981',
          priority: 'low',
          status: 'reported',
          latitude: null,
          longitude: null,
          address: 'Somewhere',
          supporter_count: 0,
          created_at: '2026-12-01T10:00:00Z',
        },
      ],
      truncated: false,
    };

    const pinned = filterPinnedItems(sample.issues);
    expect(pinned.map((entry) => entry.issue.id)).toEqual([
      'issue-1',
      'issue-eq',
    ]);

    const html = renderToStaticMarkup(
      <MemoryRouter>
        <InteractiveMap mapData={sample} />
      </MemoryRouter>,
    );

    expect(html).toContain('data-zoom="14"');
    expect(html).toContain('data-center="[23.0225,72.5714]"');
    expect(html).toContain('Deep pothole near school');
    expect(html).toContain('Equator benchmark');
    expect(html).toContain('1 supporter');
    expect(html).toContain('3 supporters');
    expect(html).not.toContain('Missing coordinates issue');
    expect(html).toContain('href="/dashboard/issues/issue-1"');
    expect(html).toContain('data-max-width="260"');
    expect(html).not.toContain('min-w-[300px]');
  });
});
