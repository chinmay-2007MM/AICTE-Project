import { apiClient } from './client';
import type { InventoryReportResponse, MaturityReportResponse } from '../types';

export const reportsApi = {
  getInventory: async (institutionId?: string): Promise<InventoryReportResponse> => {
    return apiClient.get<InventoryReportResponse>('/reports/inventory', {
      institution_id: institutionId,
    });
  },

  getMaturities: async (daysAhead = 90, institutionId?: string): Promise<MaturityReportResponse> => {
    return apiClient.get<MaturityReportResponse>('/reports/maturities', {
      days_ahead: daysAhead,
      institution_id: institutionId,
    });
  },

  downloadInventoryCsv: async (institutionId?: string): Promise<Blob> => {
    return apiClient.downloadBlob('/reports/export/fdrs.csv', {
      institution_id: institutionId,
    });
  },
};
