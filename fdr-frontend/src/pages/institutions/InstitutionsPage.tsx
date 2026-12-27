import React, { useEffect, useState } from 'react';
import { Building2, RefreshCw, AlertTriangle, Plus, X, CheckCircle2, Mail, Phone, MapPin, Hash } from 'lucide-react';
import { institutionsApi } from '../../api/institutions';
import { useAuth } from '../../context/AuthContext';
import type { Institution } from '../../types';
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

export const InstitutionsPage: React.FC = () => {
  const { isAdmin } = useAuth();
  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [expandedInstId, setExpandedInstId] = useState<string | null>(null);

  // Create Institution Modal
  const [showCreateInst, setShowCreateInst] = useState(false);
  const [instForm, setInstForm] = useState({
    institution_code: '',
    institution_name: '',
    state: 'Maharashtra',
    contact_email: '',
    contact_phone: '+91-20-25507000',
    address: '',
  });
  const [submittingInst, setSubmittingInst] = useState(false);

  const loadInstitutions = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await institutionsApi.list({ limit: 200 });
      setInstitutions(res);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load institutions registry.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInstitutions();
  }, []);

  const handleCreateInstitution = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingInst(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const created = await institutionsApi.create(instForm);
      setSuccessMsg(`Institution "${created.institution_name}" (${created.institution_code}) registered.`);
      setShowCreateInst(false);
      setInstForm({
        institution_code: '',
        institution_name: '',
        state: 'Maharashtra',
        contact_email: '',
        contact_phone: '+91-20-25507000',
        address: '',
      });
      await loadInstitutions();
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to register institution.');
    } finally {
      setSubmittingInst(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Executive Header */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-2xl p-6 text-white shadow-lg border border-indigo-800/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/20 border border-indigo-400/30 text-indigo-200 text-xs font-semibold mb-2">
            <Building2 className="w-3.5 h-3.5" /> Technical Education Directory
          </div>
          <h1 className="text-2xl font-bold tracking-tight">Approved Institutions Registry</h1>
          <p className="text-sm text-slate-300 mt-1">
            Directory of AICTE-affiliated technical institutions and official communication channels. Click any institution card to inspect full contact and registration details.
          </p>
        </div>
        <div className="flex items-center gap-2.5 flex-wrap">
          {isAdmin && (
            <button
              onClick={() => setShowCreateInst(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-indigo-500 text-white text-xs font-bold hover:bg-indigo-400 transition-colors shadow-sm"
            >
              <Plus className="w-3.5 h-3.5" /> Register Institution
            </button>
          )}
          <button
            onClick={loadInstitutions}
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

      {successMsg && (
        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{successMsg}</span>
          </div>
          <button onClick={() => setSuccessMsg(null)} className="text-xs font-semibold underline">Dismiss</button>
        </div>
      )}

      <div className="flex items-center justify-between">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
          {institutions.length} AICTE-Approved Technical Institutions • Click any card for contact & channel details
        </span>
      </div>

      {loading ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center text-sm text-slate-400">
          Loading institution directory...
        </div>
      ) : institutions.length === 0 ? (
        <div className="p-12 bg-white rounded-2xl border border-slate-200/80 text-center">
          <Building2 className="w-8 h-8 text-slate-300 mx-auto mb-2" />
          <p className="text-sm font-medium text-slate-700">No institutions registered</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {institutions.map((inst) => {
            const isExpanded = expandedInstId === inst.id;
            return (
              <StudioCard
                key={inst.id}
                visualMode="college"
                collegeName={inst.institution_name}
                collegeCode={inst.institution_code}
                theme={inst.is_active ? 'indigo' : 'slate'}
                badge={<StatusBadge status={inst.is_active ? 'ACTIVE' : 'INACTIVE'} />}
                topRightBadge={
                  <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-white/90 bg-white/15 px-2 py-0.5 rounded border border-white/20">
                    <MapPin className="w-3 h-3" /> {inst.state || 'India'}
                  </span>
                }
                icon={<Building2 className="w-5 h-5" />}
                heroMetric={inst.institution_code}
                heroLabel="AICTE Permanent Code"
                title={inst.institution_name}
                subtitle={inst.contact_email || 'Official Technical Institution'}
                metrics={[
                  { label: 'Phone', value: inst.contact_phone || 'N/A', mono: true },
                  { label: 'Registered', value: formatDate(inst.created_at), mono: true },
                ]}
                isExpanded={isExpanded}
                onToggleExpand={() => setExpandedInstId(isExpanded ? null : inst.id)}
              >
                <div className="grid grid-cols-1 gap-2.5 text-xs">
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1">
                      <Mail className="w-3 h-3 text-indigo-500" /> Official Email Channel
                    </span>
                    <span className="font-semibold text-slate-800 mt-0.5 block break-all">
                      {inst.contact_email || 'N/A'}
                    </span>
                  </div>
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1">
                      <Phone className="w-3 h-3 text-emerald-500" /> Official SMS / Phone
                    </span>
                    <span className="font-mono font-semibold text-slate-800 mt-0.5 block">
                      {inst.contact_phone || 'N/A'}
                    </span>
                  </div>
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                    <span className="text-[10px] font-bold uppercase text-slate-400 flex items-center gap-1">
                      <Hash className="w-3 h-3 text-indigo-500" /> Institution UUID
                    </span>
                    <span className="font-mono text-[11px] text-slate-700 mt-0.5 block truncate">{inst.id}</span>
                  </div>
                </div>
                {inst.address && (
                  <div className="bg-white p-2.5 rounded-xl border border-slate-200/80 text-xs">
                    <span className="text-[10px] font-bold uppercase text-slate-400 block">Campus Address</span>
                    <span className="text-slate-700 mt-0.5 block">{inst.address}</span>
                  </div>
                )}
              </StudioCard>
            );
          })}
        </div>
      )}

      {/* Register Institution Modal */}
      {showCreateInst && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900">Register Technical Institution</h3>
              <button onClick={() => setShowCreateInst(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-4 h-4" />
              </button>
            </div>
            <form onSubmit={handleCreateInstitution} className="p-6 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">AICTE Permanent ID / Code</label>
                <input
                  type="text"
                  required
                  placeholder="AICTE-INST-026"
                  value={instForm.institution_code}
                  onChange={(e) => setInstForm({ ...instForm, institution_code: e.target.value })}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Institution Full Name</label>
                <input
                  type="text"
                  required
                  placeholder="National Institute of Technology..."
                  value={instForm.institution_name}
                  onChange={(e) => setInstForm({ ...instForm, institution_name: e.target.value })}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">State</label>
                  <input
                    type="text"
                    required
                    value={instForm.state}
                    onChange={(e) => setInstForm({ ...instForm, state: e.target.value })}
                    className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Contact Phone</label>
                  <input
                    type="text"
                    required
                    value={instForm.contact_phone}
                    onChange={(e) => setInstForm({ ...instForm, contact_phone: e.target.value })}
                    className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Official Contact Email</label>
                <input
                  type="email"
                  required
                  placeholder="registrar@inst.edu.example.org"
                  value={instForm.contact_email}
                  onChange={(e) => setInstForm({ ...instForm, contact_email: e.target.value })}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Campus Address</label>
                <input
                  type="text"
                  placeholder="Sector 12, Academic Zone..."
                  value={instForm.address}
                  onChange={(e) => setInstForm({ ...instForm, address: e.target.value })}
                  className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateInst(false)}
                  className="px-3.5 py-2 rounded-lg border border-slate-200 text-xs font-semibold text-slate-600"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingInst}
                  className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
                >
                  {submittingInst ? 'Saving...' : 'Register'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
