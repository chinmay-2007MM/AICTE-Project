import { apiClient } from './client';
import type {
  GmailStatusResponse,
  ManualTestEmailRequest,
  ManualTestEmailResponse,
  NotificationBatchSummary,
  NotificationProviderStatusResponse,
  NotificationResponse,
  TriggerInstituteNotificationResponse,
} from '../types';

export const notificationsApi = {
  list: async (params?: {
    channel?: string;
    status_filter?: string;
    fdr_id?: string;
    skip?: number;
    limit?: number;
  }): Promise<NotificationResponse[]> => {
    return apiClient.get<NotificationResponse[]>('/notifications', params);
  },

  getById: async (id: string): Promise<NotificationResponse> => {
    return apiClient.get<NotificationResponse>(`/notifications/${id}`);
  },

  retry: async (id: string): Promise<NotificationResponse> => {
    return apiClient.post<NotificationResponse>(`/notifications/${id}/retry`);
  },

  processBatch: async (limit = 25): Promise<NotificationBatchSummary> => {
    return apiClient.post<NotificationBatchSummary>(`/notifications/process-batch?limit=${limit}`);
  },

  getProviderStatus: async (): Promise<NotificationProviderStatusResponse> => {
    return apiClient.get<NotificationProviderStatusResponse>('/notifications/provider-status');
  },

  getGmailStatus: async (): Promise<GmailStatusResponse> => {
    return apiClient.get<GmailStatusResponse>('/notifications/gmail-status');
  },

  sendTestEmail: async (payload: ManualTestEmailRequest): Promise<ManualTestEmailResponse> => {
    return apiClient.post<ManualTestEmailResponse>('/notifications/send-test', payload);
  },

  triggerInstitute: async (
    fdrId: string,
    payload?: { event_type?: string; custom_note?: string }
  ): Promise<TriggerInstituteNotificationResponse> => {
    return apiClient.post<TriggerInstituteNotificationResponse>(
      `/notifications/trigger-institute/${fdrId}`,
      payload || { event_type: 'MATURITY_AND_EVENT_ALERT' }
    );
  },
};
