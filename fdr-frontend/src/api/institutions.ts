import { apiClient } from './client';
import type { Institution } from '../types';

export const institutionsApi = {
  list: async (params?: { skip?: number; limit?: number; is_active?: boolean; search?: string }): Promise<Institution[]> => {
    return apiClient.get<Institution[]>('/institutions', params);
  },

  getById: async (id: string): Promise<Institution> => {
    return apiClient.get<Institution>(`/institutions/${id}`);
  },

  create: async (payload: {
    institution_code: string;
    institution_name: string;
    address?: string;
    state?: string;
    contact_email?: string;
    contact_phone?: string;
    accounts_officer_email?: string;
    principal_email?: string;
    email_notification_enabled?: boolean;
    sms_notification_enabled?: boolean;
    contact_verification_status?: string;
    is_active?: boolean;
  }): Promise<Institution> => {
    return apiClient.post<Institution>('/institutions', payload);
  },

  update: async (
    id: string,
    payload: {
      institution_name?: string | null;
      address?: string | null;
      state?: string | null;
      contact_email?: string | null;
      contact_phone?: string | null;
      accounts_officer_email?: string | null;
      principal_email?: string | null;
      email_notification_enabled?: boolean;
      sms_notification_enabled?: boolean;
      contact_verification_status?: string;
      is_active?: boolean;
    }
  ): Promise<Institution> => {
    return apiClient.patch<Institution>(`/institutions/${id}`, payload);
  },
};
