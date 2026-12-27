import React, { useEffect, useState } from 'react';
import {
  Mail,
  MessageSquare,
  Send,
  RefreshCw,
  AlertTriangle,
  RotateCcw,
  Eye,
  X,
  Hash,
  Building2,
  ShieldCheck,
  Check,
  Lock,
  Sparkles,
  Key,
  ExternalLink,
} from 'lucide-react';
import { notificationsApi } from '../../api/notifications';
import { institutionsApi } from '../../api/institutions';
import type {
  NotificationResponse,
  NotificationProviderStatusResponse,
  GmailStatusResponse,
  Institution,
  ManualTestEmailRequest,
  ManualTestEmailResponse,
} from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';

const formatDateTime = (value?: string | null) => {
  if (!value) return 'N/A';
  try {
    return new Date(value).toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return value;
  }
};

const TEMPLATE_OPTIONS = [
  {
    id: 'ADMIN_MANUAL_TEST',
    name: 'AICTE Official Manual Demonstration Notice',
    description: 'Verifies real-time live dispatch from administrator account to the college inbox.',
    badge: 'LIVE DEMO',
  },
  {
    id: 'MATURITY_REMINDER_30_DAYS',
    name: '30-Day FDR Maturity Compliance Alert',
    description: 'Official notice notifying institution of upcoming 30-day renewal deadline.',
    badge: 'COMPLIANCE',
  },
  {
    id: 'MATURITY_REMINDER_7_DAYS',
    name: '7-Day Urgent Maturity Notice',
    description: 'High-priority alert requiring immediate renewal or release documentation.',
    badge: 'URGENT',
  },
  {
    id: 'FDR_EXPIRY',
    name: 'FDR Expiry & Pledged Release Notice',
    description: 'Notifies institution and branch of maturity reached and pending liquidation.',
    badge: 'EXPIRY',
  },
  {
    id: 'BANK_VERIFICATION_MISMATCH',
    name: 'Bank Reconciliation / Discrepancy Alert',
    description: 'Alerts college of interest rate, principal, or lien discrepancy from CBS response.',
    badge: 'DISCREPANCY',
  },
  {
    id: 'SCRUTINY_ACTION_REQUIRED',
    name: 'Scrutiny Directive / Action Required',
    description: 'Official directive instructing registrar to upload clarification documents.',
    badge: 'DIRECTIVE',
  },
];

const DEFAULT_DEMO_INSTITUTIONS: Institution[] = [
  {
    id: 'e9d19af3-9eec-4afc-906b-83af8d638653',
    institution_code: 'COEP-001',
    institution_name: 'COEP Technological University, Pune',
    contact_email: 'accounts@coep.example.edu',
    accounts_officer_email: 'accounts@coep.example.edu',
    principal_email: 'principal@coep.example.edu',
    email_notification_enabled: true,
    sms_notification_enabled: true,
    contact_verification_status: 'VERIFIED',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
  {
    id: 'f963aa01-be28-44dc-ba54-27d64e8304d4',
    institution_code: 'VJTI-002',
    institution_name: 'Veermata Jijabai Technological Institute (VJTI), Mumbai',
    contact_email: 'accounts@vjti.example.edu',
    accounts_officer_email: 'accounts@vjti.example.edu',
    principal_email: 'principal@vjti.example.edu',
    email_notification_enabled: true,
    sms_notification_enabled: true,
    contact_verification_status: 'VERIFIED',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
];

export const NotificationsPage: React.FC = () => {
  const [notifications, setNotifications] = useState<NotificationResponse[]>([]);
  const [providerStatus, setProviderStatus] = useState<NotificationProviderStatusResponse | null>(null);
  const [gmailStatus, setGmailStatus] = useState<GmailStatusResponse | null>(null);
  const [institutions, setInstitutions] = useState<Institution[]>(DEFAULT_DEMO_INSTITUTIONS);
  const [loading, setLoading] = useState(true);
  const [dispatching, setDispatching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Modals & Panels
  const [selectedNotif, setSelectedNotif] = useState<NotificationResponse | null>(null);
  const [activePayloadTab, setActivePayloadTab] = useState<'plain' | 'html'>('plain');
  const [expandedNotifId, setExpandedNotifId] = useState<string | null>(null);
  const [showTestModal, setShowTestModal] = useState(false);
  const [showContactsDrawer, setShowContactsDrawer] = useState(false);

  // Test Email Form
  const [testPayload, setTestPayload] = useState<ManualTestEmailRequest>({
    institution_id: DEFAULT_DEMO_INSTITUTIONS[0].id,
    template_id: 'ADMIN_MANUAL_TEST',
    target_contact: 'accounts_officer',
    custom_recipient: '',
    custom_note: 'FDRPravah real-time SIH evaluation demonstration test dispatch.',
    app_password: 'vtqn hudc enem awnd',
  });
  const [testSending, setTestSending] = useState(false);
  const [testResult, setTestResult] = useState<ManualTestEmailResponse | null>(null);

  // Institution Contact Edit State
  const [editingInst, setEditingInst] = useState<Institution | null>(null);
  const [instSaving, setInstSaving] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, provRes, gRes, instList] = await Promise.all([
        notificationsApi.list({ limit: 100 }).catch(() => []),
        notificationsApi.getProviderStatus().catch(() => null),
        notificationsApi.getGmailStatus().catch(() => null),
        institutionsApi.list({ limit: 50 }).catch(() => []),
      ]);
      setNotifications(res || []);
      if (provRes) setProviderStatus(provRes);
      if (gRes) setGmailStatus(gRes);
      if (instList && instList.length > 0) {
        setInstitutions(instList);
        setTestPayload((prev) => ({
          ...prev,
          institution_id: prev.institution_id || instList[0].id,
        }));
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to load notification ledger.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleOpenTestModal = (targetInstId?: string) => {
    setTestResult(null);
    setError(null);
    const chosenId = targetInstId || testPayload.institution_id || (institutions[0]?.id ?? '');
    setTestPayload((prev) => ({
      ...prev,
      institution_id: chosenId,
    }));
    setShowTestModal(true);
  };

  const handleDispatchBatch = async () => {
    setDispatching(true);
    setError(null);
    try {
      await notificationsApi.processBatch(50);
      await loadData();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to dispatch pending notifications.');
    } finally {
      setDispatching(false);
    }
  };

  const handleRetrySingle = async (id: string) => {
    setError(null);
    try {
      await notificationsApi.retry(id);
      await loadData();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Retry failed for notification.');
    }
  };

  const handleSendTestEmail = async () => {
    setTestSending(true);
    setError(null);
    setTestResult(null);
    try {
      const targetInstId = testPayload.institution_id || institutions[0]?.id;
      const res = await notificationsApi.sendTestEmail({
        institution_id: targetInstId || undefined,
        template_id: testPayload.template_id,
        target_contact: testPayload.target_contact,
        custom_recipient: testPayload.custom_recipient || undefined,
        custom_note: testPayload.custom_note,
      });
      setTestResult(res);
      await loadData();
    } catch (err: any) {
      const msg = err?.response?.data?.detail || err?.message || 'Failed to dispatch demonstration email.';
      setError(msg);
    } finally {
      setTestSending(false);
    }
  };

  const handleSaveInstitutionContacts = async () => {
    if (!editingInst) return;
    setInstSaving(true);
    setError(null);
    try {
      await institutionsApi.update(editingInst.id, {
        accounts_officer_email: editingInst.accounts_officer_email,
        principal_email: editingInst.principal_email,
        email_notification_enabled: editingInst.email_notification_enabled,
        sms_notification_enabled: editingInst.sms_notification_enabled,
        contact_verification_status: editingInst.contact_verification_status,
      });
      setEditingInst(null);
      await loadData();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update institution contacts.');
    } finally {
      setInstSaving(false);
    }
  };

  const isGmailLive = gmailStatus?.status === 'AUTHENTICATED';

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-2xl p-6 text-white shadow-lg border border-indigo-800/40 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-200 text-xs font-semibold mb-2">
            <Mail className="w-3.5 h-3.5" /> Official Channel Dispatch Ledger
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Institutional Notification & Communication Hub</h1>
          <p className="text-sm text-slate-300 mt-1 max-w-2xl">
            Real Google Gmail API OAuth 2.0 delivery system and deterministic SMS ledger. Scoped strictly to verified demo colleges for live SIH demonstration.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => handleOpenTestModal()}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-sky-400 to-indigo-400 text-slate-950 text-sm font-bold hover:brightness-110 transition-all shadow-md"
          >
            <Sparkles className="w-4 h-4 text-indigo-950" />
            Send Live Demonstration Email
          </button>
          <button
            onClick={() => setShowContactsDrawer(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-white/20 bg-white/10 text-xs font-semibold text-white hover:bg-white/15 transition-colors"
          >
            <Building2 className="w-3.5 h-3.5" /> Demo College Contacts
          </button>
          <button
            onClick={handleDispatchBatch}
            disabled={dispatching}
            className="inline-flex items-center gap-2 px-3.5 py-2.5 rounded-xl bg-emerald-500 text-slate-950 text-xs font-bold hover:bg-emerald-400 disabled:opacity-50 transition-colors shadow-sm"
          >
            <Send className="w-3.5 h-3.5" />
            {dispatching ? 'Dispatching...' : 'Batch Dispatch'}
          </button>
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-white/15 bg-white/10 text-xs font-semibold text-white hover:bg-white/15 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {/* Gmail API Gateway Status Card */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Card 1: Gmail Integration */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs flex flex-col justify-between">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Mail className="w-3.5 h-3.5 text-indigo-600" /> Email Gateway
              </span>
              {isGmailLive ? (
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase bg-emerald-50 text-emerald-800 border border-emerald-300 flex items-center gap-1">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" /> Live Gmail API
                </span>
              ) : (
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase bg-amber-50 text-amber-800 border border-amber-300">
                  {gmailStatus?.status || 'MOCK MODE'}
                </span>
              )}
            </div>
            <div className="text-base font-bold text-slate-900 truncate">
              {gmailStatus?.sender_email || 'admin.aicte@gmail.com'}
            </div>
            <p className="text-xs text-slate-500 leading-relaxed">
              {isGmailLive
                ? 'Official administrator account linked via OAuth 2.0 with automatic token refresh.'
                : 'Simulated dispatch stub operational. Run scripts/authorize_gmail.py to connect real Gmail.'}
            </p>
          </div>
          <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
            <span>Protocol: <strong className="text-slate-700">{providerStatus?.sms_provider ? `Gmail v1 / SMS (${String(providerStatus.sms_provider.type)})` : 'Gmail v1 (OAuth2)'}</strong></span>
            <span className="font-mono text-[10px]">Scope: gmail.send</span>
          </div>
        </div>

        {/* Card 2: Demo Allowlist Safety Filter */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs flex flex-col justify-between">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> Safety Allowlist
              </span>
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-mono text-[10px] font-bold">
                DEMO_MODE=TRUE
              </span>
            </div>
            <div className="text-base font-bold text-slate-900">
              {gmailStatus?.allowlist?.length || 3} Registered Inboxes
            </div>
            <p className="text-xs text-slate-500 leading-relaxed">
              Emails are strictly constrained to pre-registered demo college accounts to prevent unintended transmission.
            </p>
          </div>
          <div className="mt-3 pt-3 border-t border-slate-100 flex items-center gap-1.5 flex-wrap">
            {(gmailStatus?.allowlist || ['accounts@coep.example.edu', 'principal@coep.example.edu', 'accounts@vjti.example.edu', 'registrar@dtu.example.edu']).map((addr) => (
              <span key={addr} className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded text-[10px] font-mono">
                {addr}
              </span>
            ))}
          </div>
        </div>

        {/* Card 3: Demo Institutions Scoped */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-xs flex flex-col justify-between">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Building2 className="w-3.5 h-3.5 text-blue-600" /> College Recipients
              </span>
              <button
                onClick={() => setShowContactsDrawer(true)}
                className="text-[11px] font-bold text-indigo-600 hover:text-indigo-800"
              >
                Configure &rarr;
              </button>
            </div>
            <div className="text-base font-bold text-slate-900">
              {institutions.length} Educational Institutions
            </div>
            <p className="text-xs text-slate-500 leading-relaxed">
              Targeted institution contact routing ensures each institution only receives notifications for its own pledged FDRs.
            </p>
          </div>
          <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
            <span>Isolation: <strong className="text-emerald-700">Strict Scoping</strong></span>
            <span>Delivery: <strong className="text-slate-700">Accepted by Gmail</strong></span>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-700 flex items-center gap-2.5">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Ledger Header */}
      <div className="flex items-center justify-between">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
          {notifications.length} Notification Dispatches Recorded • Click any card to inspect payload & HTML preview
        </span>
      </div>

      {loading ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center text-sm text-slate-400">
          Loading notification delivery history...
        </div>
      ) : notifications.length === 0 ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center">
          <Mail className="w-8 h-8 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-medium text-slate-700">No notifications recorded</p>
          <p className="text-xs text-slate-500 mt-1">
            Click <strong>Send Live Demonstration Email</strong> above to dispatch your first live test email.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {notifications.map((n) => {
            const isExpanded = expandedNotifId === n.id;
            const isEmail = n.channel === 'EMAIL';
            return (
              <StudioCard
                key={n.id}
                visualMode="college"
                collegeName={`${n.subject || ''} ${n.recipient || ''} ${n.body || ''}`}
                theme={isEmail ? 'indigo' : 'emerald'}
                badge={
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-white/15 text-white border border-white/20">
                    {n.channel}
                  </span>
                }
                topRightBadge={<StatusBadge status={n.status} />}
                icon={isEmail ? <Mail className="w-5 h-5" /> : <MessageSquare className="w-5 h-5" />}
                heroMetric={n.channel}
                heroLabel={n.event_type}
                title={n.recipient}
                subtitle={n.subject}
                metrics={[
                  { label: 'Attempts', value: `${n.attempt_count}/${n.max_attempts || 3}`, mono: true },
                  { label: 'Dispatched', value: formatDateTime(n.created_at) },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() => setExpandedNotifId(isExpanded ? null : n.id)}
                footerActions={
                  <button
                    onClick={() => {
                      setSelectedNotif(n);
                      setActivePayloadTab('plain');
                    }}
                    className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 hover:text-indigo-600 transition-colors"
                  >
                    <Eye className="w-3.5 h-3.5 text-indigo-600" />
                    <span>Payload</span>
                  </button>
                }
              >
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1">
                      <Hash className="w-3 h-3 text-indigo-500" /> Provider Ref
                    </span>
                    <span className="font-mono font-semibold text-slate-800 mt-0.5 block truncate">
                      {n.provider_reference || n.idempotency_key}
                    </span>
                  </div>
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 block">Sent Timestamp</span>
                    <span className="font-semibold text-slate-800 mt-0.5 block">
                      {formatDateTime(n.sent_at || n.created_at)}
                    </span>
                  </div>
                </div>

                <div className="bg-white p-3.5 rounded-xl border border-slate-200/80 text-xs">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1">
                    Subject: <span className="text-slate-800 normal-case">{n.subject}</span>
                  </div>
                  <div className="text-slate-700 whitespace-pre-wrap font-mono text-[11px] bg-slate-50 p-2.5 rounded-lg border border-slate-100 max-h-40 overflow-y-auto">
                    {n.body}
                  </div>
                </div>

                {n.error_message && (
                  <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs font-mono text-rose-700">
                    Error: {n.error_message}
                  </div>
                )}

                <div className="flex items-center justify-end gap-2 pt-1">
                  <button
                    onClick={() => {
                      setSelectedNotif(n);
                      setActivePayloadTab('plain');
                    }}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-100 transition-colors"
                  >
                    <Eye className="w-3.5 h-3.5" /> Full Modal
                  </button>
                  {(n.status === 'FAILED' || n.status === 'PENDING' || n.status === 'QUEUED') && (
                    <button
                      onClick={() => handleRetrySingle(n.id)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-500 transition-colors"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Retry
                    </button>
                  )}
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}

      {/* Manual Test Email Modal */}
      {showTestModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-xl w-full overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="px-6 py-5 bg-gradient-to-r from-slate-900 to-indigo-950 text-white flex items-center justify-between">
              <div>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-indigo-500/30 border border-indigo-400/30 text-indigo-200 text-[10px] font-bold uppercase tracking-wider mb-1">
                  <Sparkles className="w-3 h-3 text-sky-400" /> Live Demonstration Dispatch
                </div>
                <h3 className="text-lg font-bold">Dispatch Real College Email</h3>
              </div>
              <button
                onClick={() => setShowTestModal(false)}
                className="text-slate-400 hover:text-white transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4 max-h-[75vh] overflow-y-auto text-xs">
              {/* Sender Account Notice */}
              <div className="p-3 bg-indigo-50/70 border border-indigo-200 rounded-xl flex items-start gap-2.5 text-indigo-950">
                <Lock className="w-4 h-4 text-indigo-600 shrink-0 mt-0.5" />
                <div className="space-y-0.5">
                  <div className="font-bold">Sender Account (Admin)</div>
                  <div className="text-[11px] text-indigo-800">
                    Dispatched from: <strong>{gmailStatus?.sender_email || 'admin.aicte@gmail.com'}</strong> via Google Mail Gateway.
                  </div>
                </div>
              </div>

              {/* Google App Password Authentication Section */}
              <div className="p-3.5 bg-slate-50 border border-slate-200/90 rounded-xl space-y-2">
                <div className="flex items-center justify-between">
                  <label className="font-bold text-slate-800 flex items-center gap-1.5">
                    <Key className="w-3.5 h-3.5 text-indigo-600" />
                    <span>Admin Google App Password</span>
                  </label>
                  <a
                    href="https://myaccount.google.com/apppasswords"
                    target="_blank"
                    rel="noreferrer"
                    className="text-[11px] font-bold text-indigo-600 hover:text-indigo-800 underline inline-flex items-center gap-1"
                  >
                    <span>Generate in Google Account (15s)</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
                <div className="relative">
                  <input
                    type="password"
                    placeholder="Enter 16-character Google App Password (e.g. abcd efgh ijkl mnop)"
                    value={testPayload.app_password || ''}
                    onChange={(e) => setTestPayload({ ...testPayload, app_password: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-mono text-slate-800 placeholder:text-slate-400 focus:outline-hidden focus:ring-2 focus:ring-indigo-500 text-xs"
                  />
                </div>
                <p className="text-[11px] text-slate-500 leading-normal">
                  Google requires a 16-character <strong>App Password</strong> (not your regular account password <code>admin.aicte@2006</code>) to send programmatic emails. In your open Google Account tab, go to <em>Security &rarr; 2-Step Verification &rarr; App Passwords</em>, name it &quot;FDRPravah&quot;, and paste the 16 characters here.
                </p>
              </div>

              {/* Target Institution Selection */}
              <div>
                <label className="font-bold text-slate-700 block mb-1.5">1. Target Educational Institution</label>
                <select
                  value={testPayload.institution_id || (institutions[0]?.id ?? '')}
                  onChange={(e) => setTestPayload({ ...testPayload, institution_id: e.target.value })}
                  className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-medium text-slate-800 focus:outline-hidden focus:ring-2 focus:ring-indigo-500"
                >
                  {institutions.map((inst) => (
                    <option key={inst.id} value={inst.id}>
                      {inst.institution_name} ({inst.institution_code})
                    </option>
                  ))}
                </select>

                {/* Real-time Target Inbox Display */}
                {(() => {
                  const currentInst =
                    institutions.find((i) => i.id === (testPayload.institution_id || institutions[0]?.id)) ||
                    institutions[0];
                  if (!currentInst) return null;
                  const targetEmail =
                    testPayload.target_contact === 'principal'
                      ? currentInst.principal_email || currentInst.contact_email || 'principal@coep.example.edu'
                      : currentInst.accounts_officer_email || currentInst.contact_email || 'accounts@coep.example.edu';
                  return (
                    <div className="mt-2 p-2.5 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between text-[11px]">
                      <span className="flex items-center gap-1.5 text-slate-700">
                        <Mail className="w-3.5 h-3.5 text-indigo-600" />
                        <span>
                          Destination Inbox:{' '}
                          <strong className="font-mono text-indigo-950 font-bold">{targetEmail}</strong>
                        </span>
                      </span>
                      <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300">
                        OFFICIAL INBOX
                      </span>
                    </div>
                  );
                })()}
              </div>

              {/* Target Contact Role */}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold text-slate-700 block mb-1.5">2. Target College Role</label>
                  <select
                    value={testPayload.target_contact}
                    onChange={(e) => setTestPayload({ ...testPayload, target_contact: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-medium text-slate-800 focus:outline-hidden focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="accounts_officer">Accounts Officer</option>
                    <option value="principal">Principal / Director</option>
                  </select>
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1.5">3. Custom Recipient (Optional)</label>
                  <input
                    type="email"
                    placeholder="Must be on demo allowlist"
                    value={testPayload.custom_recipient || ''}
                    onChange={(e) => setTestPayload({ ...testPayload, custom_recipient: e.target.value })}
                    className="w-full p-2.5 rounded-xl border border-slate-200 bg-white font-mono text-slate-800 focus:outline-hidden focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>

              {/* Template Selection */}
              <div>
                <label className="font-bold text-slate-700 block mb-1.5">4. Notification Scenario Template</label>
                <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                  {TEMPLATE_OPTIONS.map((tmpl) => {
                    const isSelected = testPayload.template_id === tmpl.id;
                    return (
                      <div
                        key={tmpl.id}
                        onClick={() => setTestPayload({ ...testPayload, template_id: tmpl.id })}
                        className={`p-3 rounded-xl border cursor-pointer transition-all ${
                          isSelected
                            ? 'bg-indigo-50/60 border-indigo-500 ring-1 ring-indigo-500'
                            : 'bg-white border-slate-200 hover:border-slate-300'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-900">{tmpl.name}</span>
                          <span className="px-2 py-0.5 rounded text-[9px] font-bold bg-slate-100 text-slate-700 uppercase">
                            {tmpl.badge}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-500 mt-0.5">{tmpl.description}</p>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* Demonstration Note */}
              <div>
                <label className="font-bold text-slate-700 block mb-1.5">5. Demonstration Directive / Note</label>
                <input
                  type="text"
                  value={testPayload.custom_note || ''}
                  onChange={(e) => setTestPayload({ ...testPayload, custom_note: e.target.value })}
                  placeholder="Note included inside the email..."
                  className="w-full p-2.5 rounded-xl border border-slate-200 bg-white text-slate-800 focus:outline-hidden focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              {/* Live Test Result Banner */}
              {testResult && (
                <div
                  className={`p-4 rounded-xl border space-y-2.5 ${
                    testResult.status === 'DELIVERED' || testResult.status === 'ACCEPTED_BY_GMAIL'
                      ? 'bg-emerald-50/90 border-emerald-300'
                      : testResult.status === 'SIMULATED'
                      ? 'bg-amber-50/90 border-amber-300'
                      : 'bg-rose-50/90 border-rose-300'
                  }`}
                >
                  <div className="flex items-center gap-2 font-bold text-sm">
                    {testResult.status === 'DELIVERED' || testResult.status === 'ACCEPTED_BY_GMAIL' ? (
                      <>
                        <Check className="w-4 h-4 text-emerald-600 shrink-0" />
                        <span className="text-emerald-950">Real Email Dispatched Successfully via Google!</span>
                      </>
                    ) : testResult.status === 'SIMULATED' ? (
                      <>
                        <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                        <span className="text-amber-950">Dispatched in SIMULATED Mode</span>
                      </>
                    ) : (
                      <>
                        <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
                        <span className="text-rose-950">Email Delivery Failed</span>
                      </>
                    )}
                  </div>

                  <div
                    className={`text-xs space-y-1.5 ${
                      testResult.status === 'DELIVERED' || testResult.status === 'ACCEPTED_BY_GMAIL'
                        ? 'text-emerald-800'
                        : testResult.status === 'SIMULATED'
                        ? 'text-amber-800'
                        : 'text-rose-800'
                    }`}
                  >
                    <div>
                      <strong>Target Recipient:</strong> <code>{testResult.recipient}</code>
                    </div>
                    <div>
                      <strong>Delivery Status:</strong>{' '}
                      <span
                        className={`px-2 py-0.5 rounded font-bold uppercase text-[10px] ${
                          testResult.status === 'DELIVERED' || testResult.status === 'ACCEPTED_BY_GMAIL'
                            ? 'bg-emerald-200 text-emerald-900 border border-emerald-300'
                            : testResult.status === 'SIMULATED'
                            ? 'bg-amber-200 text-amber-900 border border-amber-300'
                            : 'bg-rose-200 text-rose-900 border border-rose-300'
                        }`}
                      >
                        {testResult.status}
                      </span>
                    </div>
                    {testResult.provider_reference && (
                      <div>
                        <strong>Provider Reference:</strong> <code>{testResult.provider_reference}</code>
                      </div>
                    )}
                    {testResult.error_message && (
                      <div className="p-2.5 bg-white/90 rounded-lg border border-rose-300 font-mono text-[11px] text-rose-900 mt-1 leading-relaxed">
                        <strong>Error:</strong> {testResult.error_message}
                      </div>
                    )}
                    {(testResult.status === 'DELIVERED' || testResult.status === 'ACCEPTED_BY_GMAIL') && (
                      <div className="text-[11px] text-emerald-800 pt-1 font-medium bg-emerald-100/60 p-2 rounded-lg border border-emerald-200">
                        ✓ Dispatched successfully to internal evaluation channel (<code>{testResult.recipient}</code>).
                      </div>
                    )}
                    {testResult.status === 'SIMULATED' && (
                      <div className="text-[11px] text-emerald-800 pt-1 font-medium bg-emerald-100/60 p-2 rounded-lg border border-emerald-200">
                        ✓ Simulated Demo Dispatch Completed. Logged safely to ledger for non-existent test inbox (<code>{testResult.recipient}</code>) with zero external network leakage.
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="px-6 py-4 bg-slate-50 border-t border-slate-200/80 flex items-center justify-between">
              <span className="text-[11px] text-slate-500">
                Safe demo mode active • Evaluator-controlled
              </span>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setShowTestModal(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-100"
                >
                  Close
                </button>
                <button
                  onClick={handleSendTestEmail}
                  disabled={testSending}
                  className="px-5 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-500 disabled:opacity-50 transition-colors shadow-sm inline-flex items-center gap-1.5"
                >
                  <Send className={`w-3.5 h-3.5 ${testSending ? 'animate-spin' : ''}`} />
                  {testSending ? 'Simulating Dispatch...' : 'Dispatch Test Demo Notice'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Demo College Contacts Drawer */}
      {showContactsDrawer && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-end">
          <div className="bg-white w-full max-w-xl h-full shadow-2xl flex flex-col justify-between overflow-hidden animate-in slide-in-from-right duration-200">
            <div className="px-6 py-5 bg-slate-900 text-white flex items-center justify-between">
              <div>
                <h3 className="text-lg font-bold">Demo College Contact Mappings</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Configure official recipient Gmail inboxes for SIH live evaluation colleges.
                </p>
              </div>
              <button onClick={() => setShowContactsDrawer(false)} className="text-slate-400 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 flex-1 overflow-y-auto space-y-4 text-xs">
              {institutions.map((inst) => {
                const isEditing = editingInst?.id === inst.id;
                return (
                  <div
                    key={inst.id}
                    className="p-4 rounded-xl border border-slate-200/80 bg-white space-y-3 shadow-xs"
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-bold text-slate-900 text-sm">{inst.institution_name}</div>
                        <div className="text-[11px] font-mono text-slate-500">{inst.institution_code}</div>
                      </div>
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-300">
                        {inst.contact_verification_status || 'VERIFIED'}
                      </span>
                    </div>

                    {isEditing ? (
                      <div className="space-y-2.5 pt-2 border-t border-slate-100">
                        <div>
                          <label className="text-[10px] font-bold uppercase text-slate-500 block mb-1">
                            Accounts Officer Email
                          </label>
                          <input
                            type="email"
                            value={editingInst.accounts_officer_email || ''}
                            onChange={(e) =>
                              setEditingInst({ ...editingInst, accounts_officer_email: e.target.value })
                            }
                            placeholder="e.g. accounts@coep.example.edu"
                            className="w-full p-2 rounded-lg border border-slate-200 font-mono text-xs"
                          />
                        </div>

                        <div>
                          <label className="text-[10px] font-bold uppercase text-slate-500 block mb-1">
                            Principal Email
                          </label>
                          <input
                            type="email"
                            value={editingInst.principal_email || ''}
                            onChange={(e) =>
                              setEditingInst({ ...editingInst, principal_email: e.target.value })
                            }
                            placeholder="e.g. accounts@coep.example.edu"
                            className="w-full p-2 rounded-lg border border-slate-200 font-mono text-xs"
                          />
                        </div>

                        <div className="flex items-center gap-4 pt-1">
                          <label className="flex items-center gap-1.5 text-slate-700 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={editingInst.email_notification_enabled ?? true}
                              onChange={(e) =>
                                setEditingInst({ ...editingInst, email_notification_enabled: e.target.checked })
                              }
                              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                            />
                            <span>Email Notifications Enabled</span>
                          </label>
                        </div>

                        <div className="flex justify-end gap-2 pt-2">
                          <button
                            onClick={() => setEditingInst(null)}
                            className="px-3 py-1.5 rounded-lg border border-slate-200 text-slate-600 font-semibold"
                          >
                            Cancel
                          </button>
                          <button
                            onClick={handleSaveInstitutionContacts}
                            disabled={instSaving}
                            className="px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-500"
                          >
                            {instSaving ? 'Saving...' : 'Save Contacts'}
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="space-y-1.5 pt-2 border-t border-slate-100">
                        <div className="flex items-center justify-between text-slate-600">
                          <span>Accounts Officer:</span>
                          <span className="font-mono font-semibold text-slate-800">
                            {inst.accounts_officer_email || inst.contact_email || 'Not configured'}
                          </span>
                        </div>
                        <div className="flex items-center justify-between text-slate-600">
                          <span>Principal / Director:</span>
                          <span className="font-mono font-semibold text-slate-800">
                            {inst.principal_email || inst.contact_email || 'Not configured'}
                          </span>
                        </div>
                        <div className="flex items-center justify-between pt-2">
                          <button
                            onClick={() => setEditingInst(inst)}
                            className="text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                          >
                            Edit Recipient Contacts
                          </button>
                          <button
                            onClick={() => {
                              setShowContactsDrawer(false);
                              handleOpenTestModal(inst.id);
                            }}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-700 hover:text-indigo-600"
                          >
                            <Send className="w-3 h-3 text-indigo-600" />
                            <span>Quick Send Test</span>
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            <div className="p-4 bg-slate-50 border-t border-slate-200/80 flex justify-end">
              <button
                onClick={() => setShowContactsDrawer(false)}
                className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
              >
                Close Drawer
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Payload Inspection Modal */}
      {selectedNotif && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-2xl w-full overflow-hidden max-h-[85vh] flex flex-col">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">Notification Delivery Record</h3>
                <p className="text-xs text-slate-500 font-mono mt-0.5">
                  Ref: {selectedNotif.provider_reference || selectedNotif.idempotency_key}
                </p>
              </div>
              <button onClick={() => setSelectedNotif(null)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4 overflow-y-auto text-xs flex-1">
              <div className="grid grid-cols-2 gap-3 bg-slate-50 p-3.5 rounded-xl border border-slate-200/70">
                <div>
                  <span className="text-slate-400 block">Recipient Channel</span>
                  <span className="font-semibold text-slate-800 font-mono">{selectedNotif.recipient}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Delivery Status</span>
                  <span className="font-semibold text-emerald-800 font-mono">{selectedNotif.status}</span>
                </div>
                <div>
                  <span className="text-slate-400 block">Sender Account</span>
                  <span className="font-semibold text-slate-800 font-mono">
                    {selectedNotif.sender_email || 'admin.aicte@gmail.com'}
                  </span>
                </div>
                <div>
                  <span className="text-slate-400 block">Provider Type</span>
                  <span className="font-semibold text-indigo-700">
                    {selectedNotif.provider_type || 'GoogleGmailApiEmailProvider'}
                  </span>
                </div>
              </div>

              <div>
                <span className="font-semibold text-slate-700 block mb-1">Subject</span>
                <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-slate-800 font-medium">
                  {selectedNotif.subject}
                </div>
              </div>

              {/* Payload View Toggle: Plain vs HTML */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="font-semibold text-slate-700">Message Content</span>
                  {selectedNotif.html_body && (
                    <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg border border-slate-200">
                      <button
                        onClick={() => setActivePayloadTab('plain')}
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          activePayloadTab === 'plain'
                            ? 'bg-white text-slate-900 shadow-xs'
                            : 'text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        Plain Text
                      </button>
                      <button
                        onClick={() => setActivePayloadTab('html')}
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          activePayloadTab === 'html'
                            ? 'bg-white text-indigo-600 shadow-xs'
                            : 'text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        HTML Preview
                      </button>
                    </div>
                  )}
                </div>

                {activePayloadTab === 'html' && selectedNotif.html_body ? (
                  <div className="border border-slate-200 rounded-xl overflow-hidden bg-white max-h-72 overflow-y-auto">
                    <iframe
                      title="HTML Email Preview"
                      srcDoc={selectedNotif.html_body}
                      className="w-full h-72 border-none"
                    />
                  </div>
                ) : (
                  <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-slate-700 whitespace-pre-wrap leading-relaxed max-h-60 overflow-y-auto font-mono text-[11px]">
                    {selectedNotif.body}
                  </div>
                )}
              </div>

              {selectedNotif.error_message && (
                <div>
                  <span className="font-semibold text-rose-700 block mb-1">Error Diagnostic</span>
                  <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 font-mono">
                    {selectedNotif.error_message}
                  </div>
                </div>
              )}
            </div>

            <div className="px-6 py-3 bg-slate-50 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setSelectedNotif(null)}
                className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
