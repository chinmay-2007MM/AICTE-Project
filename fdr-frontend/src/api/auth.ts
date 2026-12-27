import { apiClient } from './client';
import type { TokenResponse, User } from '../types';

export const authApi = {
  login: async (email: string, password: string): Promise<TokenResponse> => {
    return apiClient.post<TokenResponse>('/auth/login', { email, password });
  },

  getMe: async (): Promise<User> => {
    return apiClient.get<User>('/auth/me');
  },

  registerUser: async (payload: {
    email: string;
    password: string;
    full_name: string;
    role: string;
    institution_id?: string;
  }): Promise<User> => {
    return apiClient.post<User>('/auth/register', payload);
  },
};
