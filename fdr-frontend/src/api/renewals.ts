import { apiClient } from './client';
import type { RenewalResponse } from '../types';

export interface LineageChainNode {
  id: string;
  reference_number: string;
  fdr_number: string;
  bank_name: string;
  principal_amount: string | number;
  issue_date: string;
  maturity_date: string;
  status: string;
  is_current: boolean;
}

export interface RenewalLineageResponse {
  current_fdr_id: string;
  chain: LineageChainNode[];
}

export const renewalsApi = {
  linkRenewal: async (
    priorFdrId: string,
    successorFdrId: string,
    reason: string
  ): Promise<RenewalResponse> => {
    return apiClient.post<RenewalResponse>(`/fdrs/${priorFdrId}/renew`, {
      successor_fdr_id: successorFdrId,
      reason,
    });
  },

  getLineage: async (fdrId: string): Promise<RenewalLineageResponse> => {
    return apiClient.get<RenewalLineageResponse>(`/fdrs/${fdrId}/lineage`);
  },
};
