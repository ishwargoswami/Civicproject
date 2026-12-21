import type { ReactNode } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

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
          description: 'Water-filled pothole',
          category_name: 'Road & Pothole',
          category_color: '#EF4444',
          category_icon: 'road',
          priority: 'high',
          status: 'reported',
          latitude: 23.0225,
          longitude: 72.5714,
          accuracy_m: 14,
          area: 'Navrangpura',
          address: 'CG Road',
          reporter_name: 'Asha',
          votes: 3,
          views: 10,
          coordinates: { latitude: 23.0225, longitude: 72.5714 },
          created_at: '2026-12-01T10:00:00Z',
          updated_at: '2026-12-01T10:00:00Z',
        },
        {
          id: 'issue-eq',
          title: 'Equator benchmark',
          description: 'Single axis 0 lat',
          category_name: 'Road & Pothole',
          category_color: '#EF4444',
          category_icon: 'road',
          priority: 'medium',
          status: 'reported',
          latitude: 0,
          longitude: 72.5,
          address: 'Equator Way',
          reporter_name: 'Ravi',
          votes: 1,
          views: 2,
          coordinates: { latitude: 0, longitude: 72.5 },
          created_at: '2026-12-01T10:00:00Z',
          updated_at: '2026-12-01T10:00:00Z',
        },
        {
          id: 'issue-null',
          title: 'Missing coordinates issue',
          description: 'Should not render on map',
          category_name: 'Garbage',
          category_color: '#10B981',
          category_icon: 'trash',
          priority: 'low',
          status: 'reported',
          latitude: null,
          longitude: null,
          address: 'Somewhere',
          reporter_name: 'Kiran',
          votes: 0,
          views: 1,
          coordinates: null,
          created_at: '2026-12-01T10:00:00Z',
          updated_at: '2026-12-01T10:00:00Z',
        },
      ],
      events: [
        {
          id: 'event-1',
          title: 'Fake dummy event',
          description: 'Should never render',
          category_name: 'Cleanliness',
          category_color: '#10B981',
          category_icon: 'calendar',
          location_name: 'Park',
          address: 'Central Park',
          latitude: 23.0225,
          longitude: 72.5714,
          is_online: false,
          start_date: '2026-12-05T10:00:00Z',
          end_date: '2026-12-05T12:00:00Z',
          capacity: 50,
          current_attendees: 10,
          organizer_name: 'Admin',
          organization: 'City',
          coordinates: { latitude: 23.0225, longitude: 72.5714 },
          available_spots: 40,
          is_full: false,
          is_past: false,
          is_upcoming: true,
          is_ongoing: false,
          created_at: '2026-12-01T10:00:00Z',
          updated_at: '2026-12-01T10:00:00Z',
        },
      ],
      facilities: [],
      districts: [],
      layers: [],
    };

    const pinned = filterPinnedItems(sample.issues);
    expect(pinned.map((entry) => entry.issue.id)).toEqual([
      'issue-1',
      'issue-eq',
    ]);

    const store = configureStore({
      reducer: {
        maps: () => ({
          selectedLayers: ['issues'],
          clusteringEnabled: true,
          mapCenter: [23.0225, 72.5714],
          mapZoom: 14,
        }),
      },
    });

    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter>
          <InteractiveMap mapData={sample} />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('data-zoom="14"');
    expect(html).toContain('data-center="[23.0225,72.5714]"');
    expect(html).toContain('Deep pothole near school');
    expect(html).toContain('Equator benchmark');
    expect(html).toContain('1 vote');
    expect(html).toContain('3 votes');
    expect(html).not.toContain('Missing coordinates issue');
    expect(html).not.toContain('Fake dummy event');
    expect(html).toContain('href="/dashboard/issues/issue-1"');
    expect(html).toContain('data-max-width="260"');
    expect(html).not.toContain('min-w-[300px]');
  });
});
