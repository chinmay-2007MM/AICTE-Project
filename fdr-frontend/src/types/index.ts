// Core Domain Types for AICTE FDRPravah (Derived directly from FastAPI Schemas)

export type UserRole =
  | 'SYSTEM_ADMIN'
  | 'VERIFICATION_OFFICER'
  | 'APPROVAL_OFFICER'
  | 'AUDITOR'
  | 'INSTITUTION_STAFF';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  institution_id?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_id: string;
  email: string;
  role: UserRole;
  institution_id?: string | null;
}

export interface Institution {
  id: string;
  institution_code: string;
  institution_name: string;
  address?: string | null;
  state?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  accounts_officer_email?: string | null;
  principal_email?: string | null;
  email_notification_enabled?: boolean;
  sms_notification_enabled?: boolean;
  contact_verification_status?: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type FDRStatus =
  | 'DRAFT'
  | 'SUBMITTED'
  | 'ACTIVE'
  | 'EXPIRING'
  | 'MATURED'
  | 'REPLACED'
  | 'RELEASED'
  | 'CLOSED';

export type DocumentReviewStatus =
  | 'NOT_REVIEWED'
  | 'IN_REVIEW'
  | 'NEEDS_CORRECTION'
  | 'REVIEWED';

export type SourceVerificationStatus =
  | 'NOT_CHECKED'
  | 'SIMULATED_MATCH'
  | 'SIMULATED_MISMATCH'
  | 'SOURCE_CONFIRMED'
  | 'SOURCE_UNAVAILABLE';

export interface FDR {
  id: string;
  reference_number: string;
  institution_id: string;
  bank_name: string;
  branch_name?: string | null;
  branch_code?: string | null;
  ifsc_code?: string | null;
  fdr_number: string;
  principal_amount: number | string;
  currency: string;
  issue_date: string;
  maturity_date: string;
  interest_rate?: number | string | null;
  beneficiary_name: string;
  joint_holder_name?: string | null;
  status: FDRStatus;
  review_status: DocumentReviewStatus;
  source_verification_status: SourceVerificationStatus;
  predecessor_fdr_id?: string | null;
  successor_fdr_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FDRListResponse {
  items: FDR[];
  total: number;
  page: number;
  page_size: number;
}

export interface FDRCreatePayload {
  reference_number: string;
  institution_id: string;
  bank_name: string;
  branch_name?: string;
  branch_code?: string;
  ifsc_code?: string;
  fdr_number: string;
  principal_amount: number;
  currency?: string;
  issue_date: string;
  maturity_date: string;
  interest_rate?: number;
  beneficiary_name?: string;
  joint_holder_name?: string;
}

export interface FDRUpdatePayload {
  branch_name?: string;
  branch_code?: string;
  ifsc_code?: string;
  interest_rate?: number;
  joint_holder_name?: string;
}

export interface FDRValidationRequest {
  reference_number: string;
  bank_name: string;
  amount: number;
  issue_date: string;
  maturity_date: string;
  institution_id: string;
  document_ids?: string[];
}

export interface FDRValidationResponse {
  outcome: 'VALID' | 'INVALID' | 'NEEDS_REVIEW';
  errors: string[];
  warnings: string[];
  checks: Array<Record<string, unknown>>;
}

export interface DocumentRecord {
  id: string;
  fdr_id: string;
  uploaded_by?: string | null;
  document_name: string;
  document_type: string;
  mime_type?: string | null;
  file_size_bytes?: number | null;
  checksum_sha256?: string | null;
  hash_algorithm?: string;
  integrity_status?: 'VERIFIED' | 'MISMATCH' | 'UNVERIFIED' | 'FILE_UNAVAILABLE';
  last_verified_at?: string | null;
  integrity_remarks?: string | null;
  is_verified: boolean;
  review_status: DocumentReviewStatus;
  created_at: string;
  updated_at: string;
}

export interface DocumentIntegrityResponse {
  document_id: string;
  fdr_id: string;
  document_name: string;
  status: 'VERIFIED' | 'MISMATCH' | 'UNVERIFIED' | 'FILE_UNAVAILABLE';
  hash_algorithm: string;
  expected_hash?: string | null;
  computed_hash?: string | null;
  is_valid: boolean;
  file_size_bytes?: number | null;
  verified_at: string;
  remarks?: string | null;
}

export interface ExtractionMetadata {
  extraction_status?: string;
  calibrated_score?: number;
  page_count?: number;
  provenance_summary?: string;
  field_confidence?: Record<string, string | number>;
  evidence?: Record<string, string>;
  descriptors?: Record<string, {
    field_name: string;
    raw_value: unknown;
    normalized_value: unknown;
    confidence: number;
    evidence_text?: string;
    page_number?: number;
    status?: 'extracted' | 'missing' | 'ambiguous' | 'needs_review';
    review_required?: boolean;
  }>;
  diagnostics?: Record<string, unknown>;
}

export interface ExtractionResponse {
  id: string;
  document_id: string;
  engine: string;
  extracted_fields?: {
    fdr_number?: string;
    bank_name?: string;
    branch_name?: string;
    branch_code?: string;
    ifsc_code?: string;
    principal_amount?: number | string;
    currency?: string;
    issue_date?: string;
    maturity_date?: string;
    interest_rate?: number | string;
    beneficiary_name?: string;
    joint_holder_name?: string;
    joint_with_aicte?: boolean;
    lien_marked?: boolean;
    full_text?: string;
    page_texts?: Array<{ page_no: number; text: string }>;
    tables?: Array<{ markdown?: string }>;
    _metadata?: ExtractionMetadata;
    [key: string]: unknown;
  } | null;
  confidence?: number | null;
  provenance_text?: string | null;
  created_at: string;
}

export interface FieldComparison {
  field: string;
  submitted_value: unknown;
  bank_value: unknown;
  status: 'MATCH' | 'MISMATCH' | 'UNSUPPORTED';
  message?: string;
}

export interface VerificationScenario {
  scenario_id: string;
  name: string;
  description: string;
  expected_status_code: number;
  expected_outcome: string;
  prefer_header: string;
}

export interface VerificationResponse {
  request_id: string;
  mode: string;
  provider?: string | null;
  banner?: string | null;
  result: string;
  fdr_id: string;
  checked_at: string;
  is_confirmed: boolean;
  status_code: number;
  error_code?: string | null;
  cbs_reference_id?: string | null;
  field_comparisons?: FieldComparison[];
  discrepancy_fields?: string[];
  unsupported_fields?: string[];
  opa_decision?: string | null;
  opa_reason_codes?: string[];
  summary: Record<string, unknown>;
}

export interface ProviderStatusResponse {
  provider_type: string;
  mode: string;
  status: string;
  is_live: boolean;
  supported_banks: string[];
  sandbox_available: boolean;
  prism_service?: {
    status: string;
    mock_url: string;
    spec_file: string;
    mode?: string;
    details?: Record<string, unknown>;
  } | null;
  integration_prerequisites: string[];
  details: Record<string, unknown>;
}

export type DiscrepancySeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type DiscrepancyStatus = 'OPEN' | 'RESOLVED' | 'WAIVED';

export interface DiscrepancyResponse {
  id: string;
  fdr_id: string;
  field_name: string;
  submitted_value: string;
  extracted_value: string;
  severity: DiscrepancySeverity;
  status: DiscrepancyStatus;
  resolution_note?: string | null;
  resolved_by?: string | null;
  resolved_at?: string | null;
  created_at: string;
}

export interface DiscrepancyResolveRequest {
  action: 'RESOLVE' | 'WAIVE';
  resolution_note: string;
}

export type ReleaseRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'RETURNED' | 'CANCELLED';

export interface ReleaseRequestResponse {
  id: string;
  fdr_id: string;
  requested_by: string;
  reason: string;
  status: ReleaseRequestStatus;
  reviewer_id?: string | null;
  review_notes?: string | null;
  decision_reason?: string | null;
  decision_at?: string | null;
  policy_check_results?: Record<string, unknown> | null;
  discharge_evidence?: string | null;
  created_at: string;
  updated_at: string;
}

export interface RenewalResponse {
  id: string;
  prior_fdr_id: string;
  successor_fdr_id: string;
  reason: string;
  created_by: string;
  created_at: string;
}

export interface AlertResponse {
  id: string;
  fdr_id: string;
  alert_type: string;
  due_date: string;
  threshold_days: number;
  status: string;
  created_at: string;
  sent_at?: string | null;
}

export interface AlertRunSummary {
  reference_date: string;
  scanned_instruments_count: number;
  new_alerts_created_count: number;
  status_transitions_count: number;
  created_alert_types: string[];
}

export interface NotificationResponse {
  id: string;
  fdr_id?: string | null;
  institution_id?: string | null;
  recipient: string;
  channel: 'EMAIL' | 'SMS';
  event_type: string;
  subject: string;
  body: string;
  html_body?: string | null;
  sender_email?: string | null;
  template_id?: string | null;
  template_version?: string | null;
  status: 'QUEUED' | 'PENDING' | 'DELIVERED' | 'FAILED' | 'SIMULATED' | 'ACCEPTED_BY_GMAIL';
  attempt_count: number;
  max_attempts: number;
  idempotency_key: string;
  provider_type: string;
  provider_reference?: string | null;
  error_code?: string | null;
  error_message?: string | null;
  sanitized_response?: Record<string, unknown> | null;
  next_retry_at?: string | null;
  sent_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ManualTestEmailRequest {
  institution_id?: string | null;
  template_id: string;
  target_contact: string;
  custom_recipient?: string | null;
  custom_note?: string | null;
  app_password?: string | null;
}

export interface ManualTestEmailResponse {
  notification_id: string;
  recipient: string;
  sender_email: string;
  status: string;
  provider_type: string;
  provider_reference?: string | null;
  template_id: string;
  subject: string;
  sent_at?: string | null;
  error_code?: string | null;
  error_message?: string | null;
  sanitized_response?: Record<string, unknown> | null;
  message: string;
}

export interface GmailStatusResponse {
  status: string;
  provider: string;
  mode: string;
  configured: boolean;
  token_exists: boolean;
  token_path: string;
  sender_email: string;
  demo_mode: boolean;
  allowlist?: string[];
  allowlist_count?: number;
  scopes?: string[];
  token_expired?: boolean;
  message: string;
  error?: string;
}

export interface NotificationBatchSummary {
  scanned_count: number;
  delivered_count: number;
  simulated_count: number;
  retried_count: number;
  failed_count: number;
}

export interface NotificationProviderStatusResponse {
  email_provider: Record<string, unknown>;
  sms_provider: Record<string, unknown>;
  settings: Record<string, unknown>;
}

export interface InventoryReportResponse {
  total_instruments: number;
  total_principal_inr: string;
  currency: string;
  distribution: Record<string, unknown>;
  generated_at: string;
}

export interface MaturityQueueItem {
  id: string;
  reference_number: string;
  fdr_number: string;
  bank_name: string;
  principal_amount: string;
  maturity_date: string;
  days_remaining: number;
  status: string;
}

export interface MaturityReportResponse {
  reference_date: string;
  overdue_count: number;
  upcoming_count: number;
  overdue_instruments: MaturityQueueItem[];
  upcoming_instruments: MaturityQueueItem[];
}

export interface AuditEventResponse {
  id: string;
  actor_id?: string | null;
  actor_email?: string | null;
  action: string;
  target_type: string;
  target_id: string;
  client_ip?: string | null;
  user_agent?: string | null;
  event_metadata?: Record<string, unknown> | null;
  previous_state?: Record<string, unknown> | null;
  new_state?: Record<string, unknown> | null;
  payload_hash?: string | null;
  previous_hash?: string | null;
  event_hash?: string | null;
  created_at: string;
}

export interface AuditVerificationResponse {
  is_valid: boolean;
  total_events: number;
  chain_status: string;
  latest_hash?: string | null;
  tampered_event_id?: string | null;
  tampered_event_index?: number | null;
  action?: string | null;
  error?: string | null;
  message?: string | null;
}

// ============================================================================
// Scheduler & Automation Types
// ============================================================================

export interface SchedulerStatus {
  running: boolean;
  state: string;
  timezone: string;
  active_jobs_count: number;
  worker_pid: number;
  started_at?: string | null;
  scheduler_type: string;
}

export interface SchedulerJob {
  job_id: string;
  name: string;
  trigger: string;
  next_run_time?: string | null;
  last_status?: string | null;
  last_run_time?: string | null;
  last_duration_ms?: number | null;
}

export interface JobExecutionRecord {
  id: string;
  job_id: string;
  job_name: string;
  status: 'RUNNING' | 'SUCCESS' | 'FAILED' | 'SKIPPED';
  started_at: string;
  finished_at?: string | null;
  duration_ms?: number | null;
  items_scanned: number;
  items_processed: number;
  error_message?: string | null;
  details?: Record<string, unknown> | null;
  triggered_by: string;
}

export interface JobHistoryListResponse {
  items: JobExecutionRecord[];
  total: number;
  page: number;
  page_size: number;
}

export interface RunJobResponse {
  job_id: string;
  job_name: string;
  status: string;
  duration_ms?: number | null;
  items_scanned: number;
  items_processed: number;
  details?: Record<string, unknown> | null;
  message: string;
}

export interface MaturitySummaryCounts {
  total_active: number;
  upcoming_90: number;
  upcoming_60: number;
  upcoming_30: number;
  upcoming_15: number;
  due_today: number;
  overdue: number;
}

export interface MaturityItem {
  id: string;
  reference_number: string;
  fdr_number: string;
  bank_name: string;
  principal_amount: number;
  currency: string;
  issue_date: string;
  maturity_date: string;
  days_to_maturity: number;
  status: string;
  category: string;
  institution_id: string;
  institution_name?: string | null;
  institution_code?: string | null;
  official_email?: string | null;
  official_phone?: string | null;
  email_status?: string | null;
  sms_status?: string | null;
}

export interface TriggerInstituteNotificationResponse {
  fdr_id: string;
  reference_number: string;
  fdr_number: string;
  institution_id: string;
  institution_name: string;
  institution_code: string;
  official_email: string;
  official_phone: string;
  email_notification: {
    id: string;
    channel: string;
    recipient: string;
    status: string;
    sent_at?: string | null;
  };
  sms_notification: {
    id: string;
    channel: string;
    recipient: string;
    status: string;
    sent_at?: string | null;
  };
  message: string;
}

export interface MaturityOverviewResponse {
  summary: MaturitySummaryCounts;
  items: MaturityItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface FDRReminderHistoryResponse {
  fdr_id: string;
  fdr_number: string;
  reference_number: string;
  maturity_date: string;
  days_to_maturity: number;
  alerts: Array<{
    id: string;
    alert_type: string;
    status: string;
    due_date: string;
    threshold_days: number;
    created_at: string;
  }>;
  notifications: Array<{
    id: string;
    channel: string;
    recipient: string;
    event_type: string;
    subject: string;
    status: string;
    attempt_count: number;
    sent_at?: string | null;
    created_at: string;
  }>;
}
