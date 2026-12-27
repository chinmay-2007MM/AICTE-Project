import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CheckCircle2,
  RefreshCw,
  RotateCcw,
  Sparkles,
} from 'lucide-react';
import { fdrsApi } from '../../api/fdrs';
import { renewalsApi } from '../../api/renewals';
import { useAuth } from '../../context/AuthContext';
import type { FDR } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { EmptyState } from '../../components/ui/EmptyState';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';

export const RenewalsPage: React.FC = () => {
  const { isStaff, isAdmin } = useAuth();
  const [fdrs, setFdrs] = useState<FDR[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [expandedFdrId, setExpandedFdrId] = useState<string | null>(null);

  // Link renewal modal state
  const [selectedPriorFdr, setSelectedPriorFdr] = useState<FDR | null>(null);
  const [successorFdrId, setSuccessorFdrId] = useState('');
  const [renewalReason, setRenewalReason] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [notification, setNotification] = useState<string | null>(null);

  const loadData = async () => {
    setIsLoading(true);
    try {
      const res = await fdrsApi.list({ page: 1, page_size: 350 });
      setFdrs(res.items || []);
    } catch (err) {
      console.error('Failed to load renewals data:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleLinkRenewal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPriorFdr) return;
    setIsSubmitting(true);
    try {
      await renewalsApi.linkRenewal(
        selectedPriorFdr.id,
        successorFdrId.trim(),
        renewalReason.trim()
      );
      setSelectedPriorFdr(null);
      setSuccessorFdrId('');
      setRenewalReason('');
      setNotification('Renewal link established. Prior FDR marked as REPLACED.');
      loadData();
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      alert('Renewal link failed: ' + (apiErr.message || String(err)));
    } finally {
      setIsSubmitting(false);
    }
  };

  const renewalCandidates = fdrs.filter(
    (f) =>
      f.status === 'EXPIRING' ||
      f.status === 'MATURED' ||
      f.status === 'REPLACED' ||
      Boolean(f.successor_fdr_id) ||
      Boolean(f.predecessor_fdr_id)
  );

  if (isLoading) {
    return <LoadingSpinner label="Auditing deposit renewal lineages..." size="lg" />;
  }

  return (
    <div className="space-y-6 animate-fade-in pb-12">
      {/* Gradient Header */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-indigo-900/50">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/20 border border-indigo-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-indigo-200">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Predecessor &rarr; Successor Rollover Chain</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              Renewal & Succession Lineage Registry
            </h1>
            <p className="text-xs sm:text-sm text-slate-300">
              Interactive cards view connecting matured security deposits to successor rollover
              instruments. Click any card to inspect full lineage chain links.
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Refresh Lineages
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

      {/* Renewal Cards Grid */}
      {renewalCandidates.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <EmptyState
            title="No Renewal Lineages on Record"
            description="When an instrument reaches maturity, institutional representatives can link a new successor FDR to rollover the security deposit."
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {renewalCandidates.map((fdr) => {
            const isExpanded = expandedFdrId === fdr.id;
            const formattedPrincipal = `${fdr.currency} ${Number(
              fdr.principal_amount
            ).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
            return (
              <StudioCard
                key={fdr.id}
                bankName={fdr.bank_name}
                theme={
                  fdr.status === 'REPLACED'
                    ? 'emerald'
                    : fdr.status === 'EXPIRING' || fdr.status === 'MATURED'
                    ? 'amber'
                    : 'indigo'
                }
                badge={<StatusBadge status={fdr.status} type="fdr" size="sm" />}
                topRightBadge={
                  <span className="font-mono text-[10px] font-semibold text-white/80 bg-white/10 px-2 py-0.5 rounded">
                    {fdr.successor_fdr_id ? 'Rolled Over' : 'Rollover Due'}
                  </span>
                }
                icon={<RotateCcw className="h-5 w-5" />}
                heroMetric={formattedPrincipal}
                heroLabel={fdr.fdr_number}
                title={fdr.bank_name}
                subtitle={`Predecessor: ${fdr.predecessor_fdr_id ? 'Linked' : 'Root'} • Successor: ${
                  fdr.successor_fdr_id ? 'Linked' : 'Pending'
                }`}
                metrics={[
                  { label: 'Maturity', value: fdr.maturity_date, mono: true },
                  { label: 'Issue Date', value: fdr.issue_date, mono: true },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() =>
                  setExpandedFdrId((prev) => (prev === fdr.id ? null : fdr.id))
                }
                footerActions={
                  <Link
                    to={`/fdrs/${fdr.id}`}
                    className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 hover:text-indigo-600 transition-colors"
                  >
                    <span>Lineage Tree</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </Link>
                }
              >
                <div className="rounded-xl bg-white border border-slate-200/80 p-3.5 space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Current FDR UUID:</span>
                    <span className="font-mono text-slate-900 truncate max-w-[160px]">{fdr.id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Predecessor FDR ID:</span>
                    <span className="font-mono text-indigo-700 truncate max-w-[160px]">
                      {fdr.predecessor_fdr_id || 'ROOT (Initial Deposit)'}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Successor FDR ID:</span>
                    <span className="font-mono text-emerald-700 truncate max-w-[160px]">
                      {fdr.successor_fdr_id || 'Not Yet Linked'}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  {!fdr.successor_fdr_id && (isStaff || isAdmin) && (
                    <button
                      onClick={() => {
                        setSelectedPriorFdr(fdr);
                        setSuccessorFdrId('');
                        setRenewalReason('');
                      }}
                      className="rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 transition cursor-pointer"
                    >
                      Link Successor
                    </button>
                  )}
                  <Link
                    to={`/fdrs/${fdr.id}`}
                    className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-slate-800 transition"
                  >
                    <span>Open Lineage</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}

      {/* Link Renewal Modal */}
      <Modal
        isOpen={Boolean(selectedPriorFdr)}
        onClose={() => setSelectedPriorFdr(null)}
        title="Link Successor Rollover FDR"
        subtitle={`Prior FDR: ${selectedPriorFdr?.fdr_number}`}
      >
        <form onSubmit={handleLinkRenewal} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Select Successor Rollover Instrument *
            </label>
            <select
              required
              value={successorFdrId}
              onChange={(e) => setSuccessorFdrId(e.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
            >
              <option value="">-- Choose Successor Active/Submitted FDR --</option>
              {fdrs
                .filter(
                  (f) =>
                    f.id !== selectedPriorFdr?.id &&
                    (!selectedPriorFdr?.institution_id || f.institution_id === selectedPriorFdr?.institution_id) &&
                    f.status !== 'REPLACED' &&
                    f.status !== 'RELEASED' &&
                    f.status !== 'CLOSED'
                )
                .slice(0, 50)
                .map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.reference_number} • {f.fdr_number} ({f.bank_name} - ₹{Number(f.principal_amount).toLocaleString('en-IN')}) [{f.status}]
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Renewal Justification (Min 5 chars) *
            </label>
            <textarea
              required
              rows={3}
              value={renewalReason}
              onChange={(e) => setRenewalReason(e.target.value)}
              placeholder="Explain tenure extension under regulatory provisions..."
              className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setSelectedPriorFdr(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isSubmitting}
              disabled={!successorFdrId.trim() || renewalReason.trim().length < 5}
            >
              Establish Lineage Link
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
