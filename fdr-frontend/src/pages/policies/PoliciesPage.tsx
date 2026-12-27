import React, { useState, useEffect } from 'react';
import {
  Scale,
  ShieldCheck,
  ShieldAlert,
  Play,
  RotateCcw,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileCode,
  Plus,
  Search,
  History,
  Activity,
  Layers,
  UserCheck,
  Check,
  X,
  RefreshCw,
  Pencil,
  Sparkles,
} from 'lucide-react';
import { policiesApi } from '../../api/policies';
import { fdrsApi } from '../../api/fdrs';
import type { FDR } from '../../types';
import type {
  Policy,
  PolicyVersion,
  PolicyCategory,
  PolicyEvaluationLog,
  OPAHealthResponse,
  RuleItem,
} from '../../api/policies';
import { useAuth } from '../../context/AuthContext';
import { StudioCard } from '../../components/ui/StudioCard';

const FIELD_SUGGESTIONS: Record<PolicyCategory, string[]> = {
  FDR_SUBMISSION: ['amount', 'bank_name', 'document_count', 'actor_role', 'issue_date', 'maturity_date'],
  DOCUMENT_SCRUTINY: ['ocr_confidence', 'discrepancy_count', 'document_type', 'is_tampered', 'is_expired'],
  BANK_VERIFICATION: ['bank_code', 'ifsc_code', 'amount', 'sfms_verified', 'api_verification_status'],
  RELEASE_APPROVAL: ['fdr_amount', 'actor_role', 'open_critical_discrepancies_count', 'document_count', 'fdr_status'],
  FINANCIAL_THRESHOLD: ['amount', 'institution_type', 'cumulative_exposure', 'risk_tier'],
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

export const PoliciesPage: React.FC = () => {
  const { user, isApprover, isAdmin, isVerifier } = useAuth();

  const [activeTab, setActiveTab] = useState<'policies' | 'logs'>('policies');
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [logs, setLogs] = useState<PolicyEvaluationLog[]>([]);
  const [health, setHealth] = useState<OPAHealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [healthLoading, setHealthLoading] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [expandedPolicyId, setExpandedPolicyId] = useState<string | null>(null);
  const [expandedLogId, setExpandedLogId] = useState<string | null>(null);

  // Modals state
  const [selectedPolicy, setSelectedPolicy] = useState<Policy | null>(null);
  const [policyVersions, setPolicyVersions] = useState<PolicyVersion[]>([]);
  const [showVersionsModal, setShowVersionsModal] = useState(false);
  const [showRegoModal, setShowRegoModal] = useState(false);
  const [activeRegoCode, setActiveRegoCode] = useState('');

  // Builder Modal
  const [showBuilderModal, setShowBuilderModal] = useState(false);
  const [builderMode, setBuilderMode] = useState<'create' | 'edit'>('create');
  const [builderPolicyId, setBuilderPolicyId] = useState<string | null>(null);
  const [builderCode, setBuilderCode] = useState('');
  const [builderName, setBuilderName] = useState('');
  const [builderDesc, setBuilderDesc] = useState('');
  const [builderCategory, setBuilderCategory] = useState<PolicyCategory>('FDR_SUBMISSION');
  const [builderDefaultDecision, setBuilderDefaultDecision] = useState<'ALLOW' | 'DENY'>('ALLOW');
  const [builderRules, setBuilderRules] = useState<RuleItem[]>([]);
  const [builderError, setBuilderError] = useState<string | null>(null);
  const [builderSubmitting, setBuilderSubmitting] = useState(false);

  // Sandbox Test Modal
  const [showTestModal, setShowTestModal] = useState(false);
  const [testPolicy, setTestPolicy] = useState<Policy | null>(null);
  const [testInputJson, setTestInputJson] = useState('{\n  "amount": 25000,\n  "bank_name": "State Bank of India"\n}');
  const [testResult, setTestResult] = useState<any>(null);
  const [testLoading, setTestLoading] = useState(false);
  const [testError, setTestError] = useState<string | null>(null);
  const [availableFdrs, setAvailableFdrs] = useState<FDR[]>([]);
  const [selectedFdrId, setSelectedFdrId] = useState<string>('');

  // Review / Approval Modal
  const [showReviewModal, setShowReviewModal] = useState(false);
  const [reviewVersion, setReviewVersion] = useState<PolicyVersion | null>(null);
  const [rejectionReason, setRejectionReason] = useState('');
  const [reviewSubmitting, setReviewSubmitting] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);

  // Rollback Modal
  const [showRollbackModal, setShowRollbackModal] = useState(false);
  const [rollbackPolicyTarget, setRollbackPolicyTarget] = useState<Policy | null>(null);
  const [rollbackVersionNum, setRollbackVersionNum] = useState<number>(1);
  const [rollbackReason, setRollbackReason] = useState('');
  const [rollbackSubmitting, setRollbackSubmitting] = useState(false);
  const [rollbackError, setRollbackError] = useState<string | null>(null);

  const fetchHealth = async () => {
    try {
      setHealthLoading(true);
      const res = await policiesApi.getHealth();
      setHealth(res);
    } catch (e) {
      console.error('Failed to fetch OPA health:', e);
    } finally {
      setHealthLoading(false);
    }
  };

  const fetchPolicies = async () => {
    try {
      setLoading(true);
      const res = await policiesApi.list({
        category: selectedCategory !== 'ALL' ? selectedCategory : undefined,
        search: searchQuery || undefined,
      });
      setPolicies(res.items);
    } catch (e) {
      console.error('Failed to fetch policies:', e);
    } finally {
      setLoading(false);
    }
  };

  const fetchLogs = async () => {
    try {
      const res = await policiesApi.getLogs({ limit: 50 });
      setLogs(res);
    } catch (e) {
      console.error('Failed to fetch evaluation logs:', e);
    }
  };

  useEffect(() => {
    fetchHealth();
    fetchPolicies();
    fetchLogs();
  }, [selectedCategory, searchQuery]);

  // Open Builder for New Policy
  const handleOpenCreate = () => {
    setBuilderMode('create');
    setBuilderPolicyId(null);
    setBuilderCode('POL-SUB-001');
    setBuilderName('Minimum Deposit & Permitted Banks Rule');
    setBuilderDesc('Mandates minimum principal amount of 50,000 INR and verifies bank legitimacy.');
    setBuilderCategory('FDR_SUBMISSION');
    setBuilderDefaultDecision('ALLOW');
    setBuilderRules([
      {
        rule_id: 'R1',
        description: 'Enforce minimum deposit floor',
        action: 'DENY',
        reason_code: 'AMOUNT_BELOW_MINIMUM',
        message: 'Principal amount must be at least 50,000 INR',
        logical_operator: 'AND',
        conditions: [
          {
            field: 'amount',
            operator: 'LESS_THAN',
            value: 50000,
          },
        ],
      },
    ]);
    setBuilderError(null);
    setShowBuilderModal(true);
  };

  // Open Builder to Edit Existing Policy Draft
  const handleOpenEdit = (p: Policy) => {
    setBuilderMode('edit');
    setBuilderPolicyId(p.id);
    setBuilderCode(p.code);
    setBuilderName(p.name);
    setBuilderDesc(p.description || '');
    setBuilderCategory(p.category);
    const existingRules = p.active_version?.rules || { default_decision: 'ALLOW', rules: [] };
    setBuilderDefaultDecision(existingRules.default_decision || 'ALLOW');
    setBuilderRules(existingRules.rules || []);
    setBuilderError(null);
    setShowBuilderModal(true);
  };

  // Save Rule in Builder
  const handleSavePolicy = async (andActivate = false) => {
    try {
      setBuilderSubmitting(true);
      setBuilderError(null);

      let savedPolicyId = builderPolicyId;
      let targetVersionId: string | null = null;

      if (builderMode === 'create') {
        const created = await policiesApi.create({
          code: builderCode,
          name: builderName,
          category: builderCategory,
          description: builderDesc,
          rules: {
            default_decision: builderDefaultDecision,
            rules: builderRules,
          },
        });
        savedPolicyId = created.id;
        const vers = await policiesApi.getVersions(created.id);
        if (vers && vers.length > 0) {
          targetVersionId = vers[0].id;
        }
      } else if (builderPolicyId) {
        const updatedVersion = await policiesApi.update(builderPolicyId, {
          name: builderName,
          description: builderDesc,
          rules: {
            default_decision: builderDefaultDecision,
            rules: builderRules,
          },
        });
        targetVersionId = updatedVersion.id;
      }

      if (andActivate && savedPolicyId && targetVersionId) {
        await policiesApi.activate(savedPolicyId, targetVersionId, 'Direct promotion and activation by authoring officer');
      }

      setShowBuilderModal(false);
      await fetchPolicies();
      await fetchHealth();
    } catch (e: any) {
      setBuilderError(e.message || 'Failed to save policy');
    } finally {
      setBuilderSubmitting(false);
    }
  };

  // Open Versions Modal
  const handleOpenVersions = async (p: Policy) => {
    try {
      setSelectedPolicy(p);
      const vers = await policiesApi.getVersions(p.id);
      setPolicyVersions(vers);
      setShowVersionsModal(true);
    } catch (e) {
      console.error('Failed to load policy versions:', e);
    }
  };

  // Open Test Modal with Preloaded Real FDR Instruments
  const handleOpenTest = async (p: Policy) => {
    setTestPolicy(p);
    setTestResult(null);
    setTestError(null);
    setSelectedFdrId('');

    // Initial sample JSON according to category
    if (p.category === 'BANK_VERIFICATION') {
      setTestInputJson(JSON.stringify({
        bank_code: "SBIN",
        ifsc_code: "SBIN0001234",
        amount: 2500000,
        sfms_verified: true,
        api_verification_status: "MATCH",
        tenure_months: 60
      }, null, 2));
    } else if (p.category === 'DOCUMENT_SCRUTINY') {
      setTestInputJson(JSON.stringify({
        ocr_confidence: 0.95,
        discrepancy_count: 0,
        document_type: "FDR_RECEIPT",
        is_tampered: false,
        is_expired: false,
        amount: 2500000
      }, null, 2));
    } else if (p.category === 'RELEASE_APPROVAL') {
      setTestInputJson(JSON.stringify({
        fdr_amount: 100000,
        actor_role: 'APPROVAL_OFFICER',
        open_critical_discrepancies_count: 0,
        document_count: 2,
        fdr_status: 'ACTIVE'
      }, null, 2));
    } else {
      setTestInputJson(JSON.stringify({
        amount: 2500000,
        bank_name: 'State Bank of India',
        actor_role: 'INSTITUTION_STAFF',
        tenure_months: 60,
        joint_with_aicte: true,
        open_critical_discrepancies_count: 0
      }, null, 2));
    }

    setShowTestModal(true);

    try {
      const resp = await fdrsApi.list({ page: 1, page_size: 15 });
      setAvailableFdrs(resp.items || []);
    } catch (e) {
      console.warn('Could not fetch FDR list for OPA test modal:', e);
    }
  };

  const handleSelectFdrForTest = (fdrId: string) => {
    setSelectedFdrId(fdrId);
    const chosen = availableFdrs.find((f) => f.id === fdrId);
    if (!chosen) return;

    if (testPolicy?.category === 'BANK_VERIFICATION') {
      setTestInputJson(JSON.stringify({
        bank_code: chosen.bank_name?.toLowerCase().includes('sbi') ? 'SBIN' : 'HDFC',
        ifsc_code: chosen.ifsc_code || 'SBIN0001234',
        amount: Number(chosen.principal_amount),
        sfms_verified: true,
        api_verification_status: "MATCH",
        tenure_months: 36
      }, null, 2));
    } else if (testPolicy?.category === 'DOCUMENT_SCRUTINY') {
      setTestInputJson(JSON.stringify({
        ocr_confidence: 0.94,
        discrepancy_count: 0,
        document_type: "FDR_RECEIPT",
        is_tampered: false,
        is_expired: false,
        amount: Number(chosen.principal_amount)
      }, null, 2));
    } else {
      setTestInputJson(JSON.stringify({
        amount: Number(chosen.principal_amount),
        bank_name: chosen.bank_name,
        fdr_number: chosen.fdr_number,
        tenure_months: 36,
        joint_with_aicte: Boolean(chosen.joint_holder_name),
        status: chosen.status,
        document_count: 2,
        open_critical_discrepancies_count: 0
      }, null, 2));
    }
  };

  const handleRunTest = async () => {
    if (!testPolicy) return;
    try {
      setTestLoading(true);
      setTestError(null);
      const parsedInput = JSON.parse(testInputJson);
      const res = await policiesApi.testSandbox(testPolicy.id, {
        sample_input: parsedInput,
      });
      setTestResult(res);
    } catch (e: any) {
      setTestError(e.message || 'Sandbox evaluation failed');
    } finally {
      setTestLoading(false);
    }
  };

  // Submit for Approval
  const handleSubmitForApproval = async (policyId: string, versionId: string) => {
    try {
      await policiesApi.submit(policyId, versionId);
      fetchPolicies();
      if (selectedPolicy) handleOpenVersions(selectedPolicy);
    } catch (e: any) {
      alert(e.message || 'Submission failed');
    }
  };

  // Open Review Modal
  const handleOpenReview = (v: PolicyVersion) => {
    setReviewVersion(v);
    setRejectionReason('');
    setReviewError(null);
    setShowReviewModal(true);
  };

  // Execute Review
  const handleReviewAction = async (approved: boolean) => {
    if (!reviewVersion) return;
    try {
      setReviewSubmitting(true);
      setReviewError(null);
      await policiesApi.review(reviewVersion.policy_id, reviewVersion.id, approved, rejectionReason || undefined);
      setShowReviewModal(false);
      fetchPolicies();
      if (selectedPolicy) handleOpenVersions(selectedPolicy);
    } catch (e: any) {
      setReviewError(e.message || 'Review action failed');
    } finally {
      setReviewSubmitting(false);
    }
  };

  // Activate Version
  const handleActivate = async (policyId: string, versionId: string) => {
    if (!confirm('Are you sure you want to activate this version in the live OPA engine?')) return;
    try {
      await policiesApi.activate(policyId, versionId);
      fetchPolicies();
      fetchHealth();
      if (selectedPolicy) handleOpenVersions(selectedPolicy);
    } catch (e: any) {
      alert(e.message || 'Activation failed');
    }
  };

  // Open Rollback Modal
  const handleOpenRollback = (p: Policy) => {
    setRollbackPolicyTarget(p);
    setRollbackVersionNum(p.active_version ? Math.max(1, p.active_version.version_number - 1) : 1);
    setRollbackReason('');
    setRollbackError(null);
    setShowRollbackModal(true);
  };

  const handleExecuteRollback = async () => {
    if (!rollbackPolicyTarget) return;
    try {
      setRollbackSubmitting(true);
      setRollbackError(null);
      await policiesApi.rollback(rollbackPolicyTarget.id, rollbackVersionNum, rollbackReason);
      setShowRollbackModal(false);
      fetchPolicies();
      fetchHealth();
    } catch (e: any) {
      setRollbackError(e.message || 'Rollback failed');
    } finally {
      setRollbackSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner: OPA Engine Live Status */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 rounded-2xl p-6 text-white shadow-xl border border-indigo-800/50">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div className="space-y-2">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-indigo-600/30 border border-indigo-500/40 rounded-xl backdrop-blur-md">
                <Scale className="w-6 h-6 text-indigo-400" />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-tight">Open Policy Agent (OPA) Governance</h1>
                <p className="text-slate-400 text-sm">
                  Decentralized declarative policy engine for AICTE security deposits, scrutiny, and approvals.
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            {/* OPA Health Pill */}
            <div className="bg-slate-800/80 border border-slate-700 rounded-xl p-3 px-4 flex items-center gap-3 backdrop-blur-md">
              <div className="relative">
                <div
                  className={`w-3 h-3 rounded-full ${
                    health?.status === 'healthy' ? 'bg-emerald-400' : 'bg-rose-500'
                  }`}
                />
                {health?.status === 'healthy' && (
                  <div className="absolute inset-0 w-3 h-3 rounded-full bg-emerald-400 animate-ping opacity-75" />
                )}
              </div>
              <div>
                <div className="text-xs text-slate-400 font-medium">OPA Engine Status</div>
                <div className="text-sm font-semibold capitalize text-slate-200">
                  {health?.status === 'healthy' ? 'Online & Healthy' : health?.status || 'Connecting...'}
                </div>
              </div>
            </div>

            {/* Latency Pill */}
            <div className="bg-slate-800/80 border border-slate-700 rounded-xl p-3 px-4 flex items-center gap-3">
              <Activity className="w-4 h-4 text-cyan-400" />
              <div>
                <div className="text-xs text-slate-400 font-medium">Evaluation Latency</div>
                <div className="text-sm font-semibold text-slate-200">{health?.latency_ms ?? '--'} ms</div>
              </div>
            </div>

            {/* Security Guard Mode */}
            <div className="bg-slate-800/80 border border-slate-700 rounded-xl p-3 px-4 flex items-center gap-3">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              <div>
                <div className="text-xs text-slate-400 font-medium">Security Stance</div>
                <div className="text-sm font-semibold text-emerald-400">FAIL-CLOSED (Strict)</div>
              </div>
            </div>

            <button
              onClick={fetchHealth}
              disabled={healthLoading}
              className="p-3 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl border border-slate-700 transition"
              title="Refresh Engine Health"
            >
              <RefreshCw className={`w-4 h-4 ${healthLoading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
      </div>

      {/* Tabs & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 pb-4">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setActiveTab('policies')}
            className={`px-4 py-2 rounded-lg font-medium text-sm transition ${
              activeTab === 'policies'
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
            }`}
          >
            <Layers className="w-4 h-4 inline-block mr-2" />
            Active Policies & Rules
          </button>
          <button
            onClick={() => setActiveTab('logs')}
            className={`px-4 py-2 rounded-lg font-medium text-sm transition ${
              activeTab === 'logs'
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
            }`}
          >
            <History className="w-4 h-4 inline-block mr-2" />
            OPA Evaluation Logs
          </button>
        </div>

        <button
          onClick={handleOpenCreate}
          className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold rounded-lg shadow-md transition shadow-indigo-200"
        >
          <Plus className="w-4 h-4" />
          + Author New Policy Rule
        </button>
      </div>

      {activeTab === 'policies' && (
        <>
          {/* Filters Bar */}
          <div className="flex flex-col md:flex-row gap-4 items-center justify-between bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
            <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
              {['ALL', 'FDR_SUBMISSION', 'DOCUMENT_SCRUTINY', 'BANK_VERIFICATION', 'RELEASE_APPROVAL', 'FINANCIAL_THRESHOLD'].map(
                (cat) => (
                  <button
                    key={cat}
                    onClick={() => setSelectedCategory(cat)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      selectedCategory === cat
                        ? 'bg-indigo-100 text-indigo-700 font-semibold'
                        : 'text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {cat.replace('_', ' ')}
                  </button>
                )
              )}
            </div>

            <div className="relative w-full md:w-72">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="text"
                placeholder="Search policy code, title..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-4 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          {/* Interactive Policies Cards Grid */}
          <div>
            {loading ? (
              <div className="p-12 bg-white rounded-2xl border border-slate-200 text-center text-slate-400">
                Loading policies...
              </div>
            ) : policies.length === 0 ? (
              <div className="p-12 bg-white rounded-2xl border border-slate-200 text-center text-slate-500">
                <Scale className="w-12 h-12 text-slate-300 mx-auto mb-3" />
                <p className="font-medium">No policies found matching current filters.</p>
                <p className="text-sm text-slate-400 mt-1">Author a new policy to enforce OPA governance.</p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                {policies.map((p, idx) => {
                  const isExpanded = expandedPolicyId === p.id;
                  const ruleList = p.active_version?.rules?.rules || [];
                  return (
                    <StudioCard
                      key={p.id}
                      bankName={CUSTODIAN_BANKS[idx % CUSTODIAN_BANKS.length]}
                      theme={p.status === 'ACTIVE' ? 'indigo' : p.status === 'SUBMITTED' ? 'amber' : 'slate'}
                      badge={
                        <span className="px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-white/15 text-white border border-white/20">
                          {p.category}
                        </span>
                      }
                      topRightBadge={
                        <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-400/20 text-emerald-200 border border-emerald-400/30">
                          {p.status}
                        </span>
                      }
                      icon={<Scale className="w-5 h-5" />}
                      heroMetric={p.code}
                      heroLabel={
                        p.active_version ? `Active Version v${p.active_version.version_number}` : 'Draft Policy'
                      }
                      title={p.name}
                      subtitle={p.description || 'OPA Rego Declarative Compliance Policy'}
                      metrics={[
                        { label: 'Rules', value: `${ruleList.length} Rule(s)`, mono: true },
                        { label: 'Revisions', value: `${p.versions_count} Rev(s)`, mono: true },
                      ]}
                      isExpanded={isExpanded}
                      onToggleExpand={() => setExpandedPolicyId(isExpanded ? null : p.id)}
                      footerActions={
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <button
                            onClick={() => handleOpenEdit(p)}
                            className="px-2.5 py-1 text-[11px] font-bold text-slate-800 bg-slate-100 hover:bg-slate-200 rounded-md border border-slate-300 flex items-center gap-1 transition"
                            title="Edit & Author Policy Rules"
                          >
                            <Pencil className="w-3 h-3 text-indigo-600" /> Edit Rules
                          </button>
                          <button
                            onClick={() => handleOpenTest(p)}
                            className="px-2.5 py-1 text-[11px] font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded-md border border-indigo-200 flex items-center gap-1 transition"
                            title="Analyze FDR against Policy Rules"
                          >
                            <Play className="w-3 h-3" /> Analyze FDR
                          </button>
                          {p.active_version && p.status !== 'ACTIVE' && (
                            <button
                              onClick={() => handleActivate(p.id, p.active_version!.id)}
                              className="px-2 py-1 text-[11px] font-bold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 rounded-md border border-emerald-300 flex items-center gap-1 transition"
                              title="Sync and Activate in Live OPA"
                            >
                              <ShieldCheck className="w-3 h-3" /> Activate
                            </button>
                          )}
                          {p.active_version && (
                            <button
                              onClick={() => {
                                setActiveRegoCode(p.active_version!.rego_code);
                                setShowRegoModal(true);
                              }}
                              className="px-2 py-1 text-[11px] font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md border border-slate-200 flex items-center gap-1 transition"
                            >
                              <FileCode className="w-3 h-3" /> Rego
                            </button>
                          )}
                          <button
                            onClick={() => handleOpenVersions(p)}
                            className="px-2 py-1 text-[11px] font-bold text-slate-700 bg-white hover:bg-slate-50 rounded-md border border-slate-200 flex items-center gap-1 transition"
                          >
                            <History className="w-3 h-3" /> {p.versions_count}v
                          </button>
                        </div>
                      }
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-950">
                          Declarative Policy Rules & Conditions
                        </span>
                        <span className="text-[11px] font-mono font-semibold text-slate-600">
                          Default: {p.active_version?.rules?.default_decision || 'ALLOW'}
                        </span>
                      </div>

                      {ruleList.length === 0 ? (
                        <div className="text-xs text-slate-500 italic bg-white p-3 rounded-xl border border-slate-200">
                          No rules defined in active version.
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {ruleList.map((r, idx) => (
                            <div key={idx} className="bg-white p-3 rounded-xl border border-slate-200/80 text-xs space-y-1">
                              <div className="flex items-center justify-between">
                                <span className="font-mono font-bold text-slate-900">
                                  [{r.rule_id}] {r.reason_code}
                                </span>
                                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                  r.action === 'DENY'
                                    ? 'bg-rose-100 text-rose-800'
                                    : r.action === 'REQUIRE_REVIEW'
                                    ? 'bg-amber-100 text-amber-800'
                                    : 'bg-emerald-100 text-emerald-800'
                                }`}>
                                  {r.action}
                                </span>
                              </div>
                              <p className="text-slate-600">{r.message}</p>
                              {r.conditions && r.conditions.length > 0 && (
                                <div className="pt-1 flex flex-wrap gap-1.5">
                                  {r.conditions.map((c, cIdx) => (
                                    <span key={cIdx} className="font-mono text-[10px] bg-slate-100 text-slate-700 px-2 py-0.5 rounded border border-slate-200">
                                      {c.field} {c.operator} {JSON.stringify(c.value)}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )}

                      <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-200 mt-2">
                        <button
                          onClick={() => handleOpenEdit(p)}
                          className="px-3.5 py-1.5 text-xs font-bold text-slate-800 bg-white hover:bg-slate-100 rounded-lg border border-slate-300 flex items-center gap-1.5 transition shadow-xs"
                        >
                          <Pencil className="w-3.5 h-3.5 text-indigo-600" />
                          Edit / Modify Rules
                        </button>
                        {p.active_version && (
                          <button
                            onClick={() => handleActivate(p.id, p.active_version!.id)}
                            className="px-3.5 py-1.5 text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-xs flex items-center gap-1.5 transition"
                          >
                            <ShieldCheck className="w-3.5 h-3.5" />
                            Sync & Activate to Live OPA
                          </button>
                        )}
                        {p.versions_count > 1 && (
                          <button
                            onClick={() => handleOpenRollback(p)}
                            className="px-3 py-1.5 text-xs font-semibold text-amber-700 bg-amber-50 hover:bg-amber-100 rounded-lg border border-amber-200 flex items-center gap-1 transition"
                          >
                            <RotateCcw className="w-3 h-3" /> Rollback
                          </button>
                        )}
                      </div>
                    </StudioCard>
                  );
                })}
              </div>
            )}
          </div>
        </>
      )}

      {/* Evaluation Logs Tab (Studio Cards) */}
      {activeTab === 'logs' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs flex items-center justify-between">
            <div>
              <h3 className="font-bold text-slate-900 text-sm">Real-time OPA Decision Stream</h3>
              <p className="text-xs text-slate-500">Click any evaluation card to inspect reason codes and latency metrics</p>
            </div>
            <button
              onClick={fetchLogs}
              className="px-3.5 py-2 text-xs font-semibold text-indigo-600 bg-indigo-50 hover:bg-indigo-100 rounded-xl border border-indigo-200 flex items-center gap-1.5"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh Stream
            </button>
          </div>

          {logs.length === 0 ? (
            <div className="p-12 bg-white rounded-2xl border border-slate-200 text-center text-slate-400">
              No evaluation logs recorded yet.
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {logs.map((log, idx) => {
                const isExpanded = expandedLogId === log.id;
                return (
                  <StudioCard
                    key={log.id}
                    bankName={CUSTODIAN_BANKS[idx % CUSTODIAN_BANKS.length]}
                    theme={
                      log.decision === 'ALLOW'
                        ? 'emerald'
                        : log.decision === 'REQUIRE_REVIEW'
                        ? 'amber'
                        : 'rose'
                    }
                    badge={
                      <span className="px-2 py-0.5 rounded font-mono text-[10px] font-bold bg-white/15 text-white border border-white/20">
                        {log.category}
                      </span>
                    }
                    topRightBadge={
                      <span className="font-mono text-[10px] font-bold text-white/90 bg-white/10 px-2 py-0.5 rounded">
                        {log.latency_ms.toFixed(1)} ms
                      </span>
                    }
                    icon={
                      log.decision === 'ALLOW' ? (
                        <CheckCircle2 className="w-5 h-5" />
                      ) : log.decision === 'REQUIRE_REVIEW' ? (
                        <AlertTriangle className="w-5 h-5" />
                      ) : (
                        <XCircle className="w-5 h-5" />
                      )
                    }
                    heroMetric={log.decision}
                    heroLabel={log.action}
                    title={`${log.target_type}: ${log.target_id ? log.target_id.slice(0, 12) : 'System'}`}
                    subtitle={new Date(log.created_at).toLocaleString()}
                    metrics={[
                      { label: 'Violations', value: `${log.reason_codes.length} Code(s)`, mono: true },
                      { label: 'Latency', value: `${log.latency_ms.toFixed(2)} ms`, mono: true },
                    ]}
                    isExpanded={isExpanded}
                    onToggleExpand={() => setExpandedLogId(isExpanded ? null : log.id)}
                  >
                    <div className="grid grid-cols-2 gap-2.5 text-xs">
                      <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                        <span className="text-[10px] font-bold uppercase text-slate-400 block">Evaluation Log ID</span>
                        <span className="font-mono text-[11px] font-semibold text-slate-800 truncate block">{log.id}</span>
                      </div>
                      <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                        <span className="text-[10px] font-bold uppercase text-slate-400 block">Target UUID</span>
                        <span className="font-mono text-[11px] font-semibold text-slate-800 truncate block">{log.target_id || 'N/A'}</span>
                      </div>
                    </div>
                    <div className="bg-white p-3 rounded-xl border border-slate-200/80 text-xs">
                      <span className="text-[10px] font-bold uppercase text-slate-400 block mb-1">Triggered Reason Codes</span>
                      {log.reason_codes.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {log.reason_codes.map((rc, i) => (
                            <span
                              key={i}
                              className="text-[11px] font-mono bg-rose-50 text-rose-700 border border-rose-200 px-2 py-0.5 rounded font-semibold"
                            >
                              {rc}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-xs text-emerald-700 font-medium">All policy assertions passed (Zero violations)</span>
                      )}
                    </div>
                  </StudioCard>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Visual Rule Builder Modal */}
      {showBuilderModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[90vh] flex flex-col overflow-hidden border border-slate-200">
            <div className="p-6 border-b border-slate-200 flex items-center justify-between bg-slate-50">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  {builderMode === 'create' ? 'Author New OPA Policy' : `Edit Policy Draft: ${builderCode}`}
                </h3>
                <p className="text-xs text-slate-500">
                  Typed condition builder compiled to deterministic, injection-safe Rego v1 code.
                </p>
              </div>
              <button
                onClick={() => setShowBuilderModal(false)}
                className="p-2 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6 flex-1">
              {builderError && (
                <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                  {builderError}
                </div>
              )}

              {/* Basic Metadata */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Policy Code *</label>
                  <input
                    type="text"
                    disabled={builderMode === 'edit'}
                    value={builderCode}
                    onChange={(e) => setBuilderCode(e.target.value.toUpperCase())}
                    className="w-full text-sm font-mono p-2.5 border border-slate-300 rounded-lg bg-slate-50 disabled:opacity-60"
                  />
                </div>
                <div className="md:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Policy Title *</label>
                  <input
                    type="text"
                    value={builderName}
                    onChange={(e) => setBuilderName(e.target.value)}
                    className="w-full text-sm p-2.5 border border-slate-300 rounded-lg"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Category *</label>
                  <select
                    disabled={builderMode === 'edit'}
                    value={builderCategory}
                    onChange={(e) => setBuilderCategory(e.target.value as PolicyCategory)}
                    className="w-full text-sm p-2.5 border border-slate-300 rounded-lg bg-slate-50 disabled:opacity-60"
                  >
                    <option value="FDR_SUBMISSION">FDR Submission</option>
                    <option value="DOCUMENT_SCRUTINY">Document Scrutiny</option>
                    <option value="BANK_VERIFICATION">Bank Verification</option>
                    <option value="RELEASE_APPROVAL">Release Approval</option>
                    <option value="FINANCIAL_THRESHOLD">Financial Threshold</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Default Fallback Decision</label>
                  <select
                    value={builderDefaultDecision}
                    onChange={(e) => setBuilderDefaultDecision(e.target.value as 'ALLOW' | 'DENY')}
                    className="w-full text-sm p-2.5 border border-slate-300 rounded-lg"
                  >
                    <option value="ALLOW">ALLOW (Permissive if no rule triggers)</option>
                    <option value="DENY">DENY (Strict whitelist - require explicit allow)</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Description & Purpose</label>
                <textarea
                  rows={2}
                  value={builderDesc}
                  onChange={(e) => setBuilderDesc(e.target.value)}
                  className="w-full text-sm p-2.5 border border-slate-300 rounded-lg"
                  placeholder="Explain why this policy rule is enforced..."
                />
              </div>

              {/* Rules List */}
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                  <h4 className="font-bold text-sm text-slate-800 flex items-center gap-2">
                    <Scale className="w-4 h-4 text-indigo-600" />
                    Structured Condition Rules ({builderRules.length})
                  </h4>
                  <button
                    type="button"
                    onClick={() => {
                      setBuilderRules([
                        ...builderRules,
                        {
                          rule_id: `R${builderRules.length + 1}`,
                          action: 'DENY',
                          reason_code: 'NEW_CONDITION',
                          message: 'Rule violation',
                          logical_operator: 'AND',
                          conditions: [{ field: 'amount', operator: 'LESS_THAN', value: 50000 }],
                        },
                      ]);
                    }}
                    className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Add Rule Block
                  </button>
                </div>

                {builderRules.map((rule, rIdx) => (
                  <div key={rIdx} className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
                      <div className="flex items-center gap-3">
                        <span className="font-mono text-xs font-bold text-slate-700 bg-slate-200 px-2 py-0.5 rounded">
                          {rule.rule_id || `R${rIdx + 1}`}
                        </span>
                        <div className="flex items-center gap-2">
                          <label className="text-xs font-medium text-slate-600">Action Outcome:</label>
                          <select
                            value={rule.action}
                            onChange={(e) => {
                              const updated = [...builderRules];
                              updated[rIdx].action = e.target.value as any;
                              setBuilderRules(updated);
                            }}
                            className={`text-xs font-bold px-2 py-1 rounded border ${
                              rule.action === 'DENY'
                                ? 'bg-rose-50 border-rose-300 text-rose-700'
                                : rule.action === 'REQUIRE_REVIEW'
                                ? 'bg-amber-50 border-amber-300 text-amber-700'
                                : 'bg-emerald-50 border-emerald-300 text-emerald-700'
                            }`}
                          >
                            <option value="DENY">DENY</option>
                            <option value="REQUIRE_REVIEW">REQUIRE REVIEW</option>
                            <option value="ALLOW">ALLOW</option>
                          </select>
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => {
                          setBuilderRules(builderRules.filter((_, idx) => idx !== rIdx));
                        }}
                        className="text-xs text-rose-600 hover:text-rose-800 hover:underline"
                      >
                        Remove Rule
                      </button>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <div>
                        <label className="block text-[11px] font-semibold text-slate-600 mb-1">Reason Code</label>
                        <input
                          type="text"
                          value={rule.reason_code}
                          onChange={(e) => {
                            const updated = [...builderRules];
                            updated[rIdx].reason_code = e.target.value.toUpperCase();
                            setBuilderRules(updated);
                          }}
                          className="w-full text-xs font-mono p-2 border border-slate-300 rounded bg-white"
                          placeholder="e.g. AMOUNT_BELOW_MINIMUM"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] font-semibold text-slate-600 mb-1">Officer / User Message</label>
                        <input
                          type="text"
                          value={rule.message}
                          onChange={(e) => {
                            const updated = [...builderRules];
                            updated[rIdx].message = e.target.value;
                            setBuilderRules(updated);
                          }}
                          className="w-full text-xs p-2 border border-slate-300 rounded bg-white"
                          placeholder="e.g. Deposit amount is below 50,000 INR"
                        />
                      </div>
                    </div>

                    {/* Conditions */}
                    <div className="space-y-2">
                      <div className="flex items-center justify-between text-xs text-slate-500">
                        <span>Predicates (Logical {rule.logical_operator || 'AND'}):</span>
                        <button
                          type="button"
                          onClick={() => {
                            const updated = [...builderRules];
                            updated[rIdx].conditions.push({
                              field: 'amount',
                              operator: 'EQUALS',
                              value: '',
                            });
                            setBuilderRules(updated);
                          }}
                          className="text-[11px] text-indigo-600 hover:underline"
                        >
                          + Add Condition
                        </button>
                      </div>

                      {rule.conditions.map((cond, cIdx) => (
                        <div key={cIdx} className="flex flex-wrap md:flex-nowrap items-center gap-2 bg-white p-2.5 rounded-lg border border-slate-200">
                          {/* Field */}
                          <div className="w-full md:w-1/3">
                            <input
                              type="text"
                              list={`field-suggs-${rIdx}`}
                              value={cond.field}
                              onChange={(e) => {
                                const updated = [...builderRules];
                                updated[rIdx].conditions[cIdx].field = e.target.value;
                                setBuilderRules(updated);
                              }}
                              className="w-full text-xs font-mono p-1.5 border border-slate-300 rounded"
                              placeholder="Field, e.g. amount"
                            />
                            <datalist id={`field-suggs-${rIdx}`}>
                              {(FIELD_SUGGESTIONS[builderCategory] || []).map((f) => (
                                <option key={f} value={f} />
                              ))}
                            </datalist>
                          </div>

                          {/* Operator */}
                          <div className="w-full md:w-1/3">
                            <select
                              value={cond.operator}
                              onChange={(e) => {
                                const updated = [...builderRules];
                                updated[rIdx].conditions[cIdx].operator = e.target.value as any;
                                setBuilderRules(updated);
                              }}
                              className="w-full text-xs p-1.5 border border-slate-300 rounded bg-white"
                            >
                              <option value="EQUALS">== (EQUALS)</option>
                              <option value="NOT_EQUALS">!= (NOT EQUALS)</option>
                              <option value="GREATER_THAN">&gt; (GREATER THAN)</option>
                              <option value="GREATER_THAN_OR_EQUAL">&gt;= (GREATER OR EQUAL)</option>
                              <option value="LESS_THAN">&lt; (LESS THAN)</option>
                              <option value="LESS_THAN_OR_EQUAL">&lt;= (LESS OR EQUAL)</option>
                              <option value="IN">IN (List of items)</option>
                              <option value="NOT_IN">NOT IN (List of items)</option>
                              <option value="CONTAINS">CONTAINS (Substring)</option>
                            </select>
                          </div>

                          {/* Value */}
                          <div className="w-full md:w-1/3 flex items-center gap-2">
                            <input
                              type="text"
                              value={cond.value}
                              onChange={(e) => {
                                const updated = [...builderRules];
                                updated[rIdx].conditions[cIdx].value = e.target.value;
                                setBuilderRules(updated);
                              }}
                              className="w-full text-xs p-1.5 border border-slate-300 rounded"
                              placeholder="Target value"
                            />
                            {rule.conditions.length > 1 && (
                              <button
                                type="button"
                                onClick={() => {
                                  const updated = [...builderRules];
                                  updated[rIdx].conditions = updated[rIdx].conditions.filter((_, idx) => idx !== cIdx);
                                  setBuilderRules(updated);
                                }}
                                className="p-1 text-slate-400 hover:text-rose-600"
                              >
                                <X className="w-3.5 h-3.5" />
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="p-4 border-t border-slate-200 bg-slate-50 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowBuilderModal(false)}
                className="px-4 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleSavePolicy(false)}
                disabled={builderSubmitting}
                className="px-4 py-2 text-xs font-semibold text-slate-800 bg-slate-100 hover:bg-slate-200 border border-slate-300 rounded-xl shadow-xs disabled:opacity-60 flex items-center gap-2"
              >
                {builderSubmitting && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
                {builderMode === 'create' ? 'Save Policy Draft' : 'Save Revision Draft'}
              </button>
              <button
                type="button"
                onClick={() => handleSavePolicy(true)}
                disabled={builderSubmitting}
                className="px-5 py-2 text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl shadow-md disabled:opacity-60 flex items-center gap-2"
              >
                {builderSubmitting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
                Save & Activate to Live OPA
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Rego Code View Modal */}
      {showRegoModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[85vh] flex flex-col overflow-hidden border border-slate-200">
            <div className="p-5 border-b border-slate-200 flex items-center justify-between bg-slate-50">
              <div className="flex items-center gap-2">
                <FileCode className="w-5 h-5 text-indigo-600" />
                <h3 className="font-bold text-slate-900 text-sm">Compiled Rego v1 Module</h3>
              </div>
              <button onClick={() => setShowRegoModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4 overflow-y-auto flex-1 bg-slate-950 font-mono text-xs text-emerald-400 whitespace-pre">
              {activeRegoCode}
            </div>
            <div className="p-3 border-t border-slate-200 bg-slate-50 text-right">
              <button
                onClick={() => setShowRegoModal(false)}
                className="px-4 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Interactive Sandbox Test Modal */}
      {showTestModal && testPolicy && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-3xl w-full max-h-[90vh] flex flex-col overflow-hidden border border-slate-200">
            <div className="p-5 border-b border-slate-200 flex items-center justify-between bg-slate-50">
              <div>
                <h3 className="font-bold text-slate-900 text-base flex items-center gap-2">
                  <Play className="w-4 h-4 text-indigo-600" />
                  OPA Policy Evaluator & FDR Instrument Analysis: {testPolicy.code}
                </h3>
                <p className="text-xs text-slate-500">
                  Tests declarative rules against live OPA engine sandbox using simulated payloads or live FDR instruments from the database.
                </p>
              </div>
              <button onClick={() => setShowTestModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-4 flex-1">
              {testError && (
                <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                  {testError}
                </div>
              )}

              {/* Quick Load Real FDR Instrument from Database */}
              {availableFdrs.length > 0 && (
                <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
                      Load Real FDR Instrument from Database
                    </span>
                    <span className="text-[11px] text-slate-500 font-mono">
                      {availableFdrs.length} FDRs Available
                    </span>
                  </div>
                  <select
                    value={selectedFdrId}
                    onChange={(e) => handleSelectFdrForTest(e.target.value)}
                    className="w-full text-xs font-semibold text-slate-800 bg-white border border-slate-300 rounded-lg p-2 focus:ring-1 focus:ring-indigo-500 cursor-pointer"
                  >
                    <option value="">-- Choose an active FDR to analyze against this policy --</option>
                    {availableFdrs.map((fdr) => (
                      <option key={fdr.id} value={fdr.id}>
                        {fdr.fdr_number} • {fdr.bank_name} • ₹{Number(fdr.principal_amount).toLocaleString('en-IN')} ({fdr.status})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Preconfigured Test Scenarios */}
              <div className="space-y-1.5">
                <span className="text-xs font-semibold text-slate-700 block">
                  Quick Scenario Presets:
                </span>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFdrId('');
                      setTestInputJson(JSON.stringify({
                        amount: 2500000,
                        bank_name: "State Bank of India",
                        bank_code: "SBIN",
                        tenure_months: 60,
                        joint_with_aicte: true,
                        sfms_verified: true,
                        api_verification_status: "MATCH",
                        document_count: 2,
                        open_critical_discrepancies_count: 0
                      }, null, 2));
                    }}
                    className="px-2.5 py-1 text-[11px] font-bold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 rounded-lg border border-emerald-200 transition"
                  >
                    ✓ Compliant FDR (₹25L SBI)
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFdrId('');
                      setTestInputJson(JSON.stringify({
                        amount: 25000,
                        bank_name: "State Bank of India",
                        bank_code: "SBIN",
                        tenure_months: 60,
                        joint_with_aicte: true,
                        sfms_verified: true,
                        api_verification_status: "MATCH",
                        document_count: 1,
                        open_critical_discrepancies_count: 0
                      }, null, 2));
                    }}
                    className="px-2.5 py-1 text-[11px] font-bold text-rose-800 bg-rose-50 hover:bg-rose-100 rounded-lg border border-rose-200 transition"
                  >
                    ✗ Low Deposit (&lt; ₹50k Violation)
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFdrId('');
                      setTestInputJson(JSON.stringify({
                        amount: 1000000,
                        bank_name: "Cooperative Rural Bank",
                        bank_code: "CRBL",
                        tenure_months: 24,
                        joint_with_aicte: false,
                        sfms_verified: false,
                        api_verification_status: "MATCH",
                        document_count: 1,
                        open_critical_discrepancies_count: 0
                      }, null, 2));
                    }}
                    className="px-2.5 py-1 text-[11px] font-bold text-amber-800 bg-amber-50 hover:bg-amber-100 rounded-lg border border-amber-200 transition"
                  >
                    ✗ Unapproved Non-Custodian Bank
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFdrId('');
                      setTestInputJson(JSON.stringify({
                        amount: 1500000,
                        bank_name: "HDFC Bank",
                        bank_code: "HDFC",
                        tenure_months: 12,
                        joint_with_aicte: true,
                        sfms_verified: false,
                        api_verification_status: "DISCREPANCY",
                        document_count: 1,
                        open_critical_discrepancies_count: 2,
                        is_tampered: true
                      }, null, 2));
                    }}
                    className="px-2.5 py-1 text-[11px] font-bold text-purple-800 bg-purple-50 hover:bg-purple-100 rounded-lg border border-purple-200 transition"
                  >
                    ⚠ Discrepancy / Scrutiny Flagged
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Active OPA Evaluation Payload ({`{ input: ... }`})
                </label>
                <textarea
                  rows={6}
                  value={testInputJson}
                  onChange={(e) => setTestInputJson(e.target.value)}
                  className="w-full text-xs font-mono p-3 border border-slate-300 rounded-lg bg-slate-900 text-slate-100"
                />
              </div>

              {testResult && (
                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
                  {/* Big Verdict Banner */}
                  <div
                    className={`p-3 rounded-lg border flex items-center justify-between ${
                      testResult.result?.decision === 'allow'
                        ? 'bg-emerald-50 border-emerald-300 text-emerald-950'
                        : testResult.result?.decision === 'require_review'
                        ? 'bg-amber-50 border-amber-300 text-amber-950'
                        : 'bg-rose-50 border-rose-300 text-rose-950'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      {testResult.result?.decision === 'allow' ? (
                        <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                      ) : testResult.result?.decision === 'require_review' ? (
                        <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
                      ) : (
                        <XCircle className="w-5 h-5 text-rose-600 shrink-0" />
                      )}
                      <div>
                        <span className="font-bold text-xs uppercase tracking-wider block">
                          VERDICT: {testResult.result?.decision?.toUpperCase()}
                        </span>
                        <span className="text-[11px] opacity-80">
                          {testResult.result?.decision === 'allow'
                            ? 'All declarative rule assertions passed. Instrument is compliant.'
                            : testResult.result?.decision === 'require_review'
                            ? 'Manual scrutiny review is required by Verification Officer.'
                            : 'Policy violation detected. Instrument non-compliant.'}
                        </span>
                      </div>
                    </div>
                    <span
                      className={`px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider font-mono ${
                        testResult.result?.decision === 'allow'
                          ? 'bg-emerald-200 text-emerald-900'
                          : testResult.result?.decision === 'require_review'
                          ? 'bg-amber-200 text-amber-900'
                          : 'bg-rose-200 text-rose-900'
                      }`}
                    >
                      {testResult.result?.decision?.toUpperCase()}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
                    <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold">Execution Latency</span>
                      <span className="font-mono font-bold text-slate-800 text-sm">
                        {testResult.result?.latency_ms?.toFixed(2)} ms
                      </span>
                    </div>
                    <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold">OPA Sandbox Package</span>
                      <span className="font-mono text-slate-800 text-[11px] truncate block" title={testResult.package}>
                        {testResult.package || 'fdrpravah.sandbox'}
                      </span>
                    </div>
                    <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                      <span className="text-slate-400 block text-[10px] uppercase font-bold">Allowed Boolean</span>
                      <span className={`font-mono font-bold text-xs ${testResult.result?.allowed ? 'text-emerald-700' : 'text-rose-700'}`}>
                        {String(testResult.result?.allowed).toUpperCase()}
                      </span>
                    </div>
                  </div>

                  {testResult.result?.reason_codes?.length > 0 ? (
                    <div>
                      <span className="text-xs font-semibold text-slate-700 block mb-1">Triggered Violations & Reasons:</span>
                      <div className="flex flex-wrap gap-1.5">
                        {testResult.result.reason_codes.map((rc: string, i: number) => (
                          <span
                            key={i}
                            className="text-xs font-mono font-bold bg-rose-50 text-rose-700 border border-rose-300 px-2 py-0.5 rounded shadow-xs"
                          >
                            {rc}
                          </span>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div className="text-xs text-emerald-700 font-semibold flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Zero policy violations triggered. All assertions satisfied.
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="p-4 border-t border-slate-200 bg-slate-50 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowTestModal(false)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-100"
              >
                Close
              </button>
              <button
                type="button"
                onClick={handleRunTest}
                disabled={testLoading}
                className="px-5 py-2 text-xs font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm flex items-center gap-2"
              >
                {testLoading && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
                Analyze FDR Against OPA
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Policy Versions & History Modal */}
      {showVersionsModal && selectedPolicy && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[85vh] flex flex-col overflow-hidden border border-slate-200">
            <div className="p-5 border-b border-slate-200 flex items-center justify-between bg-slate-50">
              <div>
                <h3 className="font-bold text-slate-900 text-base">
                  Audit History: {selectedPolicy.code} ({selectedPolicy.name})
                </h3>
                <p className="text-xs text-slate-500">Immutable revision records with Separation of Duties tracking.</p>
              </div>
              <button onClick={() => setShowVersionsModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-4 flex-1">
              <div className="space-y-3">
                {policyVersions.map((v) => (
                  <div
                    key={v.id}
                    className={`p-4 rounded-xl border transition ${
                      v.status === 'ACTIVE'
                        ? 'border-emerald-300 bg-emerald-50/40 shadow-sm'
                        : 'border-slate-200 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-sm font-bold text-slate-900">v{v.version_number}</span>
                          <span
                            className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                              v.status === 'ACTIVE'
                                ? 'bg-emerald-100 text-emerald-800'
                                : v.status === 'APPROVED'
                                ? 'bg-blue-100 text-blue-800'
                                : v.status === 'SUBMITTED'
                                ? 'bg-amber-100 text-amber-800'
                                : v.status === 'SUPERSEDED'
                                ? 'bg-slate-200 text-slate-700'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {v.status}
                          </span>
                        </div>
                        <div className="text-xs text-slate-500 mt-1">
                          Author: <span className="font-medium text-slate-700">{v.creator_name || 'System'}</span> •
                          Created: {new Date(v.created_at).toLocaleString()}
                        </div>
                        {v.approver_name && (
                          <div className="text-xs text-emerald-700 mt-0.5 flex items-center gap-1">
                            <Check className="w-3 h-3" /> Approved by {v.approver_name}
                          </div>
                        )}
                        {v.change_summary && (
                          <div className="text-xs text-slate-600 mt-1 italic">"{v.change_summary}"</div>
                        )}
                      </div>

                      {/* Version Action Buttons */}
                      <div className="flex flex-wrap items-center gap-2">
                        {/* View Rego */}
                        <button
                          onClick={() => {
                            setActiveRegoCode(v.rego_code);
                            setShowRegoModal(true);
                          }}
                          className="px-2.5 py-1 text-xs text-slate-600 bg-slate-100 hover:bg-slate-200 rounded border border-slate-300"
                        >
                          View Rego
                        </button>

                        {/* Submit draft */}
                        {(v.status === 'DRAFT' || v.status === 'VALIDATED') && (isApprover || isAdmin || isVerifier) && (
                          <button
                            onClick={() => handleSubmitForApproval(selectedPolicy.id, v.id)}
                            className="px-2.5 py-1 text-xs font-medium text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded border border-indigo-200"
                          >
                            Submit for Review
                          </button>
                        )}

                        {/* Review Submitted (SoD Enforced) */}
                        {v.status === 'SUBMITTED' && (isApprover || isAdmin) && (
                          <button
                            onClick={() => handleOpenReview(v)}
                            className="px-2.5 py-1 text-xs font-semibold text-white bg-indigo-600 hover:bg-indigo-700 rounded shadow-sm"
                          >
                            Review Proposal
                          </button>
                        )}

                        {/* Activate Approved */}
                        {v.status === 'APPROVED' && (isApprover || isAdmin) && (
                          <button
                            onClick={() => handleActivate(selectedPolicy.id, v.id)}
                            className="px-2.5 py-1 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded shadow-sm"
                          >
                            Activate in OPA
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="p-4 border-t border-slate-200 bg-slate-50 text-right">
              <button
                onClick={() => setShowVersionsModal(false)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-100"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Review & Separation of Duties Modal */}
      {showReviewModal && reviewVersion && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden border border-slate-200">
            <div className="p-5 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <UserCheck className="w-5 h-5 text-indigo-600" />
                <h3 className="font-bold text-slate-900 text-sm">Review Policy Proposal v{reviewVersion.version_number}</h3>
              </div>
              <button onClick={() => setShowReviewModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              {reviewError && (
                <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                  {reviewError}
                </div>
              )}

              {/* Separation of Duties Warning */}
              {user?.id === reviewVersion.created_by ? (
                <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-3">
                  <ShieldAlert className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
                  <div className="text-xs text-amber-800 space-y-1">
                    <p className="font-bold">Separation of Duties (SoD) Active</p>
                    <p>
                      You are the designated author of revision v{reviewVersion.version_number}. Per AICTE governance rules,
                      you cannot approve your own policy. A different Approval Officer or System Admin must review this proposal.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="p-3 bg-indigo-50 border border-indigo-200 rounded-xl text-xs text-indigo-800">
                  Separation of Duties verified. You are evaluating a proposal authored by {reviewVersion.creator_name || 'an authorized officer'}.
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Rejection Reason (Required if rejecting, min 5 chars)
                </label>
                <textarea
                  rows={2}
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                  className="w-full text-xs p-2.5 border border-slate-300 rounded-lg"
                  placeholder="Provide feedback on why this policy rule is rejected..."
                />
              </div>
            </div>

            <div className="p-4 border-t border-slate-200 bg-slate-50 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowReviewModal(false)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleReviewAction(false)}
                disabled={reviewSubmitting || rejectionReason.trim().length < 5}
                className="px-4 py-2 text-xs font-medium text-rose-700 bg-rose-50 hover:bg-rose-100 border border-rose-200 rounded-lg disabled:opacity-50"
              >
                Reject Proposal
              </button>
              <button
                type="button"
                onClick={() => handleReviewAction(true)}
                disabled={reviewSubmitting || user?.id === reviewVersion.created_by}
                className="px-5 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-sm disabled:opacity-40"
              >
                Approve Proposal
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Controlled Rollback Modal */}
      {showRollbackModal && rollbackPolicyTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full overflow-hidden border border-slate-200">
            <div className="p-5 border-b border-slate-200 bg-slate-50 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <RotateCcw className="w-5 h-5 text-amber-600" />
                <h3 className="font-bold text-slate-900 text-sm">Controlled Policy Rollback</h3>
              </div>
              <button onClick={() => setShowRollbackModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 space-y-4">
              {rollbackError && (
                <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 font-medium">
                  {rollbackError}
                </div>
              )}

              <p className="text-xs text-slate-600">
                Rolls back <span className="font-bold">{rollbackPolicyTarget.code}</span> to a previous approved revision
                and immediately updates the active module in OPA.
              </p>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Target Version Number *</label>
                <input
                  type="number"
                  min={1}
                  max={rollbackPolicyTarget.versions_count}
                  value={rollbackVersionNum}
                  onChange={(e) => setRollbackVersionNum(parseInt(e.target.value) || 1)}
                  className="w-full text-xs p-2.5 border border-slate-300 rounded-lg"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Mandatory Rollback Justification *</label>
                <textarea
                  rows={3}
                  value={rollbackReason}
                  onChange={(e) => setRollbackReason(e.target.value)}
                  className="w-full text-xs p-2.5 border border-slate-300 rounded-lg"
                  placeholder="Explain why this rollback is necessary (min 5 chars)..."
                />
              </div>
            </div>

            <div className="p-4 border-t border-slate-200 bg-slate-50 flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowRollbackModal(false)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-100"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleExecuteRollback}
                disabled={rollbackSubmitting || rollbackReason.trim().length < 5}
                className="px-5 py-2 text-xs font-semibold text-white bg-amber-600 hover:bg-amber-700 rounded-lg shadow-sm disabled:opacity-50"
              >
                Confirm Rollback
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
