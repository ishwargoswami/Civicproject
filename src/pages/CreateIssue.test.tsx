import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { Provider } from 'react-redux';
import { configureStore } from '@reduxjs/toolkit';
import CreateIssue from './CreateIssue';
import apiClient, { issuesAPI } from '../services/realApi';

describe('CreateIssue location capture and payload', () => {
  it('renders visible mobile locate button, map pin picker, and area/address inputs without alert()', () => {
    const store = configureStore({
      reducer: {
        issues: () => ({ isLoading: false, error: null }),
      },
    });

    const html = renderToStaticMarkup(
      <Provider store={store}>
        <MemoryRouter initialEntries={['/dashboard/issues/new?category=garbage']}>
          <CreateIssue />
        </MemoryRouter>
      </Provider>,
    );

    expect(html).toContain('Use Current Location');
    expect(html).not.toContain('hidden sm:inline');
    expect(html).toContain('data-testid="pin-picker-map"');
    expect(html).toContain('Area / Locality');
    expect(html).toContain('Address or Nearby Landmark');
    expect(html).toContain('pb-24');
    expect(html).toContain('Take a photo');
    expect(html).not.toContain('type="file"');
  });

  it('sends accuracy_m, area, and valid single-axis zero coordinates while omitting sentinel (0,0)', async () => {
    const postSpy = vi
      .spyOn(apiClient, 'post')
      .mockResolvedValue({ data: {} } as never);

    await issuesAPI.createIssue({
      title: 'Equator drain clog',
      description: 'Blocked drain near equator crossing',
      category: 'water_drainage',
      priority: 'high',
      location: {
        latitude: 0,
        longitude: 72.5,
        accuracy_m: 12.5,
        area: 'Harbour Ward',
        address: 'Marine Road',
      },
      images: [],
    });

    const firstForm = postSpy.mock.calls[0][1] as FormData;
    expect(firstForm.get('category')).toBe('water_drainage');
    expect(firstForm.get('latitude')).toBe('0');
    expect(firstForm.get('longitude')).toBe('72.5');
    expect(firstForm.get('accuracy_m')).toBe('12.5');
    expect(firstForm.get('area')).toBe('Harbour Ward');

    postSpy.mockClear();

    await issuesAPI.createIssue({
      title: 'Manual no-accuracy pin',
      description: 'Dropped manually without GPS accuracy',
      category: 'road_pothole',
      priority: 'medium',
      location: {
        latitude: 0,
        longitude: 0,
        accuracy_m: null,
        address: 'Unresolved sentinel should omit coords',
      },
      images: [],
    });

    const secondForm = postSpy.mock.calls[0][1] as FormData;
    expect(secondForm.get('latitude')).toBeNull();
    expect(secondForm.get('longitude')).toBeNull();
    expect(secondForm.get('accuracy_m')).toBeNull();

    postSpy.mockRestore();
  });
});
