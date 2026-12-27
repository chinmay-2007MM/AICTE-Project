import { apiClient } from './client';
import type { ReleaseRequestResponse } from '../types';

export const releasesApi = {
  submit: async (fdrId: string, reason: string): Promise<ReleaseRequestResponse> => {
    return apiClient.post<ReleaseRequestResponse>(`/fdrs/${fdrId}/release-requests`, { reason });
  },

  list: async (params?: { skip?: number; limit?: number; status?: string }): Promise<ReleaseRequestResponse[]> => {
    return apiClient.get<ReleaseRequestResponse[]>('/release-requests', params);
  },

  getById: async (requestId: string): Promise<ReleaseRequestResponse> => {
    return apiClient.get<ReleaseRequestResponse>(`/release-requests/${requestId}`);
  },

  moveToReview: async (requestId: string): Promise<ReleaseRequestResponse> => {
    return apiClient.post<ReleaseRequestResponse>(`/release-requests/${requestId}/review`);
  },

  decide: async (
    requestId: string,
    decision: 'APPROVED' | 'REJECTED' | 'RETURNED',
    reasonText: string
  ): Promise<ReleaseRequestResponse> => {
    return apiClient.post<ReleaseRequestResponse>(`/release-requests/${requestId}/decision`, {
      decision,
      reason_text: reasonText,
    });
  },

  complete: async (requestId: string, dischargeEvidence: string): Promise<ReleaseRequestResponse> => {
    return apiClient.post<ReleaseRequestResponse>(`/release-requests/${requestId}/complete`, {
      discharge_evidence: dischargeEvidence,
    });
  },
};
