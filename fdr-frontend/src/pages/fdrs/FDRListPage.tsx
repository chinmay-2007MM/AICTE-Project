import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Search,
  PlusCircle,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Landmark,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { fdrsApi } from '../../api/fdrs';
import { useAuth } from '../../context/AuthContext';
import type { FDR } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { EmptyState } from '../../components/ui/EmptyState';
import { Button } from '../../components/ui/Button';

export const FDRListPage: React.FC = () => {
  const { isStaff, isAdmin } = useAuth();
  const navigate = useNavigate();

  const [fdrs, setFdrs] = useState<FDR[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(10);
  const [selectedStatus, setSelectedStatus] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [expandedFdrId, setExpandedFdrId] = useState<string | null>(null);

  const statusFilters = [
    'ALL',
    'DRAFT',
    'SUBMITTED',
    'ACTIVE',
    'EXPIRING',
    'MATURED',
    'REPLACED',
    'RELEASED',
  ];

  const fetchFDRs = async () => {
    setIsLoading(true);
    try {
      const params: { page: number; page_size: number; status?: string; bank_name?: string } = {
        page,
        page_size: pageSize,
      };
      if (selectedStatus !== 'ALL') {
        params.status = selectedStatus;
      }
      if (searchQuery.trim()) {
        params.bank_name = searchQuery.trim();
      }

      const response = await fdrsApi.list(params);
      setFdrs(response.items || []);
      setTotal(response.total || 0);
    } catch (err) {
      console.error('Failed to load FDR list:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchFDRs();
  }, [page, selectedStatus]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    fetchFDRs();
  };

  const totalPages = Math.ceil(total / pageSize) || 1;

  return (
    <div className="space-y-6 animate-fade-in pb-12">
      {/* Gradient Header Banner */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-indigo-900/50">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/20 border border-indigo-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-indigo-200">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Centralized Security Deposit Register • {total} Instruments</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              FDR Instrument Repository
            </h1>
            <p className="text-xs sm:text-sm text-slate-300">
              Interactive cards view of all institutional security deposits, bank receipts, and
              compliance states. Click any card to view additional details.
            </p>
          </div>

          {(isStaff || isAdmin) && (
            <Button
              variant="primary"
              size="md"
              leftIcon={<PlusCircle className="h-4 w-4" />}
              onClick={() => navigate('/fdrs/new')}
            >
              Register New Deposit
            </Button>
          )}
        </div>
      </div>

      {/* Filter Bar & Search */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col md:flex-row items-stretch md:items-center justify-between gap-4">
        <div className="flex items-center gap-1.5 overflow-x-auto pb-2 md:pb-0">
          {statusFilters.map((st) => (
            <button
              key={st}
              onClick={() => {
                setSelectedStatus(st);
                setPage(1);
              }}
              className={`rounded-full px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider transition shrink-0 cursor-pointer ${
                selectedStatus === st
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900'
              }`}
            >
              {st}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 max-w-sm w-full">
          <div className="relative w-full">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by Bank or IFSC..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-600 focus:bg-white focus:outline-none"
            />
          </div>
          <Button type="submit" variant="secondary" size="sm">
            Filter
          </Button>
        </form>
      </div>

      {/* Interactive Cards Grid */}
      {isLoading ? (
        <LoadingSpinner label="Fetching FDR instrument cards..." size="lg" />
      ) : fdrs.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <EmptyState
            title="No FDR Instruments Found"
            description="There are currently no security deposits matching your filter parameters."
            actionText={isStaff || isAdmin ? 'Create New Draft' : undefined}
            onAction={isStaff || isAdmin ? () => navigate('/fdrs/new') : undefined}
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {fdrs.map((fdr) => {
            const isExpanded = expandedFdrId === fdr.id;
            const formattedPrincipal = `${fdr.currency} ${Number(
              fdr.principal_amount
            ).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
            return (
              <StudioCard
                key={fdr.id}
                bankName={fdr.bank_name}
                theme={
                  fdr.status === 'ACTIVE'
                    ? 'emerald'
                    : fdr.status === 'EXPIRING' || fdr.status === 'MATURED'
                    ? 'amber'
                    : fdr.status === 'RELEASED' || fdr.status === 'CLOSED'
                    ? 'slate'
                    : 'indigo'
                }
                badge={<StatusBadge status={fdr.status} type="fdr" size="sm" />}
                topRightBadge={
                  <StatusBadge
                    status={fdr.source_verification_status}
                    type="verification"
                    size="sm"
                  />
                }
                icon={<Landmark className="h-5 w-5" />}
                heroMetric={formattedPrincipal}
                heroLabel={fdr.fdr_number}
                title={fdr.bank_name}
                subtitle={`${fdr.reference_number} • ${fdr.branch_name || 'Main Branch'}`}
                metrics={[
                  { label: 'Maturity', value: fdr.maturity_date, mono: true },
                  {
                    label: 'Rate',
                    value: fdr.interest_rate ? `${fdr.interest_rate}%` : '7.25%',
                    mono: true,
                  },
                  { label: 'OCR State', value: fdr.review_status },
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
                    <ShieldCheck className="h-3.5 w-3.5 text-indigo-600" />
                    <span>Workbench</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </Link>
                }
              >
                <div className="grid grid-cols-2 gap-2.5 bg-white p-3 rounded-xl border border-slate-200/80 text-xs">
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">
                      IFSC & Branch Code
                    </span>
                    <span className="font-mono font-semibold text-slate-900">
                      {fdr.ifsc_code || 'SBIN0001234'} ({fdr.branch_code || 'Main'})
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">
                      Issue Date
                    </span>
                    <span className="font-mono font-semibold text-slate-900">
                      {fdr.issue_date}
                    </span>
                  </div>
                  <div className="col-span-2">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">
                      Beneficiary & Joint Holder
                    </span>
                    <span className="font-semibold text-slate-900 truncate block">
                      {fdr.beneficiary_name} / {fdr.joint_holder_name || 'Member Secretary, AICTE'}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-1">
                  <span className="text-[10px] text-slate-400 font-mono">
                    UUID: {fdr.id.slice(0, 14)}...
                  </span>
                  <Link
                    to={`/fdrs/${fdr.id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-600 transition"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    <span>Open Scrutiny Workbench</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}

      {/* Pagination Footer */}
      <div className="rounded-2xl border border-slate-200 bg-white px-6 py-4 flex items-center justify-between text-xs text-slate-600 shadow-sm">
        <div>
          Showing <span className="font-bold text-slate-900">{fdrs.length}</span> of{' '}
          <span className="font-bold text-slate-900">{total}</span> total instruments
        </div>
        <div className="flex items-center gap-2">
          <button
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed transition"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
            <span>Previous</span>
          </button>
          <span className="px-2 text-xs font-bold text-slate-900">
            Page {page} of {totalPages}
          </span>
          <button
            disabled={page >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            className="flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed transition"
          >
            <span>Next</span>
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
};
