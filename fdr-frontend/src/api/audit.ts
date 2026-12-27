import { apiClient } from './client';
import type { AuditEventResponse, AuditVerificationResponse } from '../types';

export const auditApi = {
  list: async (params?: {
    skip?: number;
    limit?: number;
    action?: string;
    target_type?: string;
    target_id?: string;
  }): Promise<AuditEventResponse[]> => {
    return apiClient.get<AuditEventResponse[]>('/audit-events', params);
  },

  verifyChain: async (): Promise<AuditVerificationResponse> => {
    return apiClient.post<AuditVerificationResponse>('/audit-events/verify-chain');
  },
};
