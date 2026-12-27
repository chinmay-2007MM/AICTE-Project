import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CheckCircle2,
  RefreshCw,
  ArrowRightLeft,
  Sparkles,
} from 'lucide-react';
import { releasesApi } from '../../api/releases';
import { fdrsApi } from '../../api/fdrs';
import { useAuth } from '../../context/AuthContext';
import type { FDR, ReleaseRequestResponse } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { EmptyState } from '../../components/ui/EmptyState';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';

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

export const ReleasesPage: React.FC = () => {
  const { canApprove } = useAuth();
  const [requests, setRequests] = useState<ReleaseRequestResponse[]>([]);
  const [fdrMap, setFdrMap] = useState<Record<string, FDR>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [selectedStatus, setSelectedStatus] = useState<string>('ALL');
  const [expandedReqId, setExpandedReqId] = useState<string | null>(null);

  // Decision Modal
  const [activeReq, setActiveReq] = useState<ReleaseRequestResponse | null>(null);
  const [decision, setDecision] = useState<'APPROVED' | 'REJECTED' | 'RETURNED'>('APPROVED');
  const [reasonText, setReasonText] = useState('');
  const [isSubmittingDecision, setIsSubmittingDecision] = useState(false);

  // Complete Release Modal
  const [dischargeReq, setDischargeReq] = useState<ReleaseRequestResponse | null>(null);
  const [dischargeEvidence, setDischargeEvidence] = useState('');
  const [isCompleting, setIsCompleting] = useState(false);

  const [notification, setNotification] = useState<string | null>(null);

  const loadRequests = async () => {
    setIsLoading(true);
    try {
      const [data, fdrRes] = await Promise.all([
        releasesApi.list(),
        fdrsApi.list({ page: 1, page_size: 350 }).catch(() => ({ items: [] as FDR[] })),
      ]);
      setRequests(data);
      const lookup: Record<string, FDR> = {};
      for (const item of fdrRes.items || []) {
        lookup[item.id] = item;
      }
      setFdrMap(lookup);
    } catch (err) {
      console.error('Failed to load release requests:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadRequests();
  }, []);

  const handleDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeReq) return;
    setIsSubmittingDecision(true);
    try {
      await releasesApi.decide(activeReq.id, decision, reasonText.trim());
      setActiveReq(null);
      setReasonText('');
      setNotification(`Release decision recorded: ${decision}`);
      loadRequests();
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      alert('Decision submission failed: ' + (apiErr.message || String(err)));
    } finally {
      setIsSubmittingDecision(false);
    }
  };

  const handleCompleteDischarge = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dischargeReq) return;
    setIsCompleting(true);
    try {
      await releasesApi.complete(dischargeReq.id, dischargeEvidence.trim());
      setDischargeReq(null);
      setDischargeEvidence('');
      setNotification('Release discharge executed. FDR marked as RELEASED.');
      loadRequests();
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      alert('Discharge completion failed: ' + (apiErr.message || String(err)));
    } finally {
      setIsCompleting(false);
    }
  };

  const filteredRequests = requests.filter((r) => {
    if (selectedStatus !== 'ALL' && r.status !== selectedStatus) return false;
    return true;
  });

  if (isLoading) {
    return <LoadingSpinner label="Fetching release and refund authorizations..." size="lg" />;
  }

  return (
    <div className="space-y-6 animate-fade-in pb-12">
      {/* Gradient Header */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-indigo-900/50">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/20 border border-indigo-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-indigo-200">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Multi-Stage Lien Release & Refund Governance</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              Release & Refund Governance Queue
            </h1>
            <p className="text-xs sm:text-sm text-slate-300">
              Interactive cards view of security deposit discharge and refund applications. Click
              any card to inspect full officer decision rationale and audit timestamps.
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={loadRequests}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Refresh Queue
          </Button>
        </div>
      </div>

      {notification && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-xs text-emerald-950 flex items-center justify-between shadow-xs">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>{notification}</span>
          </div>
          <button
            onClick={() => setNotification(null)}
            className="text-xs text-emerald-800 font-bold"
          >
            &times;
          </button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-wrap items-center gap-2">
        {['ALL', 'PENDING', 'UNDER_REVIEW', 'APPROVED', 'RETURNED', 'REJECTED', 'COMPLETED'].map((st) => (
          <button
            key={st}
            onClick={() => setSelectedStatus(st)}
            className={`rounded-full px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider transition cursor-pointer ${
              selectedStatus === st
                ? 'bg-indigo-600 text-white shadow-xs'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      {/* Release Request Cards Grid */}
      {filteredRequests.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <EmptyState
            title="No Release Applications Found"
            description="There are currently no release requests matching the selected filter."
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredRequests.map((req, idx) => {
            const isExpanded = expandedReqId === req.id;
            const linkedFdr = fdrMap[req.fdr_id];
            const resolvedBank =
              linkedFdr?.bank_name || CUSTODIAN_BANKS[idx % CUSTODIAN_BANKS.length];
            const heroAmount = linkedFdr
              ? `${linkedFdr.currency} ${Number(linkedFdr.principal_amount).toLocaleString('en-IN', {
                  maximumFractionDigits: 0,
                })}`
              : `FDR-${req.fdr_id.slice(0, 8).toUpperCase()}`;
            return (
              <StudioCard
                key={req.id}
                bankName={resolvedBank}
                theme={
                  req.status === 'APPROVED'
                    ? 'emerald'
                    : req.status === 'REJECTED'
                    ? 'rose'
                    : req.status === 'RETURNED'
                    ? 'amber'
                    : 'indigo'
                }
                badge={<StatusBadge status={req.status} type="release" size="sm" />}
                topRightBadge={
                  <span className="font-mono text-[10px] font-semibold text-white/80 bg-white/10 px-2 py-0.5 rounded">
                    {req.created_at.slice(0, 10)}
                  </span>
                }
                icon={<ArrowRightLeft className="h-5 w-5" />}
                heroMetric={heroAmount}
                heroLabel={linkedFdr ? `${linkedFdr.fdr_number} • Discharge` : 'Collateral Discharge Request'}
                title={req.reason}
                subtitle={`Decision: ${req.decision_reason ? req.decision_reason : 'Pending Four-Eyes Signoff'}`}
                metrics={[
                  { label: 'Status', value: req.status },
                  { label: 'Filed On', value: req.created_at.slice(0, 10), mono: true },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() =>
                  setExpandedReqId((prev) => (prev === req.id ? null : req.id))
                }
                footerActions={
                  <Link
                    to={`/fdrs/${req.fdr_id}`}
                    className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 hover:text-indigo-600 transition-colors"
                  >
                    <span>Workbench</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </Link>
                }
              >
                <div className="rounded-xl bg-white border border-slate-200/80 p-3.5 space-y-2 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Release Request ID:</span>
                    <span className="font-mono text-slate-900 truncate max-w-[160px]">{req.id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Target FDR UUID:</span>
                    <span className="font-mono text-slate-900 truncate max-w-[160px]">{req.fdr_id}</span>
                  </div>
                  <div className="pt-1 border-t border-slate-100">
                    <span className="text-slate-500 font-semibold block">
                      Full Applicant Justification:
                    </span>
                    <p className="text-slate-800 mt-0.5">{req.reason}</p>
                  </div>
                  <div className="pt-1 border-t border-slate-100">
                    <span className="text-slate-500 font-semibold block">
                      Officer Decision Reason:
                    </span>
                    <p className="text-indigo-900 font-medium mt-0.5">
                      {req.decision_reason || 'Awaiting formal officer review'}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  {req.status === 'PENDING' && canApprove && (
                    <button
                      onClick={() => {
                        setActiveReq(req);
                        setReasonText('');
                      }}
                      className="rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 transition cursor-pointer"
                    >
                      Record Decision
                    </button>
                  )}

                  {req.status === 'APPROVED' && canApprove && (
                    <button
                      onClick={() => {
                        setDischargeReq(req);
                        setDischargeEvidence('');
                      }}
                      className="rounded-xl border border-emerald-600 bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-800 hover:bg-emerald-100 transition cursor-pointer"
                    >
                      Complete Discharge
                    </button>
                  )}

                  <Link
                    to={`/fdrs/${req.fdr_id}`}
                    className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-slate-800 transition"
                  >
                    <span>Open FDR</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}

      {/* Decision Modal */}
      <Modal
        isOpen={Boolean(activeReq)}
        onClose={() => setActiveReq(null)}
        title="Record Release Decision"
        subtitle={`Request ID: ${activeReq?.id}`}
      >
        <form onSubmit={handleDecision} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">Decision Action *</label>
            <div className="grid grid-cols-3 gap-2">
              {(['APPROVED', 'REJECTED', 'RETURNED'] as const).map((dec) => (
                <button
                  key={dec}
                  type="button"
                  onClick={() => setDecision(dec)}
                  className={`p-2.5 rounded-lg border text-center font-semibold transition-smooth ${
                    decision === dec
                      ? 'border-indigo-600 bg-indigo-600 text-white'
                      : 'border-slate-200 bg-white text-slate-900'
                  }`}
                >
                  {dec}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Decision Reason & Conditions (Min 5 chars) *
            </label>
            <textarea
              required
              rows={3}
              value={reasonText}
              onChange={(e) => setReasonText(e.target.value)}
              placeholder="State formal justification under AICTE Approval Process Handbook (APH)..."
              className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setActiveReq(null)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isSubmittingDecision}
              disabled={reasonText.trim().length < 5}
            >
              Confirm Official Decision
            </Button>
          </div>
        </form>
      </Modal>

      {/* Discharge Execution Modal */}
      <Modal
        isOpen={Boolean(dischargeReq)}
        onClose={() => setDischargeReq(null)}
        title="Finalize FDR Discharge Execution"
        subtitle="Upload or enter discharge voucher reference to close instrument"
      >
        <form onSubmit={handleCompleteDischarge} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Discharge Evidence / Bank Refund Reference *
            </label>
            <textarea
              required
              rows={3}
              value={dischargeEvidence}
              onChange={(e) => setDischargeEvidence(e.target.value)}
              placeholder="e.g. Bank Advice Reference No. SBI/DISCH/2026/09912 - Lien released and funds credited."
              className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" size="sm" onClick={() => setDischargeReq(null)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isCompleting}
              disabled={dischargeEvidence.trim().length < 5}
            >
              Complete Release & Mark FDR RELEASED
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
