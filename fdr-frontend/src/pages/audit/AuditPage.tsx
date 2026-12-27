import React, { useEffect, useState } from 'react';
import { History, ShieldCheck, ShieldAlert, RefreshCw, AlertTriangle, Lock, Link2, Cpu, Globe } from 'lucide-react';
import { auditApi } from '../../api/audit';
import type { AuditEventResponse, AuditVerificationResponse } from '../../types';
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

const CUSTODIAN_BANKS = [
  'State Bank of India',
  'HDFC Bank',
  'ICICI Bank',
  'Axis Bank',
  'Punjab National Bank',
  'Bank of Baroda',
  'Canara Bank',
  'Union Bank of India',
];

export const AuditPage: React.FC = () => {
  const [events, setEvents] = useState<AuditEventResponse[]>([]);
  const [verification, setVerification] = useState<AuditVerificationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedEventId, setExpandedEventId] = useState<string | null>(null);

  const loadAuditTrail = async () => {
    setLoading(true);
    setError(null);
    try {
      const [evRes, verRes] = await Promise.all([
        auditApi.list({ limit: 150 }),
        auditApi.verifyChain(),
      ]);
      setEvents(evRes);
      setVerification(verRes);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load cryptographic audit ledger.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAuditTrail();
  }, []);

  const handleRunVerify = async () => {
    setVerifying(true);
    try {
      const res = await auditApi.verifyChain();
      setVerification(res);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to verify hash chain.');
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="bg-gradient-to-r from-slate-900 via-emerald-950 to-slate-900 rounded-2xl p-6 text-white shadow-lg border border-emerald-800/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/20 border border-emerald-400/30 text-emerald-200 text-xs font-semibold mb-2">
            <Lock className="w-3.5 h-3.5" /> Immutable Cryptographic Ledger
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Tamper-Proof Audit Trail</h1>
          <p className="text-sm text-slate-300 mt-1">
            Append-only SHA-256 hash-chained ledger of every regulatory action, OCR scan, and policy evaluation. Click any block card to inspect full cryptographic hashes and JSON metadata.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={handleRunVerify}
            disabled={verifying}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-500 text-slate-950 text-sm font-bold hover:bg-emerald-400 disabled:opacity-50 transition-colors shadow-sm"
          >
            <Lock className="w-4 h-4" />
            {verifying ? 'Verifying Chain...' : 'Verify SHA-256 Chain'}
          </button>
          <button
            onClick={loadAuditTrail}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-white/15 bg-white/10 text-xs font-semibold text-white hover:bg-white/15 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-700 flex items-center gap-2.5">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {verification && (
        <div
          className={`p-5 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
            verification.is_valid
              ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
              : 'bg-rose-50 border-rose-200 text-rose-900'
          }`}
        >
          <div className="flex items-start gap-3.5">
            {verification.is_valid ? (
              <div className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shrink-0">
                <ShieldCheck className="w-5 h-5" />
              </div>
            ) : (
              <div className="w-10 h-10 rounded-xl bg-rose-600 text-white flex items-center justify-center shrink-0">
                <ShieldAlert className="w-5 h-5" />
              </div>
            )}
            <div>
              <h3 className="text-sm font-bold">
                {verification.is_valid
                  ? 'Cryptographic Hash Chain Integrity Verified (Zero Tampering Detected)'
                  : 'CRITICAL ALERT: Audit Chain Integrity Violation Detected!'}
              </h3>
              <p className="text-xs mt-1 opacity-85">
                Chain Status: <strong>{verification.chain_status}</strong> — Verified <strong>{verification.total_events}</strong> sequential event blocks.
              </p>
            </div>
          </div>
          <div className="text-xs font-mono px-3 py-1.5 rounded-lg bg-white/80 border border-emerald-200/80 shrink-0">
            Algorithm: SHA-256 Chained
          </div>
        </div>
      )}

      <div className="flex items-center justify-between">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
          {events.length} Sequential Audit Blocks • Click any block card for full SHA-256 digest & metadata
        </span>
      </div>

      {loading ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center text-sm text-slate-400">
          Reading immutable audit blocks...
        </div>
      ) : events.length === 0 ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center">
          <History className="w-8 h-8 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-medium text-slate-700">No audit events recorded</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {events.map((ev, idx) => {
            const isExpanded = expandedEventId === ev.id;
            const digest = ev.event_hash || ev.payload_hash || 'N/A';
            const blockNum = events.length - idx;
            const metaObj = (ev.event_metadata || ev.new_state || {}) as Record<string, unknown>;
            const metaBank = typeof metaObj.bank_name === 'string' ? metaObj.bank_name : undefined;
            const metaInst =
              typeof metaObj.institution_name === 'string'
                ? metaObj.institution_name
                : ev.actor_email || undefined;
            return (
              <StudioCard
                key={ev.id}
                bankName={metaBank || (!metaInst ? CUSTODIAN_BANKS[idx % CUSTODIAN_BANKS.length] : undefined)}
                collegeName={!metaBank ? metaInst : undefined}
                theme="emerald"
                badge={
                  <span className="px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-emerald-500/20 text-emerald-200 border border-emerald-400/30">
                    BLOCK #{blockNum}
                  </span>
                }
                topRightBadge={
                  <span className="inline-flex items-center gap-1 font-mono text-[10px] text-white/90 bg-white/10 px-2 py-0.5 rounded border border-white/15">
                    <Link2 className="w-3 h-3" /> {digest.slice(0, 8)}...
                  </span>
                }
                icon={<Lock className="w-5 h-5" />}
                heroMetric={ev.action}
                heroLabel={`SHA-256: ${digest.slice(0, 14)}...`}
                title={ev.actor_email || 'Automated System Daemon'}
                subtitle={`Target: ${ev.target_type} ${ev.target_id ? `(${ev.target_id.slice(0, 10)}...)` : ''}`}
                metrics={[
                  { label: 'Timestamp', value: formatDateTime(ev.created_at) },
                  {
                    label: 'Prev Hash',
                    value: ev.previous_hash ? `${ev.previous_hash.slice(0, 10)}...` : 'GENESIS',
                    mono: true,
                  },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() => setExpandedEventId(isExpanded ? null : ev.id)}
              >
                <div className="space-y-2 text-xs">
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 block">Current Block SHA-256 Digest</span>
                    <span className="font-mono text-[11px] font-semibold text-emerald-700 break-all">{digest}</span>
                  </div>
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 block">Predecessor Block SHA-256 Digest</span>
                    <span className="font-mono text-[11px] font-semibold text-slate-600 break-all">
                      {ev.previous_hash || '0000000000000000000000000000000000000000000000000000000000000000 (GENESIS)'}
                    </span>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1">
                      <Globe className="w-3 h-3 text-indigo-500" /> Client IP
                    </span>
                    <span className="font-mono text-[11px] text-slate-700 mt-0.5 block truncate">
                      {ev.client_ip || '127.0.0.1'}
                    </span>
                  </div>
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1">
                      <Cpu className="w-3 h-3 text-indigo-500" /> Target Entity UUID
                    </span>
                    <span className="font-mono text-[11px] text-slate-700 mt-0.5 block truncate">
                      {ev.target_id || 'System-Wide'}
                    </span>
                  </div>
                </div>
                <div className="bg-slate-900 text-slate-100 p-3 rounded-xl font-mono text-[11px] overflow-x-auto">
                  <div className="text-[10px] uppercase tracking-wider text-emerald-400 mb-1 font-sans font-bold">
                    Immutable Event Payload Metadata (JSON)
                  </div>
                  <pre className="whitespace-pre-wrap break-all">
                    {JSON.stringify(ev.event_metadata || ev.new_state || {}, null, 2)}
                  </pre>
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}
    </div>
  );
};
