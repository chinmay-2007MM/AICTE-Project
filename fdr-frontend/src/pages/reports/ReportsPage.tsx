import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3, RefreshCw, AlertTriangle, TrendingUp, ShieldCheck, AlertOctagon, Clock, ChevronDown, ChevronUp, Landmark, ArrowUpRight, Download } from 'lucide-react';
import { reportsApi } from '../../api/reports';
import type { InventoryReportResponse, MaturityReportResponse } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';

const formatINR = (amount?: string | number | null) => {
  const num = Number(amount || 0);
  if (Number.isNaN(num)) return '₹0';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(num);
};

const formatDate = (value?: string | null) => {
  if (!value) return 'N/A';
  try {
    return new Date(value).toLocaleDateString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return value;
  }
};

export const ReportsPage: React.FC = () => {
  const [inventory, setInventory] = useState<InventoryReportResponse | null>(null);
  const [maturity, setMaturity] = useState<MaturityReportResponse | null>(null);
  const [withinDays, setWithinDays] = useState<number>(90);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedItemId, setExpandedItemId] = useState<string | null>(null);
  const [expandedStatCard, setExpandedStatCard] = useState<string | null>(null);

  const loadReports = async (days: number) => {
    setLoading(true);
    setError(null);
    try {
      const [inv, mat] = await Promise.all([
        reportsApi.getInventory(),
        reportsApi.getMaturities(days),
      ]);
      setInventory(inv);
      setMaturity(mat);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load regulatory analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReports(withinDays);
  }, [withinDays]);

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      const blob = await reportsApi.downloadInventoryCsv();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `aicte_fdr_inventory_${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      alert('Failed to download CSV report: ' + String(err));
    } finally {
      setExporting(false);
    }
  };

  const combinedQueue = maturity
    ? [...maturity.overdue_instruments, ...maturity.upcoming_instruments]
    : [];

  const extractCount = (val: unknown): number => {
    if (typeof val === 'number') return isNaN(val) ? 0 : val;
    if (typeof val === 'string') {
      const parsed = parseInt(val, 10);
      return isNaN(parsed) ? 0 : parsed;
    }
    if (val && typeof val === 'object' && 'count' in val) {
      const c = (val as { count: unknown }).count;
      const parsed = Number(c);
      return isNaN(parsed) ? 0 : parsed;
    }
    return 0;
  };

  const statusDistribution = (inventory?.distribution || {}) as Record<string, unknown>;

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-2xl p-6 text-white shadow-lg border border-indigo-800/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-200 text-xs font-semibold mb-2">
            <BarChart3 className="w-3.5 h-3.5" /> Executive Regulatory Intelligence
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Regulatory Reports & Portfolio Analytics</h1>
          <p className="text-sm text-slate-300 mt-1">
            Real-time portfolio valuation, compliance status distribution, and maturity horizon forecasts. Click any card to inspect detailed metrics.
          </p>
        </div>
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            onClick={handleExportCsv}
            disabled={exporting}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500 text-slate-950 text-xs font-bold hover:bg-emerald-400 disabled:opacity-50 transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            {exporting ? 'Exporting...' : 'Export CSV Ledger'}
          </button>
          <select
            value={withinDays}
            onChange={(e) => setWithinDays(Number(e.target.value))}
            className="px-3.5 py-2 rounded-xl border border-white/20 bg-white/10 text-xs font-semibold text-white focus:outline-none"
          >
            <option value={30} className="text-slate-900">30-Day Horizon</option>
            <option value={60} className="text-slate-900">60-Day Horizon</option>
            <option value={90} className="text-slate-900">90-Day Horizon</option>
            <option value={180} className="text-slate-900">180-Day Horizon</option>
            <option value={365} className="text-slate-900">365-Day Horizon</option>
          </select>
          <button
            onClick={() => loadReports(withinDays)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-white/15 bg-white/10 text-xs font-semibold text-white hover:bg-white/15 transition-colors"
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

      {inventory && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              id: 'principal',
              label: 'Total Portfolio Principal',
              value: formatINR(inventory.total_principal_inr),
              sub: `${inventory.total_instruments} Registered Instruments`,
              icon: TrendingUp,
              accent: 'border-indigo-200 bg-indigo-50/40 text-indigo-700',
              detail: 'Cumulative principal value across all AICTE security deposit Fixed Deposit Receipts held in PostgreSQL.',
            },
            {
              id: 'active',
              label: 'Verified Active Instruments',
              value: String(extractCount(statusDistribution['ACTIVE'])),
              sub: `${extractCount(statusDistribution['SUBMITTED'])} Under Scrutiny`,
              icon: ShieldCheck,
              accent: 'border-emerald-200 bg-emerald-50/40 text-emerald-700',
              detail: 'Instruments verified via CBS/SFMS confirmation and cleared of critical OCR discrepancies.',
            },
            {
              id: 'overdue',
              label: 'Overdue Maturities',
              value: String(maturity?.overdue_count || 0),
              sub: 'Require immediate rollover',
              icon: AlertOctagon,
              accent: 'border-rose-200 bg-rose-50/40 text-rose-700',
              detail: 'Instruments past their maturity date that require immediate rollover/renewal or formal release resolution.',
            },
            {
              id: 'upcoming',
              label: `Maturing Within ${withinDays}d`,
              value: String(maturity?.upcoming_count || 0),
              sub: 'Proactive reminder window',
              icon: Clock,
              accent: 'border-amber-200 bg-amber-50/40 text-amber-700',
              detail: 'Instruments approaching maturity within the selected horizon window.',
            },
          ].map((stat) => {
            const Icon = stat.icon;
            const isOpen = expandedStatCard === stat.id;
            return (
              <div
                key={stat.id}
                onClick={() => setExpandedStatCard(isOpen ? null : stat.id)}
                className="bg-white p-5 rounded-2xl border border-slate-200/90 shadow-xs hover:border-indigo-300 hover:shadow-md transition-all cursor-pointer"
              >
                <div className="flex items-center justify-between text-slate-500 text-xs font-medium mb-2">
                  <span>{stat.label}</span>
                  <div className={`w-8 h-8 rounded-lg border flex items-center justify-center ${stat.accent}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                </div>
                <div className="text-2xl font-bold text-slate-900">{stat.value}</div>
                <div className="text-[11px] text-slate-500 mt-1 flex items-center justify-between">
                  <span>{stat.sub}</span>
                  {isOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                </div>
                {isOpen && (
                  <p className="mt-3 pt-2.5 border-t border-slate-100 text-xs text-slate-600 leading-relaxed">
                    {stat.detail}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Lifecycle Status Breakdown Cards */}
      {inventory && (
        <div className="bg-white rounded-2xl border border-slate-200/80 shadow-xs p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Portfolio Lifecycle State Distribution</h2>
              <p className="text-xs text-slate-500">Breakdown of FDR instruments across the regulatory state machine</p>
            </div>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
            {Object.entries(statusDistribution).map(([status, count]) => {
              const numCount = extractCount(count);
              return (
                <div key={status} className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70 hover:border-indigo-300 transition-colors">
                  <div className="flex items-center justify-between mb-2">
                    <StatusBadge status={status} />
                  </div>
                  <div className="text-xl font-bold text-slate-900">{numCount}</div>
                  <div className="text-[11px] text-slate-500">
                    {inventory.total_instruments > 0
                      ? ((numCount / inventory.total_instruments) * 100).toFixed(1)
                      : 0}% of portfolio
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Maturity Horizon Interactive Cards */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">
              Maturity Monitoring Queue ({withinDays}-Day Horizon)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Click any instrument card to inspect full banking parameters and jump to the scrutiny workbench
            </p>
          </div>
          {maturity && (
            <div className="flex items-center gap-2 text-xs">
              <span className="px-2.5 py-1 rounded-full bg-rose-50 text-rose-700 font-semibold border border-rose-200">
                Overdue: {maturity.overdue_count}
              </span>
              <span className="px-2.5 py-1 rounded-full bg-amber-50 text-amber-700 font-semibold border border-amber-200">
                Upcoming: {maturity.upcoming_count}
              </span>
            </div>
          )}
        </div>

        {loading ? (
          <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center text-sm text-slate-400">
            Computing maturity projections...
          </div>
        ) : !maturity || combinedQueue.length === 0 ? (
          <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center">
            <BarChart3 className="w-8 h-8 text-slate-300 mx-auto mb-2" />
            <p className="text-sm font-medium text-slate-700">No instruments maturing within {withinDays} days</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {combinedQueue.map((item) => {
              const isExpanded = expandedItemId === item.id;
              const isOverdue = item.days_remaining < 0;
              return (
                <StudioCard
                  key={item.id}
                  bankName={item.bank_name}
                  theme={isOverdue ? 'rose' : item.days_remaining <= 30 ? 'amber' : 'indigo'}
                  badge={<StatusBadge status={item.status} />}
                  topRightBadge={
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold font-mono bg-white/15 text-white border border-white/20">
                      {item.days_remaining < 0
                        ? `${Math.abs(item.days_remaining)}d Overdue`
                        : `${item.days_remaining}d Left`}
                    </span>
                  }
                  icon={<Landmark className="w-5 h-5" />}
                  heroMetric={formatINR(item.principal_amount)}
                  heroLabel={item.fdr_number}
                  title={item.bank_name}
                  subtitle={`Portal Ref: ${item.reference_number}`}
                  metrics={[
                    { label: 'Maturity', value: formatDate(item.maturity_date), mono: true },
                    {
                      label: 'Horizon',
                      value:
                        item.days_remaining < 0
                          ? `${Math.abs(item.days_remaining)}d Past`
                          : `${item.days_remaining} Days`,
                      mono: true,
                    },
                  ]}
                  isExpanded={isExpanded}
                  onToggleExpand={() => setExpandedItemId(isExpanded ? null : item.id)}
                  footerActions={
                    <Link
                      to={`/fdrs/${item.id}`}
                      className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 hover:text-indigo-600 transition-colors"
                    >
                      <span>Workbench</span>
                      <ArrowUpRight className="w-3 h-3" />
                    </Link>
                  }
                >
                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                      <span className="text-[10px] font-bold uppercase text-slate-400 block">Instrument UUID</span>
                      <span className="font-mono font-semibold text-slate-800 mt-0.5 block truncate">{item.id}</span>
                    </div>
                    <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                      <span className="text-[10px] font-bold uppercase text-slate-400 block">Portal Reference</span>
                      <span className="font-mono font-semibold text-indigo-700 mt-0.5 block">{item.reference_number}</span>
                    </div>
                  </div>
                  <div className="flex items-center justify-end gap-2 pt-1">
                    <Link
                      to={`/fdrs/${item.id}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-500 transition-colors shadow-sm"
                    >
                      Open Scrutiny Workbench <ArrowUpRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </StudioCard>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
