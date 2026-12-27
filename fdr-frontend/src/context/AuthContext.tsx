import React, { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { authApi } from '../api/auth';
import type { User, UserRole } from '../types';

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  isStaff: boolean;
  isVerifier: boolean;
  isApprover: boolean;
  isAdmin: boolean;
  isAuditor: boolean;
  canVerify: boolean;
  canApprove: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('fdr_token'));
  const [user, setUser] = useState<User | null>(() => {
    const cached = localStorage.getItem('fdr_user');
    return cached ? JSON.parse(cached) : null;
  });
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const refreshUser = async () => {
    try {
      const profile = await authApi.getMe();
      setUser(profile);
      localStorage.setItem('fdr_user', JSON.stringify(profile));
    } catch {
      logout();
    }
  };

  useEffect(() => {
    const initAuth = async () => {
      const storedToken = localStorage.getItem('fdr_token');
      if (storedToken) {
        try {
          const profile = await authApi.getMe();
          setUser(profile);
          localStorage.setItem('fdr_user', JSON.stringify(profile));
        } catch {
          localStorage.removeItem('fdr_token');
          localStorage.removeItem('fdr_user');
          setToken(null);
          setUser(null);
        }
      }
      setIsLoading(false);
    };

    initAuth();

    // Listen for unauthorized events emitted by apiClient
    const handleUnauthorized = () => {
      setToken(null);
      setUser(null);
    };

    window.addEventListener('fdr_auth_unauthorized', handleUnauthorized);
    return () => {
      window.removeEventListener('fdr_auth_unauthorized', handleUnauthorized);
    };
  }, []);

  const login = async (email: string, password: string) => {
    setIsLoading(true);
    try {
      const response = await authApi.login(email, password);
      localStorage.setItem('fdr_token', response.access_token);
      setToken(response.access_token);

      const profile = await authApi.getMe();
      setUser(profile);
      localStorage.setItem('fdr_user', JSON.stringify(profile));
    } finally {
      setIsLoading(false);
    }
  };

  const logout = () => {
    localStorage.removeItem('fdr_token');
    localStorage.removeItem('fdr_user');
    setToken(null);
    setUser(null);
  };

  const role: UserRole | undefined = user?.role;
  const isStaff = role === 'INSTITUTION_STAFF';
  const isVerifier = role === 'VERIFICATION_OFFICER';
  const isApprover = role === 'APPROVAL_OFFICER';
  const isAdmin = role === 'SYSTEM_ADMIN';
  const isAuditor = role === 'AUDITOR';

  const canVerify = isVerifier || isApprover || isAdmin;
  const canApprove = isApprover || isAdmin;

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        login,
        logout,
        refreshUser,
        isStaff,
        isVerifier,
        isApprover,
        isAdmin,
        isAuditor,
        canVerify,
        canApprove,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
