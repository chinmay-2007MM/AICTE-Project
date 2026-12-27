import { apiClient } from './client';
import type { AlertResponse, AlertRunSummary } from '../types';

export const alertsApi = {
  list: async (params?: { skip?: number; limit?: number; status_filter?: string }): Promise<AlertResponse[]> => {
    return apiClient.get<AlertResponse[]>('/alerts', params);
  },

  runCheck: async (): Promise<AlertRunSummary> => {
    return apiClient.post<AlertRunSummary>('/alerts/run-check');
  },
};
