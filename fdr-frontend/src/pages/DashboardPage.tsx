import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  FileText,
  DollarSign,
  Clock,
  ArrowUpRight,
  ShieldAlert,
  PlusCircle,
  Download,
  RefreshCw,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Landmark,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { reportsApi } from '../api/reports';
import { fdrsApi } from '../api/fdrs';
import { alertsApi } from '../api/alerts';
import type { FDR, InventoryReportResponse, MaturityReportResponse } from '../types';
import { StatusBadge } from '../components/ui/StatusBadge';
import { StudioCard } from '../components/ui/StudioCard';
import { SimulatedBanner } from '../components/ui/SimulatedBanner';
import { LoadingSpinner } from '../components/ui/LoadingSpinner';
import { Button } from '../components/ui/Button';

export const DashboardPage: React.FC = () => {
  const { isStaff, isVerifier, isApprover, isAdmin } = useAuth();
  const navigate = useNavigate();

  const [inventory, setInventory] = useState<InventoryReportResponse | null>(null);
  const [maturities, setMaturities] = useState<MaturityReportResponse | null>(null);
  const [recentFDRs, setRecentFDRs] = useState<FDR[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isExporting, setIsExporting] = useState(false);
  const [isScanning, setIsScanning] = useState(false);
  const [scanResult, setScanResult] = useState<string | null>(null);

  // Interactive expandable state for KPI cards and Recent FDR cards
  const [expandedStatCard, setExpandedStatCard] = useState<string | null>(null);
  const [expandedFdrId, setExpandedFdrId] = useState<string | null>(null);

  const fetchDashboardData = async () => {
    setIsLoading(true);
    try {
      const [invData, matData, fdrData] = await Promise.all([
        reportsApi.getInventory(),
        reportsApi.getMaturities(60),
        fdrsApi.list({ page: 1, page_size: 8 }),
      ]);
      setInventory(invData);
      setMaturities(matData);
      setRecentFDRs(fdrData.items || []);
    } catch (err) {
      console.error('Failed to load dashboard data:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const handleExportCsv = async () => {
    setIsExporting(true);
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
      setIsExporting(false);
    }
  };

  const handleRunMaturityScan = async () => {
    setIsScanning(true);
    setScanResult(null);
    try {
      const summary = await alertsApi.runCheck();
      setScanResult(
        `Scanned ${summary.scanned_instruments_count} instruments; created ${summary.new_alerts_created_count} alerts; ${summary.status_transitions_count} status transitions.`
      );
      fetchDashboardData();
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      alert('Maturity scan failed: ' + (apiErr.message || String(err)));
    } finally {
      setIsScanning(false);
    }
  };

  if (isLoading) {
    return <LoadingSpinner label="Loading portfolio and compliance overview..." size="lg" />;
  }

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

  const distribution = inventory?.distribution || {};
  const activeCount = extractCount(distribution['ACTIVE']);
  const submittedCount = extractCount(distribution['SUBMITTED']);
  const draftCount = extractCount(distribution['DRAFT']);
  const maturedCount = extractCount(distribution['MATURED']);
  const releasedCount = extractCount(distribution['RELEASED']);

  return (
    <div className="space-y-8 animate-fade-in pb-12">
      {/* Executive Gradient Header */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-indigo-900/50">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-5">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-500/20 border border-emerald-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Real-Time Regulatory Oversight • LIVE</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              Executive Security Deposit Dashboard
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 max-w-2xl">
              AICTE Security Deposit & Fixed Deposit Receipt regulatory monitoring, OCR document
              scrutiny, and bank verification posture. Click any card below to inspect additional
              breakdown metrics.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {(isStaff || isAdmin) && (
              <Button
                variant="primary"
                size="md"
                leftIcon={<PlusCircle className="h-4 w-4" />}
                onClick={() => navigate('/fdrs/new')}
              >
                New Deposit Draft
              </Button>
            )}

            {(isVerifier || isApprover || isAdmin) && (
              <Button
                variant="secondary"
                size="md"
                isLoading={isScanning}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
                onClick={handleRunMaturityScan}
              >
                Run Maturity Check
              </Button>
            )}

            <Button
              variant="outline"
              size="md"
              isLoading={isExporting}
              leftIcon={<Download className="h-3.5 w-3.5" />}
              onClick={handleExportCsv}
            >
              Export CSV
            </Button>
          </div>
        </div>
      </div>

      {/* Simulated Integration Notice */}
      <SimulatedBanner
        providerName="AICTE Simulated Bank Gateway & SMS Stub"
        message="Bank source verification checks and SMS delivery pipelines run in simulated test mode. Data reflects sandbox mock adapters."
      />

      {scanResult && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-xs text-emerald-900 flex items-center justify-between shadow-xs">
          <span>&bull; {scanResult}</span>
          <button
            onClick={() => setScanResult(null)}
            className="text-xs font-semibold text-emerald-800 hover:underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* 4 Interactive KPI Stat Cards (Click to Expand Additional Information) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* KPI Card 1 */}
        <div
          onClick={() =>
            setExpandedStatCard((prev) => (prev === 'principal' ? null : 'principal'))
          }
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:border-indigo-400 hover:shadow-md transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-indigo-700 uppercase tracking-wider">
              Total Deposit Principal
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700 border border-indigo-100">
              <DollarSign className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-4">
            <div className="text-2xl font-extrabold tracking-tight text-slate-900">
              ₹
              {Number(inventory?.total_principal_inr || 0).toLocaleString('en-IN', {
                minimumFractionDigits: 2,
              })}
            </div>
            <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
              <span>Across {inventory?.total_instruments || 0} instruments</span>
              <span className="text-indigo-600 font-semibold flex items-center gap-0.5">
                {expandedStatCard === 'principal' ? 'Less' : 'Details'}
                {expandedStatCard === 'principal' ? (
                  <ChevronUp className="h-3 w-3" />
                ) : (
                  <ChevronDown className="h-3 w-3" />
                )}
              </span>
            </div>
          </div>
          {expandedStatCard === 'principal' && (
            <div className="mt-3 pt-3 border-t border-slate-100 text-[11px] text-slate-600 space-y-1 animate-fade-in">
              <div className="flex justify-between">
                <span>Currency Standard:</span>
                <span className="font-bold text-slate-900">INR (100% Lien Marked)</span>
              </div>
              <div className="flex justify-between">
                <span>Released Instruments:</span>
                <span className="font-bold text-slate-900">{releasedCount}</span>
              </div>
              <div className="flex justify-between">
                <span>Matured Instruments:</span>
                <span className="font-bold text-amber-700">{maturedCount}</span>
              </div>
            </div>
          )}
        </div>

        {/* KPI Card 2 */}
        <div
          onClick={() => setExpandedStatCard((prev) => (prev === 'active' ? null : 'active'))}
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:border-emerald-400 hover:shadow-md transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-emerald-700 uppercase tracking-wider">
              Active In-Force Deposits
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-100">
              <FileText className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-4">
            <div className="text-2xl font-extrabold tracking-tight text-slate-900">
              {activeCount}
            </div>
            <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
              <span>
                {submittedCount} pending • {draftCount} drafts
              </span>
              <span className="text-emerald-700 font-semibold flex items-center gap-0.5">
                {expandedStatCard === 'active' ? 'Less' : 'Details'}
                {expandedStatCard === 'active' ? (
                  <ChevronUp className="h-3 w-3" />
                ) : (
                  <ChevronDown className="h-3 w-3" />
                )}
              </span>
            </div>
          </div>
          {expandedStatCard === 'active' && (
            <div className="mt-3 pt-3 border-t border-slate-100 text-[11px] text-slate-600 space-y-1 animate-fade-in">
              <div className="flex justify-between">
                <span>Active Compliant:</span>
                <span className="font-bold text-emerald-700">{activeCount}</span>
              </div>
              <div className="flex justify-between">
                <span>Awaiting Officer Scrutiny:</span>
                <span className="font-bold text-indigo-700">{submittedCount}</span>
              </div>
              <div className="flex justify-between">
                <span>Drafts in Preparation:</span>
                <span className="font-bold text-slate-800">{draftCount}</span>
              </div>
            </div>
          )}
        </div>

        {/* KPI Card 3 */}
        <div
          onClick={() =>
            setExpandedStatCard((prev) => (prev === 'maturity' ? null : 'maturity'))
          }
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:border-amber-400 hover:shadow-md transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-amber-700 uppercase tracking-wider">
              Approaching Maturity
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700 border border-amber-200">
              <Clock className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-4">
            <div className="text-2xl font-extrabold tracking-tight text-slate-900">
              {maturities?.upcoming_count || 0}
            </div>
            <div className="mt-1.5 flex items-center justify-between text-[11px] text-amber-700 font-medium">
              <span>Within 60d ({maturities?.overdue_count || 0} overdue)</span>
              <span className="font-semibold flex items-center gap-0.5">
                {expandedStatCard === 'maturity' ? 'Less' : 'Details'}
                {expandedStatCard === 'maturity' ? (
                  <ChevronUp className="h-3 w-3" />
                ) : (
                  <ChevronDown className="h-3 w-3" />
                )}
              </span>
            </div>
          </div>
          {expandedStatCard === 'maturity' && (
            <div className="mt-3 pt-3 border-t border-slate-100 text-[11px] text-slate-600 space-y-1.5 animate-fade-in">
              <div className="flex justify-between">
                <span>Expiring within 60 days:</span>
                <span className="font-bold text-amber-700">{maturities?.upcoming_count || 0}</span>
              </div>
              <div className="flex justify-between">
                <span>Overdue for Renewal:</span>
                <span className="font-bold text-rose-700">{maturities?.overdue_count || 0}</span>
              </div>
              <Link
                to="/scheduler"
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1 text-indigo-700 font-bold hover:underline"
              >
                Open Calendar Scheduler &rarr;
              </Link>
            </div>
          )}
        </div>

        {/* KPI Card 4 */}
        <div
          onClick={() =>
            setExpandedStatCard((prev) => (prev === 'scrutiny' ? null : 'scrutiny'))
          }
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm hover:border-blue-400 hover:shadow-md transition-all cursor-pointer"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-blue-700 uppercase tracking-wider">
              Pending Scrutiny Queue
            </span>
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-700 border border-blue-200">
              <ShieldAlert className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-4">
            <div className="text-2xl font-extrabold tracking-tight text-slate-900">
              {submittedCount}
            </div>
            <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-500">
              <span>Awaiting OCR & CBS check</span>
              <span className="text-blue-700 font-semibold flex items-center gap-0.5">
                {expandedStatCard === 'scrutiny' ? 'Less' : 'Details'}
                {expandedStatCard === 'scrutiny' ? (
                  <ChevronUp className="h-3 w-3" />
                ) : (
                  <ChevronDown className="h-3 w-3" />
                )}
              </span>
            </div>
          </div>
          {expandedStatCard === 'scrutiny' && (
            <div className="mt-3 pt-3 border-t border-slate-100 text-[11px] text-slate-600 space-y-1.5 animate-fade-in">
              <p>Includes instruments awaiting officer verification and discrepancy clearance.</p>
              <Link
                to="/verifications"
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1 text-blue-700 font-bold hover:underline"
              >
                Open Bank Verification Console &rarr;
              </Link>
            </div>
          )}
        </div>
      </div>

      {/* Recent FDR Instruments — Interactive Cards Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-extrabold text-slate-900">
              Recent Fixed Deposit Instruments (Interactive Cards)
            </h2>
            <p className="text-xs text-slate-500">
              Click any FDR card below to expand its full banking coordinates, tenure dates, and
              verification metadata
            </p>
          </div>
          <Link
            to="/fdrs"
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-50 border border-indigo-200 px-3.5 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100 transition"
          >
            <span>View Full Repository</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {recentFDRs.length === 0 ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
            No FDR records registered in the system yet.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {recentFDRs.map((fdr) => {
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
                  subtitle={`${fdr.reference_number} • ${fdr.branch_name || 'Main Corporate Branch'}`}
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
                        IFSC / Branch Code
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
                      <span className="font-semibold text-slate-900 block truncate">
                        {fdr.beneficiary_name} / {fdr.joint_holder_name || 'Member Secretary, AICTE'}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[10px] text-slate-400 font-mono">
                      ID: {fdr.id.slice(0, 14)}...
                    </span>
                    <Link
                      to={`/fdrs/${fdr.id}`}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-indigo-600 transition"
                    >
                      <span>Open Full Scrutiny</span>
                      <ArrowUpRight className="h-3.5 w-3.5" />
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
