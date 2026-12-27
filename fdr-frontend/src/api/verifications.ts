import { apiClient } from './client';
import type {
  DiscrepancyResolveRequest,
  DiscrepancyResponse,
  ProviderStatusResponse,
  VerificationResponse,
  VerificationScenario,
} from '../types';

export interface VerificationContractMetadata {
  spec_file: string;
  format: string;
  title: string;
  version: string;
  exists_on_disk: boolean;
  mock_engine: string;
  mock_server_url: string;
  endpoints: Array<{ path: string; method: string; summary: string }>;
}

export interface VerificationCheckRecord {
  id: string;
  fdr_id: string;
  provider: string;
  mode: string;
  request_id: string;
  result: string;
  summary: Record<string, unknown>;
  checked_at: string;
}

export const verificationsApi = {
  execute: async (
    fdrId: string,
    payload?: { provider_override?: string; scenario?: string }
  ): Promise<VerificationResponse> => {
    return apiClient.post<VerificationResponse>(`/fdrs/${fdrId}/verify`, payload || {});
  },

  simulate: async (fdrId: string, scenario = 'MATCH'): Promise<VerificationResponse> => {
    return apiClient.post<VerificationResponse>(`/fdrs/${fdrId}/verify/simulate`, { scenario });
  },

  getProviderStatus: async (): Promise<ProviderStatusResponse> => {
    return apiClient.get<ProviderStatusResponse>('/verifications/provider-status');
  },

  getScenarios: async (): Promise<VerificationScenario[]> => {
    return apiClient.get<VerificationScenario[]>('/verifications/scenarios');
  },

  getContract: async (): Promise<VerificationContractMetadata> => {
    return apiClient.get<VerificationContractMetadata>('/verifications/contract');
  },

  listChecksForFDR: async (fdrId: string): Promise<VerificationCheckRecord[]> => {
    return apiClient.get<VerificationCheckRecord[]>(`/fdrs/${fdrId}/verifications`);
  },

  listDiscrepanciesForFDR: async (fdrId: string): Promise<DiscrepancyResponse[]> => {
    return apiClient.get<DiscrepancyResponse[]>(`/fdrs/${fdrId}/discrepancies`);
  },

  resolveDiscrepancy: async (
    discrepancyId: string,
    payload: DiscrepancyResolveRequest
  ): Promise<DiscrepancyResponse> => {
    return apiClient.post<DiscrepancyResponse>(`/discrepancies/${discrepancyId}/resolve`, payload);
  },
};
