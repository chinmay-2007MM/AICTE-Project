import { apiClient } from './client';
import type {
  FDR,
  FDRCreatePayload,
  FDRListResponse,
  FDRUpdatePayload,
  FDRValidationRequest,
  FDRValidationResponse,
} from '../types';

export const fdrsApi = {
  list: async (params?: {
    page?: number;
    page_size?: number;
    status?: string;
    institution_id?: string;
    bank_name?: string;
  }): Promise<FDRListResponse> => {
    return apiClient.get<FDRListResponse>('/fdrs', params);
  },

  getById: async (id: string): Promise<FDR> => {
    return apiClient.get<FDR>(`/fdrs/${id}`);
  },

  create: async (payload: FDRCreatePayload): Promise<FDR> => {
    return apiClient.post<FDR>('/fdrs', payload);
  },

  update: async (id: string, payload: FDRUpdatePayload): Promise<FDR> => {
    return apiClient.put<FDR>(`/fdrs/${id}`, payload);
  },

  submit: async (id: string): Promise<FDR> => {
    return apiClient.post<FDR>(`/fdrs/${id}/submit`);
  },

  validate: async (payload: FDRValidationRequest): Promise<FDRValidationResponse> => {
    return apiClient.post<FDRValidationResponse>('/fdrs/validate', payload);
  },
};
