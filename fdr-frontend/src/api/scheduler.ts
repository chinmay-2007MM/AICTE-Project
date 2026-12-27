import { apiClient } from './client';
import type {
  SchedulerStatus,
  SchedulerJob,
  JobHistoryListResponse,
  RunJobResponse,
  MaturityOverviewResponse,
  FDRReminderHistoryResponse,
  TriggerInstituteNotificationResponse,
} from '../types';

export const schedulerApi = {
  getStatus: async (): Promise<SchedulerStatus> => {
    return apiClient.get<SchedulerStatus>('/scheduler/status');
  },

  getJobs: async (): Promise<SchedulerJob[]> => {
    return apiClient.get<SchedulerJob[]>('/scheduler/jobs');
  },

  getHistory: async (params?: {
    jobId?: string;
    status?: string;
    page?: number;
    pageSize?: number;
  }): Promise<JobHistoryListResponse> => {
    const query = new URLSearchParams();
    if (params?.jobId) query.append('job_id', params.jobId);
    if (params?.status) query.append('status', params.status);
    if (params?.page) query.append('page', params.page.toString());
    if (params?.pageSize) query.append('page_size', params.pageSize.toString());
    const qs = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get<JobHistoryListResponse>(`/scheduler/jobs/history${qs}`);
  },

  runJob: async (jobId: string): Promise<RunJobResponse> => {
    return apiClient.post<RunJobResponse>(`/scheduler/jobs/${encodeURIComponent(jobId)}/run`);
  },

  getMaturities: async (params?: {
    category?: string;
    institutionId?: string;
    page?: number;
    pageSize?: number;
  }): Promise<MaturityOverviewResponse> => {
    const query = new URLSearchParams();
    if (params?.category) query.append('category', params.category);
    if (params?.institutionId) query.append('institution_id', params.institutionId);
    if (params?.page) query.append('page', params.page.toString());
    if (params?.pageSize) query.append('page_size', params.pageSize.toString());
    const qs = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get<MaturityOverviewResponse>(`/maturities${qs}`);
  },

  getFDRReminders: async (fdrId: string): Promise<FDRReminderHistoryResponse> => {
    return apiClient.get<FDRReminderHistoryResponse>(`/fdrs/${fdrId}/reminders`);
  },

  notifyInstitute: async (
    fdrId: string,
    payload?: { event_type?: string; custom_note?: string }
  ): Promise<TriggerInstituteNotificationResponse> => {
    return apiClient.post<TriggerInstituteNotificationResponse>(
      `/scheduler/notify-institute/${encodeURIComponent(fdrId)}`,
      payload || { event_type: 'OFFICIAL_INSTITUTE_ALERT' }
    );
  },
};

