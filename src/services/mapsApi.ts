import type { IssuePriority, IssueStatus } from '../types/issue';
import apiClient from './apiClient';

export interface IssueMapData {
  id: string;
  title: string;
  category_name: string;
  category_color: string;
  priority: IssuePriority;
  status: IssueStatus;
  latitude: number | string | null;
  longitude: number | string | null;
  accuracy_m?: number | null;
  area?: string;
  address: string;
  supporter_count: number;
  created_at: string;
}

export interface MapData {
  issues: IssueMapData[];
  /** More issues matched than were sent; zooming in loads the rest. */
  truncated: boolean;
}

export interface MapBounds {
  north: number;
  south: number;
  east: number;
  west: number;
}

export interface MapStatistics {
  total_issues: number;
  open_issues: number;
}

export interface MapFilters extends Partial<MapBounds> {
  issue_status?: string[];
  issue_priority?: string[];
  date_from?: string;
  date_to?: string;
  search?: string;
}

export const mapsAPI = {
  getMapData: (filters: MapFilters) => apiClient.post<MapData>('/maps/data/', filters),
  getStatistics: () => apiClient.get<MapStatistics>('/maps/statistics/'),
};
