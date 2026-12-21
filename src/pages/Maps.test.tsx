import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';

vi.mock('../store', async () => {
  const redux = await import('react-redux');
  return {
    useAppDispatch: redux.useDispatch,
    useAppSelector: redux.useSelector,
  };
});

vi.mock('../components/maps/InteractiveMap', () => ({
  default: () => <div data-testid="mock-interactive-map" />,
}));

import Maps from './Maps';

describe('Maps page controls', () => {
  it('shows Locate Me, Search, and Pinned Issues only without Events/Facilities/Districts toggles', () => {
    const store = configureStore({
      reducer: {
        maps: () => ({
          mapData: {
            issues: [
              {
                id: 'issue-1',
                title: 'Broken streetlamp',
                latitude: 23.0225,
                longitude: 72.5714,
                coordinates: { latitude: 23.0225, longitude: 72.5714 },
              },
            ],
            events: [],
            facilities: [],
            districts: [],
            layers: [],
          },
          statistics: null,
          isLoading: false,
          error: null,
          selectedLayers: ['issues'],
          filters: { layers: ['issues'], enable_clustering: true, cluster_distance: 50 },
        }),
      },
    });

    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter>
          <Maps />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('Locate Me');
    expect(html).toContain('Pinned Issues');
    expect(html).not.toContain('Facilities');
    expect(html).not.toContain('Districts');
    expect(html).not.toContain('Events');
  });
});
