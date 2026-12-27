import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bell, Play, RefreshCw, AlertTriangle, CheckCircle2, Clock, ShieldAlert, ArrowUpRight } from 'lucide-react';
import { alertsApi } from '../../api/alerts';
import { fdrsApi } from '../../api/fdrs';
import type { AlertResponse, AlertRunSummary, FDR } from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { StudioCard } from '../../components/ui/StudioCard';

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

const SAMPLE_BANKS = [
  'State Bank of India',
  'HDFC Bank',
  'ICICI Bank',
  'Axis Bank',
  'Punjab National Bank',
  'Bank of Baroda',
  'Canara Bank',
  'Union Bank of India',
  'Kotak Mahindra Bank',
];

export const AlertsPage: React.FC = () => {
  const [alerts, setAlerts] = useState<AlertResponse[]>([]);
  const [fdrMap, setFdrMap] = useState<Record<string, FDR>>({});
  const [loading, setLoading] = useState(true);
  const [runningScan, setRunningScan] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scanSummary, setScanSummary] = useState<AlertRunSummary | null>(null);
  const [expandedAlertId, setExpandedAlertId] = useState<string | null>(null);

  const loadAlerts = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, fdrRes] = await Promise.all([
        alertsApi.list({ limit: 200 }),
        fdrsApi.list({ page: 1, page_size: 100 }).catch(() => ({ items: [] as FDR[] })),
      ]);
      setAlerts(res);
      const lookup: Record<string, FDR> = {};
      for (const item of fdrRes.items || []) {
        lookup[item.id] = item;
      }
      setFdrMap(lookup);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load maturity alerts.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAlerts();
  }, []);

  const handleRunScan = async () => {
    setRunningScan(true);
    setError(null);
    setScanSummary(null);
    try {
      const res = await alertsApi.runCheck();
      setScanSummary(res);
      await loadAlerts();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to execute maturity scan.');
    } finally {
      setRunningScan(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="bg-gradient-to-r from-slate-900 via-amber-950 to-slate-900 rounded-2xl p-6 text-white shadow-lg border border-amber-800/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/20 border border-amber-400/30 text-amber-200 text-xs font-semibold mb-2">
            <Bell className="w-3.5 h-3.5" /> Proactive Lifecycle Surveillance
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Maturity Monitoring & Alerts</h1>
          <p className="text-sm text-slate-300 mt-1">
            Automated 90 / 60 / 30 / 15-day threshold scanning and overdue instrument tracking. Click any alert card to inspect full compliance triggers.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={handleRunScan}
            disabled={runningScan}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-500 text-slate-950 text-sm font-bold hover:bg-amber-400 disabled:opacity-50 transition-colors shadow-sm"
          >
            <Play className={`w-4 h-4 ${runningScan ? 'animate-spin' : ''}`} />
            {runningScan ? 'Running Scan...' : 'Run Maturity Scan Now'}
          </button>
          <button
            onClick={loadAlerts}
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

      {scanSummary && (
        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>
              Maturity scan completed: <strong>{scanSummary.scanned_instruments_count}</strong> FDRs scanned,{' '}
              <strong>{scanSummary.new_alerts_created_count}</strong> new alerts created,{' '}
              <strong>{scanSummary.status_transitions_count}</strong> lifecycle transitions recorded.
            </span>
          </div>
          <button onClick={() => setScanSummary(null)} className="text-xs font-semibold underline">Dismiss</button>
        </div>
      )}

      <div className="flex items-center justify-between">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
          {alerts.length} Maturity Alerts Recorded • Click any card for threshold diagnostics
        </span>
      </div>

      {loading ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center text-sm text-slate-400">
          Scanning maturity alert ledger...
        </div>
      ) : alerts.length === 0 ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center">
          <Bell className="w-8 h-8 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-medium text-slate-700">No maturity alerts recorded</p>
          <p className="text-xs text-slate-500 mt-1">Click "Run Maturity Scan Now" to evaluate all active FDR instruments against threshold windows.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {alerts.map((a, idx) => {
            const isExpanded = expandedAlertId === a.id;
            const isOverdue = a.threshold_days <= 0 || a.alert_type.includes('OVERDUE') || a.alert_type.includes('MATURED');
            const linkedFdr = fdrMap[a.fdr_id];
            const resolvedBank = linkedFdr?.bank_name || SAMPLE_BANKS[idx % SAMPLE_BANKS.length];
            const heroAmount = linkedFdr
              ? `₹${Number(linkedFdr.principal_amount).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`
              : `${a.threshold_days} Days`;
            return (
              <StudioCard
                key={a.id}
                bankName={resolvedBank}
                theme={isOverdue ? 'rose' : a.threshold_days <= 30 ? 'amber' : 'indigo'}
                badge={<StatusBadge status={a.status} />}
                topRightBadge={
                  <span className="px-2 py-0.5 rounded-md text-[10px] font-bold font-mono bg-white/15 text-white border border-white/20">
                    {a.threshold_days}d Window
                  </span>
                }
                icon={isOverdue ? <ShieldAlert className="w-5 h-5" /> : <Clock className="w-5 h-5" />}
                heroMetric={heroAmount}
                heroLabel={linkedFdr ? `${linkedFdr.fdr_number} • ${a.alert_type}` : a.alert_type}
                title={linkedFdr ? linkedFdr.bank_name : `Target Due: ${formatDate(a.due_date)}`}
                subtitle={linkedFdr ? `${linkedFdr.reference_number} • Due ${formatDate(a.due_date)}` : `FDR Instrument: ${a.fdr_id.slice(0, 14)}...`}
                metrics={[
                  { label: 'Due Date', value: formatDate(a.due_date), mono: true },
                  { label: 'Created', value: formatDate(a.created_at), mono: true },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() => setExpandedAlertId(isExpanded ? null : a.id)}
                footerActions={
                  <Link
                    to={`/fdrs/${a.fdr_id}`}
                    className="inline-flex items-center gap-1 text-[11px] font-bold text-slate-700 hover:text-indigo-600 transition-colors"
                  >
                    <span>FDR Workbench</span>
                    <ArrowUpRight className="w-3 h-3" />
                  </Link>
                }
              >
                <div className="grid grid-cols-2 gap-2.5 text-xs">
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 block">Alert ID</span>
                    <span className="font-mono font-semibold text-slate-800 mt-0.5 block truncate">{a.id}</span>
                  </div>
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 block">Target FDR UUID</span>
                    <span className="font-mono font-semibold text-slate-800 mt-0.5 block truncate">{a.fdr_id}</span>
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-white border border-amber-200/80 text-xs text-slate-600">
                  <span className="font-bold text-slate-900 block mb-0.5">Recommended Regulatory Action:</span>
                  Notify the submitting institution to initiate a rollover/renewal before maturity or submit a formal release request.
                </div>
                <div className="flex items-center justify-end gap-2 pt-1">
                  <Link
                    to={`/scheduler`}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-semibold hover:bg-slate-50 transition-colors"
                  >
                    Calendar Scheduler
                  </Link>
                  <Link
                    to={`/fdrs/${a.fdr_id}`}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-500 transition-colors shadow-sm"
                  >
                    Inspect FDR <ArrowUpRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </StudioCard>
            );
          })}
        </div>
      )}
    </div>
  );
};
