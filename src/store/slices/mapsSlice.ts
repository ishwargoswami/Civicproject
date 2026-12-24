import { createAsyncThunk, createSlice } from '@reduxjs/toolkit';
import { MapData, MapFilters, mapsAPI, MapStatistics } from '../../services/mapsApi';
import { getApiErrorMessage } from '../../utils/apiError';

interface MapsState {
  mapData: MapData | null;
  statistics: MapStatistics | null;
  /** The filters of the newest request, so the map and the form always agree. */
  filters: MapFilters;
  isLoading: boolean;
  error: string | null;
  requestId: string | null;
}

const initialState: MapsState = {
  mapData: null,
  statistics: null,
  filters: {},
  isLoading: false,
  error: null,
  requestId: null,
};

export const fetchMapData = createAsyncThunk(
  'maps/fetchMapData',
  async (filters: MapFilters, { rejectWithValue }) => {
    try {
      return (await mapsAPI.getMapData(filters)).data;
    } catch (error) {
      return rejectWithValue(getApiErrorMessage(error, 'Could not load the map.'));
    }
  },
);

export const fetchMapStatistics = createAsyncThunk(
  'maps/fetchStatistics',
  async () => (await mapsAPI.getStatistics()).data,
);

const mapsSlice = createSlice({
  name: 'maps',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchMapData.pending, (state, action) => {
        state.isLoading = true;
        state.error = null;
        state.filters = action.meta.arg;
        state.requestId = action.meta.requestId;
      })
      .addCase(fetchMapData.fulfilled, (state, action) => {
        if (state.requestId !== action.meta.requestId) return;
        state.isLoading = false;
        state.mapData = action.payload;
      })
      .addCase(fetchMapData.rejected, (state, action) => {
        if (state.requestId !== action.meta.requestId) return;
        state.isLoading = false;
        state.error = action.payload as string;
      })
      .addCase(fetchMapStatistics.fulfilled, (state, action) => {
        state.statistics = action.payload;
      });
  },
});

export default mapsSlice.reducer;
