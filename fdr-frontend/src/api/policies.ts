import { apiClient } from './client';

export type PolicyCategory =
  | 'FDR_SUBMISSION'
  | 'DOCUMENT_SCRUTINY'
  | 'BANK_VERIFICATION'
  | 'RELEASE_APPROVAL'
  | 'FINANCIAL_THRESHOLD';

export type PolicyStatus =
  | 'DRAFT'
  | 'VALIDATED'
  | 'SUBMITTED'
  | 'APPROVED'
  | 'ACTIVE'
  | 'SUPERSEDED'
  | 'RETIRED';

export interface RuleCondition {
  field: string;
  operator: 'EQUALS' | 'NOT_EQUALS' | 'GREATER_THAN' | 'GREATER_THAN_OR_EQUAL' | 'LESS_THAN' | 'LESS_THAN_OR_EQUAL' | 'IN' | 'NOT_IN' | 'CONTAINS';
  value: any;
}

export interface RuleItem {
  rule_id?: string;
  description?: string;
  action: 'ALLOW' | 'DENY' | 'REQUIRE_REVIEW';
  reason_code: string;
  message: string;
  logical_operator: 'AND' | 'OR';
  conditions: RuleCondition[];
}

export interface PolicyRulesDefinition {
  default_decision: 'ALLOW' | 'DENY';
  rules: RuleItem[];
}

export interface PolicyVersion {
  id: string;
  policy_id: string;
  version_number: number;
  status: PolicyStatus;
  rules: PolicyRulesDefinition;
  rego_code: string;
  change_summary?: string | null;
  created_by: string;
  creator_name?: string | null;
  approved_by?: string | null;
  approver_name?: string | null;
  activated_by?: string | null;
  activator_name?: string | null;
  rejection_reason?: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
  test_results?: any;
  created_at: string;
  updated_at: string;
}

export interface Policy {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  category: PolicyCategory;
  status: PolicyStatus;
  institution_id?: string | null;
  is_system: boolean;
  active_version_id?: string | null;
  active_version?: PolicyVersion | null;
  versions_count: number;
  created_at: string;
  updated_at: string;
}

export interface PolicyListResponse {
  items: Policy[];
  total: number;
  page: number;
  page_size: number;
}

export interface PolicyCreatePayload {
  code: string;
  name: string;
  category: PolicyCategory;
  description?: string;
  institution_id?: string | null;
  is_system?: boolean;
  rules: PolicyRulesDefinition;
  change_summary?: string;
  effective_from?: string;
  effective_to?: string;
}

export interface PolicyUpdatePayload {
  name?: string;
  description?: string;
  rules: PolicyRulesDefinition;
  change_summary?: string;
  effective_from?: string;
  effective_to?: string;
}

export interface PolicyTestPayload {
  version_id?: string;
  sample_input: Record<string, any>;
}

export interface PolicyEvaluationLog {
  id: string;
  policy_id?: string | null;
  version_number?: number | null;
  category: string;
  action: string;
  actor_id?: string | null;
  actor_name?: string | null;
  target_type: string;
  target_id?: string | null;
  decision: 'ALLOW' | 'DENY' | 'REQUIRE_REVIEW' | 'ERROR';
  reason_codes: string[];
  matched_rules?: any[];
  input_context?: Record<string, any>;
  output_details?: Record<string, any>;
  latency_ms: number;
  created_at: string;
}

export interface OPAHealthResponse {
  status: 'healthy' | 'unhealthy' | 'down' | 'unknown';
  server_url: string;
  latency_ms: number;
  policies_count: number;
  policies: string[];
  fail_closed: boolean;
  enabled: boolean;
}

export const policiesApi = {
  getHealth: async (): Promise<OPAHealthResponse> => {
    return apiClient.get<OPAHealthResponse>('/policies/health');
  },

  list: async (params?: {
    skip?: number;
    limit?: number;
    category?: string;
    status?: string;
    institution_id?: string;
    search?: string;
  }): Promise<PolicyListResponse> => {
    return apiClient.get<PolicyListResponse>('/policies', params);
  },

  getById: async (id: string): Promise<Policy> => {
    return apiClient.get<Policy>(`/policies/${id}`);
  },

  getVersions: async (id: string): Promise<PolicyVersion[]> => {
    return apiClient.get<PolicyVersion[]>(`/policies/${id}/versions`);
  },

  create: async (payload: PolicyCreatePayload): Promise<Policy> => {
    return apiClient.post<Policy>('/policies', payload);
  },

  update: async (id: string, payload: PolicyUpdatePayload): Promise<PolicyVersion> => {
    return apiClient.put<PolicyVersion>(`/policies/${id}`, payload);
  },

  testSandbox: async (id: string, payload: PolicyTestPayload): Promise<any> => {
    return apiClient.post<any>(`/policies/${id}/test`, payload);
  },

  submit: async (id: string, versionId: string): Promise<PolicyVersion> => {
    return apiClient.post<PolicyVersion>(`/policies/${id}/submit?version_id=${versionId}`);
  },

  review: async (id: string, versionId: string, approved: boolean, reason?: string): Promise<PolicyVersion> => {
    return apiClient.post<PolicyVersion>(`/policies/${id}/review?version_id=${versionId}`, {
      approved,
      reason,
    });
  },

  activate: async (id: string, versionId: string, reason?: string): Promise<Policy> => {
    return apiClient.post<Policy>(`/policies/${id}/activate`, {
      version_id: versionId,
      reason,
    });
  },

  rollback: async (id: string, targetVersionNumber: number, reason: string): Promise<Policy> => {
    return apiClient.post<Policy>(`/policies/${id}/rollback`, {
      target_version_number: targetVersionNumber,
      reason,
    });
  },

  retire: async (id: string, reason: string): Promise<Policy> => {
    return apiClient.post<Policy>(`/policies/${id}/retire`, {
      reason,
    });
  },

  getLogs: async (params?: {
    skip?: number;
    limit?: number;
    category?: string;
    decision?: string;
    target_id?: string;
  }): Promise<PolicyEvaluationLog[]> => {
    return apiClient.get<PolicyEvaluationLog[]>('/policies/evaluations/logs', params);
  },
};
