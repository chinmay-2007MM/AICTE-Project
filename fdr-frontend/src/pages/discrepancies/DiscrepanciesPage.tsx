import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CheckCircle2,
  RefreshCw,
  AlertOctagon,
  Sparkles,
} from 'lucide-react';
import { fdrsApi } from '../../api/fdrs';
import { verificationsApi } from '../../api/verifications';
import { useAuth } from '../../context/AuthContext';
import type { DiscrepancyResponse } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { EmptyState } from '../../components/ui/EmptyState';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';

export const DiscrepanciesPage: React.FC = () => {
  const { canVerify } = useAuth();
  const [discrepancies, setDiscrepancies] = useState<
    (DiscrepancyResponse & { fdr_number?: string; bank_name?: string; reference_number?: string })[]
  >([]);
  const [isLoading, setIsLoading] = useState(true);
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [expandedDiscId, setExpandedDiscId] = useState<string | null>(null);

  // Modal State
  const [selectedDiscrepancy, setSelectedDiscrepancy] = useState<DiscrepancyResponse | null>(null);
  const [resolveAction, setResolveAction] = useState<'RESOLVE' | 'WAIVE'>('RESOLVE');
  const [resolutionNote, setResolutionNote] = useState('');
  const [isResolving, setIsResolving] = useState(false);
  const [notification, setNotification] = useState<string | null>(null);

  const loadDiscrepancies = async () => {
    setIsLoading(true);
    try {
      const fdrList = await fdrsApi.list({ page: 1, page_size: 50 });
      const discPromises = (fdrList.items || []).map(async (f) => {
        const dList = await verificationsApi.listDiscrepanciesForFDR(f.id).catch(() => []);
        return dList.map((d) => ({
          ...d,
          fdr_number: f.fdr_number,
          bank_name: f.bank_name,
          reference_number: f.reference_number,
        }));
      });
      const nested = await Promise.all(discPromises);
      setDiscrepancies(nested.flat());
    } catch (err) {
      console.error('Failed to load global discrepancies:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadDiscrepancies();
  }, []);

  const handleResolve = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDiscrepancy) return;
    setIsResolving(true);
    try {
      await verificationsApi.resolveDiscrepancy(selectedDiscrepancy.id, {
        action: resolveAction,
        resolution_note: resolutionNote.trim(),
      });
      setSelectedDiscrepancy(null);
      setResolutionNote('');
      setNotification(`Discrepancy recorded as ${resolveAction}.`);
      loadDiscrepancies();
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      alert('Failed to resolve discrepancy: ' + (apiErr.message || String(err)));
    } finally {
      setIsResolving(false);
    }
  };

  const filteredDiscrepancies = discrepancies.filter((d) => {
    if (severityFilter !== 'ALL' && d.severity !== severityFilter) return false;
    if (statusFilter !== 'ALL' && d.status !== statusFilter) return false;
    return true;
  });

  if (isLoading) {
    return <LoadingSpinner label="Auditing active discrepancy ledger..." size="lg" />;
  }

  return (
    <div className="space-y-6 animate-fade-in pb-12">
      {/* Gradient Header */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-rose-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-rose-900/50">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-rose-500/20 border border-rose-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-rose-200">
              <Sparkles className="h-3.5 w-3.5" />
              <span>OCR vs. Declared Parameter Scrutiny • {filteredDiscrepancies.length} Items</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              System Discrepancy Desk
            </h1>
            <p className="text-xs sm:text-sm text-slate-300">
              Interactive cards view of field mismatches detected between applicant declarations and
              OCR/bank records. Click any card for detailed forensic comparison.
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={loadDiscrepancies}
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

      {/* Filters Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
            Severity:
          </span>
          {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((sev) => (
            <button
              key={sev}
              onClick={() => setSeverityFilter(sev)}
              className={`rounded-full px-3.5 py-1 text-xs font-bold uppercase tracking-wider transition cursor-pointer ${
                severityFilter === sev
                  ? 'bg-indigo-600 text-white shadow-xs'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">Status:</span>
          {['ALL', 'OPEN', 'RESOLVED', 'WAIVED'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`rounded-full px-3.5 py-1 text-xs font-bold uppercase tracking-wider transition cursor-pointer ${
                statusFilter === st
                  ? 'border-2 border-indigo-600 text-indigo-700 bg-indigo-50'
                  : 'border border-slate-200 bg-white text-slate-600 hover:text-slate-900'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {/* Discrepancy Cards Grid */}
      {filteredDiscrepancies.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <EmptyState
            title="No Discrepancies Found"
            description="All active instruments match their supporting documentation and banking criteria."
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredDiscrepancies.map((disc) => {
            const isExpanded = expandedDiscId === disc.id;
            return (
              <StudioCard
                key={disc.id}
                bankName={disc.bank_name}
                theme={
                  disc.status === 'RESOLVED' || disc.status === 'WAIVED'
                    ? 'emerald'
                    : disc.severity === 'CRITICAL' || disc.severity === 'HIGH'
                    ? 'rose'
                    : 'amber'
                }
                badge={<StatusBadge status={disc.severity} type="severity" size="sm" />}
                topRightBadge={<StatusBadge status={disc.status} size="sm" />}
                icon={<AlertOctagon className="h-5 w-5" />}
                heroMetric={disc.field_name}
                heroLabel={`FDR #${disc.fdr_number || 'Instrument'}`}
                title={disc.bank_name || 'Bank Scrutiny Mismatch'}
                subtitle={`Detected on ${disc.created_at.slice(0, 10)} • Ref: ${
                  disc.reference_number || disc.fdr_id.slice(0, 8)
                }`}
                metrics={[
                  { label: 'Declared', value: disc.submitted_value || '—', mono: true },
                  { label: 'Extracted', value: disc.extracted_value || '—', mono: true },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() =>
                  setExpandedDiscId((prev) => (prev === disc.id ? null : disc.id))
                }
                footerActions={
                  <Link
                    to={`/fdrs/${disc.fdr_id}`}
                    className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 hover:text-indigo-600 transition-colors"
                  >
                    <span>FDR Workbench</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </Link>
                }
              >
                <div className="rounded-xl bg-white border border-slate-200/80 p-3 space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Discrepancy UUID:</span>
                    <span className="font-mono text-slate-900 truncate max-w-[180px]">{disc.id}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">Declared Value:</span>
                    <span className="font-mono font-bold text-slate-800">{disc.submitted_value || '—'}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-500 font-semibold">OCR / CBS Value:</span>
                    <span className="font-mono font-bold text-rose-700">{disc.extracted_value || '—'}</span>
                  </div>
                  {disc.resolution_note && (
                    <div className="pt-1 border-t border-slate-100">
                      <span className="text-slate-500 font-semibold block">
                        Officer Resolution Note:
                      </span>
                      <span className="text-slate-800 italic">{disc.resolution_note}</span>
                    </div>
                  )}
                </div>

                <div className="flex items-center justify-end gap-2 pt-1">
                  {disc.status === 'OPEN' && canVerify && (
                    <button
                      onClick={() => {
                        setSelectedDiscrepancy(disc);
                        setResolutionNote('');
                      }}
                      className="rounded-xl bg-indigo-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 transition cursor-pointer"
                    >
                      Resolve / Waive
                    </button>
                  )}
                  <Link
                    to={`/fdrs/${disc.fdr_id}`}
                    className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-slate-800 transition"
                  >
                    <span>Open Workbench</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}

      {/* Resolve Modal */}
      <Modal
        isOpen={Boolean(selectedDiscrepancy)}
        onClose={() => setSelectedDiscrepancy(null)}
        title="Resolve or Waive Discrepancy"
        subtitle={`Field: ${selectedDiscrepancy?.field_name}`}
      >
        <form onSubmit={handleResolve} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">Action Choice *</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setResolveAction('RESOLVE')}
                className={`p-3 rounded-lg border text-center font-semibold transition-smooth ${
                  resolveAction === 'RESOLVE'
                    ? 'border-indigo-600 bg-indigo-600 text-white'
                    : 'border-slate-200 bg-white text-slate-900'
                }`}
              >
                Resolve Mismatch
              </button>
              <button
                type="button"
                onClick={() => setResolveAction('WAIVE')}
                className={`p-3 rounded-lg border text-center font-semibold transition-smooth ${
                  resolveAction === 'WAIVE'
                    ? 'border-indigo-600 bg-indigo-600 text-white'
                    : 'border-slate-200 bg-white text-slate-900'
                }`}
              >
                Waive with Reason
              </button>
            </div>
          </div>

          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Mandatory Regulatory Justification (Min 5 chars) *
            </label>
            <textarea
              required
              rows={3}
              value={resolutionNote}
              onChange={(e) => setResolutionNote(e.target.value)}
              placeholder="State rationale and supporting evidence..."
              className="w-full rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setSelectedDiscrepancy(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isResolving}
              disabled={resolutionNote.trim().length < 5}
            >
              Confirm Discrepancy Action
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
