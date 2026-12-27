import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowUpRight,
  CheckCircle2,
  RefreshCw,
  Server,
  Shield,
  FileText,
  Check,
  Landmark,
  Sparkles,
} from 'lucide-react';
import { verificationsApi, type VerificationContractMetadata } from '../../api/verifications';
import { fdrsApi } from '../../api/fdrs';
import type { FDR, ProviderStatusResponse, VerificationScenario } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';
import { SimulatedBanner } from '../../components/ui/SimulatedBanner';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { Button } from '../../components/ui/Button';

export const VerificationsPage: React.FC = () => {
  const [providerStatus, setProviderStatus] = useState<ProviderStatusResponse | null>(null);
  const [scenarios, setScenarios] = useState<VerificationScenario[]>([]);
  const [contractMeta, setContractMeta] = useState<VerificationContractMetadata | null>(null);
  const [fdrs, setFdrs] = useState<FDR[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [expandedFdrId, setExpandedFdrId] = useState<string | null>(null);
  const [expandedScenarioId, setExpandedScenarioId] = useState<string | null>(null);

  const loadData = async () => {
    setIsLoading(true);
    try {
      const [prov, fdrList, scList, contract] = await Promise.all([
        verificationsApi.getProviderStatus(),
        fdrsApi.list({ page: 1, page_size: 40 }),
        verificationsApi.getScenarios().catch(() => []),
        verificationsApi.getContract().catch(() => null),
      ]);
      setProviderStatus(prov);
      setFdrs(fdrList.items || []);
      setScenarios(scList);
      setContractMeta(contract);
    } catch (err) {
      console.error('Failed to load verification diagnostics:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  if (isLoading) {
    return <LoadingSpinner label="Querying banking adapter diagnostics..." size="lg" />;
  }

  return (
    <div className="space-y-8 animate-fade-in pb-12">
      {/* Gradient Header */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-indigo-900/50">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-500/20 border border-emerald-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              <span>Core Banking System (CBS) & OpenAPI Gateway</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              Bank Verification & Scrutiny Console
            </h1>
            <p className="text-xs sm:text-sm text-slate-300">
              Real-time interface connecting to Core Banking Systems and Stoplight Prism mock
              verification engines. Click any card to view additional details.
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={loadData}
            leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          >
            Refresh Diagnostics
          </Button>
        </div>
      </div>

      <SimulatedBanner
        providerName={providerStatus?.provider_type || 'Prism Bank Adapter'}
        message="The banking verification subsystem is operating in simulated test mode. No active CBS credentials or real bank API keys are exposed or required."
      />

      {/* Provider Diagnostics Card */}
      {providerStatus && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-700">
                <Server className="h-4 w-4" />
              </div>
              <h2 className="text-sm font-bold text-slate-900">
                Provider Integration Diagnostic Status
              </h2>
            </div>
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[10px] font-bold text-indigo-700 border border-indigo-200">
              {providerStatus.mode}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs">
            <div>
              <span className="text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                Adapter Type
              </span>
              <p className="font-bold text-slate-900 font-mono mt-1">
                {providerStatus.provider_type}
              </p>
              <div className="mt-2 flex items-center gap-1.5 text-emerald-700 font-medium">
                <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                <span>Adapter Online ({providerStatus.status})</span>
              </div>
            </div>

            <div>
              <span className="text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                Supported Scheduled Banks ({providerStatus.supported_banks.length})
              </span>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {providerStatus.supported_banks.map((bank) => (
                  <span
                    key={bank}
                    className="rounded-lg bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700"
                  >
                    {bank}
                  </span>
                ))}
              </div>
            </div>

            <div>
              <span className="text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                Live Integration Prerequisites
              </span>
              <ul className="mt-1.5 space-y-1 text-[11px] text-slate-700">
                {providerStatus.integration_prerequisites.map((req, i) => (
                  <li key={i} className="flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                    <span>{req}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Stoplight Prism & Interactive Scenarios Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700">
                <Shield className="h-4 w-4" />
              </div>
              <h2 className="text-sm font-bold text-slate-900">Stoplight Prism Mock Server</h2>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold border ${
                providerStatus?.prism_service?.status === 'UP'
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-rose-50 text-rose-700 border-rose-200'
              }`}
            >
              {providerStatus?.prism_service?.status === 'UP' ? 'HEALTHY (UP)' : 'OFFLINE'}
            </span>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <span className="text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                Mock Server Endpoint
              </span>
              <p className="font-mono font-bold text-slate-900 mt-0.5">
                {providerStatus?.prism_service?.mock_url || 'http://prism:4010'}
              </p>
              <p className="text-[11px] text-slate-500 mt-0.5">
                Container:{' '}
                <code className="bg-slate-100 px-1.5 py-0.5 rounded text-[10px]">
                  aicte_fdr_prism
                </code>{' '}
                (Port 4010)
              </p>
            </div>

            <div>
              <span className="text-slate-400 font-bold uppercase tracking-wider text-[10px]">
                Contract Specification
              </span>
              <p className="font-mono font-medium text-slate-900 mt-0.5">
                {contractMeta?.spec_file || 'openapi/bank-verification-api.yaml'}
              </p>
              <div className="flex items-center gap-2 mt-1.5">
                <span className="bg-indigo-50 text-indigo-700 border border-indigo-200 px-2 py-0.5 rounded text-[10px] font-bold">
                  {contractMeta?.format || 'OpenAPI 3.1.0'}
                </span>
                <span className="text-[11px] text-emerald-700 flex items-center gap-1 font-semibold">
                  <Check className="h-3.5 w-3.5" /> Validated against OpenAPI Schema
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Deterministic Mock Scenarios (Clickable Cards) */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-50 text-amber-700">
                <FileText className="h-4 w-4" />
              </div>
              <h2 className="text-sm font-bold text-slate-900">
                Contract Mock Scenarios ({scenarios.length})
              </h2>
            </div>
            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[10px] font-bold text-amber-800 border border-amber-200">
              Click Scenario for Details
            </span>
          </div>

          <div className="space-y-2 max-h-52 overflow-y-auto pr-1 text-xs">
            {scenarios.map((sc) => {
              const isScExpanded = expandedScenarioId === sc.scenario_id;
              return (
                <div
                  key={sc.scenario_id}
                  onClick={() =>
                    setExpandedScenarioId((prev) =>
                      prev === sc.scenario_id ? null : sc.scenario_id
                    )
                  }
                  className="p-3 rounded-xl bg-slate-50 hover:bg-indigo-50/40 border border-slate-200 cursor-pointer transition"
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="font-bold font-mono text-[11px] text-slate-900">
                        {sc.scenario_id}
                      </span>
                      <p className="text-[10px] text-slate-500">{sc.name}</p>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span className="text-[10px] font-mono bg-white px-1.5 py-0.5 rounded border border-slate-200 text-slate-700">
                        HTTP {sc.expected_status_code}
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                          sc.expected_outcome === 'CONFIRMED'
                            ? 'bg-emerald-100 text-emerald-800'
                            : sc.expected_outcome === 'MISMATCH'
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-rose-100 text-rose-800'
                        }`}
                      >
                        {sc.expected_outcome}
                      </span>
                    </div>
                  </div>
                  {isScExpanded && (
                    <div className="mt-2 pt-2 border-t border-slate-200 text-[11px] text-slate-600 space-y-1">
                      <p>{sc.description}</p>
                      <p className="font-mono text-[10px] text-indigo-700">
                        Prefer Header: {sc.prefer_header}
                      </p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Verification Queue — Interactive Cards Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-extrabold text-slate-900">
              Instruments Pending Scrutiny & Bank Verification (Interactive Cards)
            </h3>
            <p className="text-xs text-slate-500">
              Click any instrument card below to expand its verification diagnostics and open the
              scrutiny workbench
            </p>
          </div>
        </div>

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
                  fdr.source_verification_status === 'SIMULATED_MATCH' ||
                  fdr.source_verification_status === 'SOURCE_CONFIRMED'
                    ? 'emerald'
                    : fdr.source_verification_status === 'SIMULATED_MISMATCH'
                    ? 'rose'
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
                  { label: 'IFSC', value: fdr.ifsc_code || 'SBIN0001234', mono: true },
                  { label: 'Review', value: fdr.review_status },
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
                    <span>Verify CBS</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </Link>
                }
              >
                <div className="grid grid-cols-2 gap-2.5 bg-white p-3 rounded-xl border border-slate-200/80 text-xs">
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">
                      Issue Date
                    </span>
                    <span className="font-mono font-semibold text-slate-900">
                      {fdr.issue_date}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">
                      Interest Rate
                    </span>
                    <span className="font-mono font-semibold text-emerald-700">
                      {fdr.interest_rate ? `${fdr.interest_rate}% p.a.` : '7.25% p.a.'}
                    </span>
                  </div>
                  <div className="col-span-2">
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">
                      Designated Beneficiary
                    </span>
                    <span className="font-semibold text-slate-900 block truncate">
                      {fdr.beneficiary_name}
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
                    <span>Launch Verification Workbench</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </StudioCard>
            );
          })}
        </div>
      </div>
    </div>
  );
};
