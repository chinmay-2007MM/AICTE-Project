import React, { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
  ShieldCheck,
  AlertTriangle,
  Upload,
  Download,
  RefreshCw,
  CheckCircle2,
  ArrowRightLeft,
  RotateCcw,
  ChevronRight,
  FileText,
  Table,
  Copy,
  Check,
  ZoomIn,
  ZoomOut,
  Maximize2,
  RotateCw,
  ChevronDown,
  ChevronUp,
  Eye,
  Image as ImageIcon,
  Paperclip,
  ExternalLink,
  Fingerprint,
  ShieldAlert,
  Clock,
} from 'lucide-react';
import { fdrsApi } from '../../api/fdrs';
import { documentsApi } from '../../api/documents';
import { schedulerApi } from '../../api/scheduler';
import { verificationsApi, type VerificationCheckRecord } from '../../api/verifications';
import { releasesApi } from '../../api/releases';
import { renewalsApi, type LineageChainNode } from '../../api/renewals';
import { useAuth } from '../../context/AuthContext';
import type {
  FDR,
  DocumentRecord,
  DocumentIntegrityResponse,
  FDRReminderHistoryResponse,
  ExtractionResponse,
  DiscrepancyResponse,
  ReleaseRequestResponse,
  VerificationResponse,
} from '../../types';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { SimulatedBanner } from '../../components/ui/SimulatedBanner';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { EmptyState } from '../../components/ui/EmptyState';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';

export const FDRDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { isStaff, isAdmin, canVerify, canApprove } = useAuth();
  const navigate = useNavigate();

  const [fdr, setFdr] = useState<FDR | null>(null);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [extraction, setExtraction] = useState<ExtractionResponse | null>(null);
  const [verifications, setVerifications] = useState<VerificationCheckRecord[]>([]);
  const [discrepancies, setDiscrepancies] = useState<DiscrepancyResponse[]>([]);
  const [releaseRequests, setReleaseRequests] = useState<ReleaseRequestResponse[]>([]);
  const [lineageChain, setLineageChain] = useState<LineageChainNode[]>([]);

  const [activeTab, setActiveTab] = useState<
    'overview' | 'documents' | 'verification' | 'discrepancies' | 'release' | 'lineage' | 'reminders'
  >('overview');

  const [isLoading, setIsLoading] = useState(true);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  // Document Integrity state
  const [verifyingIntegrityDocId, setVerifyingIntegrityDocId] = useState<string | null>(null);
  const [integrityResults, setIntegrityResults] = useState<Record<string, DocumentIntegrityResponse>>({});
  const [copiedHash, setCopiedHash] = useState<string | null>(null);

  // Reminder & Sentinel History state
  const [reminderHistory, setReminderHistory] = useState<FDRReminderHistoryResponse | null>(null);
  const [loadingReminders, setLoadingReminders] = useState(false);

  // Upload modal state
  const [isUploading, setIsUploading] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadType, setUploadType] = useState('FDR_RECEIPT');

  // Verify modal state
  const [isVerifying, setIsVerifying] = useState(false);
  const [verifyProvider, setVerifyProvider] = useState<'PRISM' | 'SIMULATED' | 'SANDBOX'>('PRISM');
  const [verifyScenario, setVerifyScenario] = useState('MATCH');
  const [latestVerificationResult, setLatestVerificationResult] = useState<VerificationResponse | null>(null);

  // Resolve discrepancy modal state
  const [selectedDiscrepancy, setSelectedDiscrepancy] = useState<DiscrepancyResponse | null>(null);
  const [resolveAction, setResolveAction] = useState<'RESOLVE' | 'WAIVE'>('RESOLVE');
  const [resolutionNote, setResolutionNote] = useState('');
  const [isResolving, setIsResolving] = useState(false);

  // Release request modal state
  const [isReleaseModalOpen, setIsReleaseModalOpen] = useState(false);
  const [releaseReason, setReleaseReason] = useState('');
  const [isSubmittingRelease, setIsSubmittingRelease] = useState(false);

  // Officer Release Decision state
  const [selectedReleaseReq, setSelectedReleaseReq] = useState<ReleaseRequestResponse | null>(null);
  const [officerDecision, setOfficerDecision] = useState<'APPROVED' | 'REJECTED' | 'RETURNED'>('APPROVED');
  const [officerReason, setOfficerReason] = useState('');
  const [isDecidingRelease, setIsDecidingRelease] = useState(false);

  // Renewal link modal state
  const [isRenewalModalOpen, setIsRenewalModalOpen] = useState(false);
  const [successorFdrId, setSuccessorFdrId] = useState('');
  const [renewalReason, setRenewalReason] = useState('');
  const [isSubmittingRenewal, setIsSubmittingRenewal] = useState(false);

  // OCR Workbench State
  const [ocrFieldFilter, setOcrFieldFilter] = useState<'ALL' | 'EXTRACTED' | 'MISSING' | 'AMBIGUOUS'>('ALL');
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);

  // Document Image Preview & Scrutiny State
  const [leftPanelTab, setLeftPanelTab] = useState<'insights' | 'preview'>('insights');
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [isPreviewLoading, setIsPreviewLoading] = useState(false);
  const [zoomLevel, setZoomLevel] = useState(100);
  const [isFitToScreen, setIsFitToScreen] = useState(true);
  const [previewRotation, setPreviewRotation] = useState(0);
  const [isAttachmentsExpanded, setIsAttachmentsExpanded] = useState(false);
  const [workbenchLayout, setWorkbenchLayout] = useState<'split' | 'image-only' | 'data-only'>('split');

  // Dedicated Bank Receipt Physical Proof Viewer State (Strictly displays only the uploaded Bank Receipt)
  const [receiptBlobUrl, setReceiptBlobUrl] = useState<string | null>(null);
  const [isReceiptLoading, setIsReceiptLoading] = useState(false);
  const [receiptZoomLevel, setReceiptZoomLevel] = useState(100);
  const [receiptRotation, setReceiptRotation] = useState(0);

  const findPrimaryBankReceipt = useCallback((docs: DocumentRecord[]): DocumentRecord | null => {
    if (!docs || docs.length === 0) return null;
    const explicitReceipt = docs.find((d) =>
      ['FDR_RECEIPT', 'FDR_COPY'].includes((d.document_type || '').toUpperCase().trim())
    );
    if (explicitReceipt) return explicitReceipt;
    const auxiliaryTypes = new Set([
      'LIEN_CERTIFICATE',
      'LIEN_LETTER',
      'COVERING_LETTER',
      'RENEWAL_PROOF',
      'DISCHARGE_FORM',
    ]);
    return docs.find((d) => !auxiliaryTypes.has((d.document_type || '').toUpperCase().trim())) || null;
  }, []);

  const loadAllData = async () => {
    if (!id) return;
    setIsLoading(true);
    setActionError(null);

    try {
      const [fdrData, docData, verifData, discData, linData, relData] = await Promise.all([
        fdrsApi.getById(id),
        documentsApi.listByFDR(id),
        verificationsApi.listChecksForFDR(id).catch(() => []),
        verificationsApi.listDiscrepanciesForFDR(id).catch(() => []),
        renewalsApi.getLineage(id).catch(() => ({ current_fdr_id: id, chain: [] })),
        releasesApi.list().catch(() => []),
      ]);

      setFdr(fdrData);
      setDocuments(docData);
      setVerifications(verifData);
      setDiscrepancies(discData);
      setLineageChain(linData.chain || []);

      // Filter release requests for this FDR
      const matchingReleases = (relData || []).filter((r) => r.fdr_id === id);
      setReleaseRequests(matchingReleases);

      // Default OCR workbench selection to the primary Bank Receipt document even when multiple docs exist
      const primaryReceipt = findPrimaryBankReceipt(docData) || docData[0];
      if (primaryReceipt) {
        setSelectedDocId(primaryReceipt.id);
        loadExtraction(id, primaryReceipt.id);
      }
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Failed to load FDR details.');
    } finally {
      setIsLoading(false);
    }
  };

  const loadExtraction = async (fdrId: string, docId: string) => {
    try {
      const ext = await documentsApi.getExtraction(fdrId, docId);
      setExtraction(ext);
    } catch {
      setExtraction(null);
    }
  };

  useEffect(() => {
    loadAllData();
  }, [id]);

  // Load preview blob and OCR extraction whenever selected document changes
  useEffect(() => {
    let objectUrl: string | null = null;
    if (id && selectedDocId) {
      loadExtraction(id, selectedDocId);
      setIsPreviewLoading(true);
      documentsApi
        .downloadDocument(id, selectedDocId)
        .then((blob) => {
          objectUrl = window.URL.createObjectURL(blob);
          setPreviewBlobUrl(objectUrl);
        })
        .catch((err) => {
          console.error('Failed to load document preview:', err);
          setPreviewBlobUrl(null);
        })
        .finally(() => {
          setIsPreviewLoading(false);
        });
    } else {
      setPreviewBlobUrl(null);
    }

    return () => {
      if (objectUrl) {
        window.URL.revokeObjectURL(objectUrl);
      }
    };
  }, [id, selectedDocId]);

  const primaryBankReceiptDoc = findPrimaryBankReceipt(documents);
  const primaryBankReceiptDocId = primaryBankReceiptDoc?.id || null;

  // Dedicated loader strictly for the uploaded Bank Receipt (Physical Instrument Proof placeholder)
  useEffect(() => {
    let receiptUrl: string | null = null;
    if (id && primaryBankReceiptDocId) {
      setIsReceiptLoading(true);
      documentsApi
        .downloadDocument(id, primaryBankReceiptDocId)
        .then((blob) => {
          receiptUrl = window.URL.createObjectURL(blob);
          setReceiptBlobUrl(receiptUrl);
        })
        .catch((err) => {
          console.error('Failed to load dedicated bank receipt preview:', err);
          setReceiptBlobUrl(null);
        })
        .finally(() => {
          setIsReceiptLoading(false);
        });
    } else {
      setReceiptBlobUrl(null);
    }

    return () => {
      if (receiptUrl) {
        window.URL.revokeObjectURL(receiptUrl);
      }
    };
  }, [id, primaryBankReceiptDocId]);

  const handleDownloadExtractionPdf = async () => {
    if (!id || !selectedDocId) return;
    setIsDownloadingPdf(true);
    setActionError(null);
    try {
      const blob = await documentsApi.downloadExtractionPdf(id, selectedDocId);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const safeRef = (fdr?.reference_number || id).replace(/\//g, '_');
      a.download = `OCR_Extraction_Report_${safeRef}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      setActionSuccess('Clean OCR Extraction Table PDF Report downloaded successfully.');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Failed to generate downloadable OCR PDF report.');
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  const handleSubmitForReview = async () => {
    if (!id) return;
    setActionError(null);
    setActionSuccess(null);
    try {
      const updated = await fdrsApi.submit(id);
      setFdr(updated);
      setActionSuccess('FDR draft submitted successfully for scrutiny.');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Failed to submit FDR for review.');
    }
  };

  const handleUploadDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id || !uploadFile) return;
    setIsUploading(true);
    setActionError(null);
    try {
      const uploaded = await documentsApi.upload(id, uploadFile, uploadType);
      setUploadFile(null);
      // Reload documents and extractions
      const docList = await documentsApi.listByFDR(id);
      setDocuments(docList);
      setSelectedDocId(uploaded.id);
      await loadExtraction(id, uploaded.id);
      // Reload discrepancies
      const discList = await verificationsApi.listDiscrepanciesForFDR(id);
      setDiscrepancies(discList);
      setActionSuccess('Document uploaded and OCR field extraction executed.');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Upload failed.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleDownloadDoc = async (docId: string, filename: string) => {
    if (!id) return;
    try {
      const blob = await documentsApi.downloadDocument(id, docId);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      alert('Download failed: ' + String(err));
    }
  };

  const handleVerifyDocumentIntegrity = async (docId: string) => {
    if (!id || !docId) return;
    setVerifyingIntegrityDocId(docId);
    setActionError(null);
    setActionSuccess(null);
    try {
      const res = await documentsApi.verifyIntegrity(docId, id);
      setIntegrityResults((prev) => ({ ...prev, [docId]: res }));
      setDocuments((prev) =>
        prev.map((d) =>
          d.id === docId
            ? {
                ...d,
                integrity_status: res.status,
                last_verified_at: res.verified_at,
                integrity_remarks: res.remarks,
                is_verified: res.is_valid,
              }
            : d
        )
      );
      if (res.status === 'MISMATCH') {
        setActionError(
          `SECURITY ALERT: Cryptographic mismatch! Stored baseline: ${res.expected_hash?.slice(0, 16)}... != Server disk: ${res.computed_hash?.slice(0, 16)}... Immutable audit event DOCUMENT_INTEGRITY_MISMATCH logged.`
        );
      } else if (res.status === 'FILE_UNAVAILABLE') {
        setActionError(`Document file could not be located on storage server.`);
      } else {
        setActionSuccess(`Document cryptographic integrity verified successfully against baseline SHA-256 digest.`);
      }
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : 'Integrity verification failed.';
      setActionError(errorMsg);
    } finally {
      setVerifyingIntegrityDocId(null);
    }
  };

  const handleCopyHash = (hash: string) => {
    navigator.clipboard.writeText(hash);
    setCopiedHash(hash);
    setTimeout(() => setCopiedHash(null), 2000);
  };

  const loadReminderHistory = useCallback(async () => {
    if (!id) return;
    setLoadingReminders(true);
    try {
      const res = await schedulerApi.getFDRReminders(id);
      setReminderHistory(res);
    } catch (err) {
      console.error('Failed to load reminder history:', err);
    } finally {
      setLoadingReminders(false);
    }
  }, [id]);

  useEffect(() => {
    if (activeTab === 'reminders') {
      loadReminderHistory();
    }
  }, [activeTab, loadReminderHistory]);

  const handleReprocessExtraction = async () => {
    if (!id || !selectedDocId) return;
    setIsLoading(true);
    setActionError(null);
    try {
      const ext = await documentsApi.reprocessExtraction(id, selectedDocId);
      setExtraction(ext);
      const discList = await verificationsApi.listDiscrepanciesForFDR(id);
      setDiscrepancies(discList);
      setActionSuccess('Document extraction reprocessed successfully.');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Reprocessing failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleExecuteVerification = async () => {
    if (!id) return;
    setIsVerifying(true);
    setActionError(null);
    try {
      const res = await verificationsApi.execute(id, {
        provider_override: verifyProvider,
        scenario: verifyScenario,
      });
      setLatestVerificationResult(res);
      // Refresh FDR status and checks
      const [updatedFdr, checks] = await Promise.all([
        fdrsApi.getById(id),
        verificationsApi.listChecksForFDR(id),
      ]);
      setFdr(updatedFdr);
      setVerifications(checks);
      setActionSuccess(
        `Verification executed (${res.result}) via ${res.provider || verifyProvider}. Mode: ${res.mode}. Status Code: ${res.status_code}`
      );
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Verification execution failed.');
    } finally {
      setIsVerifying(false);
    }
  };

  const handleResolveDiscrepancy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDiscrepancy) return;
    setIsResolving(true);
    setActionError(null);
    try {
      await verificationsApi.resolveDiscrepancy(selectedDiscrepancy.id, {
        action: resolveAction,
        resolution_note: resolutionNote.trim(),
      });
      setSelectedDiscrepancy(null);
      setResolutionNote('');
      // Refresh discrepancies and FDR
      if (id) {
        const [discList, updatedFdr] = await Promise.all([
          verificationsApi.listDiscrepanciesForFDR(id),
          fdrsApi.getById(id),
        ]);
        setDiscrepancies(discList);
        setFdr(updatedFdr);
      }
      setActionSuccess(`Discrepancy resolved as ${resolveAction}.`);
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Failed to resolve discrepancy.');
    } finally {
      setIsResolving(false);
    }
  };

  const handleSubmitRelease = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setIsSubmittingRelease(true);
    setActionError(null);
    try {
      const req = await releasesApi.submit(id, releaseReason.trim());
      setIsReleaseModalOpen(false);
      setReleaseReason('');
      setReleaseRequests([req, ...releaseRequests]);
      // Update FDR status
      const updatedFdr = await fdrsApi.getById(id);
      setFdr(updatedFdr);
      setActionSuccess('Release request submitted for AICTE regulatory approval.');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Failed to submit release request.');
    } finally {
      setIsSubmittingRelease(false);
    }
  };

  const handleOfficerReleaseDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedReleaseReq) return;
    setIsDecidingRelease(true);
    setActionError(null);
    try {
      const updatedReq = await releasesApi.decide(
        selectedReleaseReq.id,
        officerDecision,
        officerReason.trim()
      );
      setSelectedReleaseReq(null);
      setOfficerReason('');
      // Update list
      setReleaseRequests(
        releaseRequests.map((r) => (r.id === updatedReq.id ? updatedReq : r))
      );
      if (id) {
        const updatedFdr = await fdrsApi.getById(id);
        setFdr(updatedFdr);
      }
      setActionSuccess(`Release decision recorded: ${officerDecision}`);
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Failed to record decision.');
    } finally {
      setIsDecidingRelease(false);
    }
  };

  const handleLinkRenewal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setIsSubmittingRenewal(true);
    setActionError(null);
    try {
      await renewalsApi.linkRenewal(id, successorFdrId.trim(), renewalReason.trim());
      setIsRenewalModalOpen(false);
      setSuccessorFdrId('');
      setRenewalReason('');
      // Reload FDR and lineage
      const [updatedFdr, linData] = await Promise.all([
        fdrsApi.getById(id),
        renewalsApi.getLineage(id),
      ]);
      setFdr(updatedFdr);
      setLineageChain(linData.chain || []);
      setActionSuccess('Renewal successor linked successfully. Prior FDR marked as REPLACED.');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setActionError(apiErr.message || 'Renewal link failed.');
    } finally {
      setIsSubmittingRenewal(false);
    }
  };

  if (isLoading) {
    return <LoadingSpinner label="Loading FDR instrument workbench..." size="lg" />;
  }

  if (!fdr) {
    return (
      <EmptyState
        title="FDR Instrument Not Found"
        description="The requested FDR record does not exist or you do not have permission to view it."
        actionText="Back to Repository"
        onAction={() => navigate('/fdrs')}
      />
    );
  }

  const hasCriticalOpenDiscrepancy = discrepancies.some(
    (d) => d.status === 'OPEN' && d.severity === 'CRITICAL'
  );

  return (
    <div className="space-y-6 animate-fade-in pb-16">
      {/* Breadcrumb Navigation */}
      <div className="flex items-center gap-2 text-xs text-mono-gray">
        <Link to="/fdrs" className="hover:text-mono-black transition-smooth">
          FDR Repository
        </Link>
        <ChevronRight className="h-3.5 w-3.5" />
        <span className="font-mono text-mono-black font-semibold">{fdr.fdr_number}</span>
      </div>

      {/* Sticky Action Banner */}
      <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-bold tracking-tight text-mono-black font-mono">
                {fdr.fdr_number}
              </h1>
              <StatusBadge status={fdr.status} type="fdr" size="md" />
              <StatusBadge status={fdr.review_status} type="review" size="md" />
              <StatusBadge status={fdr.source_verification_status} type="verification" size="md" />
            </div>
            <div className="flex flex-wrap items-center gap-4 text-xs text-mono-gray">
              <span>
                Bank: <strong className="text-mono-black">{fdr.bank_name}</strong>
              </span>
              <span>&bull;</span>
              <span>
                Ref: <strong className="text-mono-black font-mono">{fdr.reference_number}</strong>
              </span>
              <span>&bull;</span>
              <span>
                Principal:{' '}
                <strong className="text-mono-black">
                  {fdr.currency} {Number(fdr.principal_amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </strong>
              </span>
            </div>
          </div>

          {/* Contextual Action Buttons */}
          <div className="flex flex-wrap items-center gap-2.5">
            {fdr.status === 'DRAFT' && (isStaff || isAdmin) && (
              <Button
                variant="primary"
                size="md"
                onClick={handleSubmitForReview}
                leftIcon={<CheckCircle2 className="h-4 w-4" />}
              >
                Submit for Scrutiny
              </Button>
            )}

            {canVerify && (
              <Button
                variant="secondary"
                size="md"
                onClick={() => setActiveTab('verification')}
                leftIcon={<ShieldCheck className="h-4 w-4" />}
              >
                Bank Check Console
              </Button>
            )}

            {(fdr.status === 'ACTIVE' || fdr.status === 'MATURED') && (isStaff || isAdmin) && (
              <Button
                variant="outline"
                size="md"
                onClick={() => setIsReleaseModalOpen(true)}
                leftIcon={<ArrowRightLeft className="h-4 w-4" />}
              >
                Request Release
              </Button>
            )}

            {(fdr.status === 'EXPIRING' || fdr.status === 'MATURED') && (isStaff || isAdmin) && (
              <Button
                variant="outline"
                size="md"
                onClick={() => setIsRenewalModalOpen(true)}
                leftIcon={<RotateCcw className="h-4 w-4" />}
              >
                Link Successor Renewal
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* Notifications / Alerts */}
      {actionError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900 flex items-start gap-3">
          <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="font-semibold">Action Blocked</p>
            <p className="text-rose-700 mt-0.5">{actionError}</p>
          </div>
          <button onClick={() => setActionError(null)} className="text-xs text-rose-800 font-bold">&times;</button>
        </div>
      )}

      {actionSuccess && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 text-xs text-emerald-950 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>{actionSuccess}</span>
          </div>
          <button onClick={() => setActionSuccess(null)} className="text-xs text-emerald-800 font-bold">&times;</button>
        </div>
      )}

      {hasCriticalOpenDiscrepancy && (
        <div className="rounded-xl border border-rose-300 bg-rose-50 p-4 text-xs text-rose-950 flex items-start gap-3">
          <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold uppercase tracking-wider text-[11px] text-rose-900">
              CRITICAL UNRESOLVED DISCREPANCY DETECTED
            </span>
            <p className="mt-1 text-rose-800">
              One or more field mismatches (such as Principal Amount or FDR Number) have been identified. Lifecycle progression and release authorizations remain hard-blocked until an authorized officer resolves or waives them with audit justification.
            </p>
          </div>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="border-b border-mono-lighter">
        <nav className="flex space-x-6 overflow-x-auto scrollbar-none">
          {[
            { id: 'overview', label: '1. Overview & Terms' },
            { id: 'documents', label: `2. Documents & OCR (${documents.length})` },
            { id: 'verification', label: `3. Bank Verification (${verifications.length})` },
            { id: 'discrepancies', label: `4. Discrepancy Desk (${discrepancies.length})` },
            { id: 'release', label: `5. Release & Refund (${releaseRequests.length})` },
            { id: 'lineage', label: `6. Renewal Lineage (${lineageChain.length})` },
            { id: 'reminders', label: '7. Maturity & Sentinel Alerts' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as typeof activeTab)}
              className={`pb-3 text-xs font-semibold uppercase tracking-wider transition-smooth cursor-pointer whitespace-nowrap border-b-2 ${
                activeTab === tab.id
                  ? 'border-mono-black text-mono-black'
                  : 'border-transparent text-mono-gray hover:text-mono-black'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab 1: Overview */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 animate-fade-in">
          <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-mono-black">Instrument Parameters</h3>
            <div className="divide-y divide-mono-lighter text-xs">
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">FDR Number</span>
                <span className="font-bold text-mono-black font-mono">{fdr.fdr_number}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Issuing Bank</span>
                <span className="font-semibold text-mono-black">{fdr.bank_name}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Branch Name</span>
                <span className="text-mono-dark">{fdr.branch_name || '—'}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">IFSC Code</span>
                <span className="font-mono text-mono-black">{fdr.ifsc_code || '—'}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Principal Amount</span>
                <span className="font-bold text-mono-black">
                  {fdr.currency} {Number(fdr.principal_amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Annual Interest Rate</span>
                <span className="font-mono text-mono-black">
                  {fdr.interest_rate ? `${fdr.interest_rate}%` : 'Not specified'}
                </span>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-mono-black">Tenure, Beneficiary & Lineage</h3>
            <div className="divide-y divide-mono-lighter text-xs">
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Start / Issue Date</span>
                <span className="font-medium text-mono-black">{fdr.issue_date}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Maturity Date</span>
                <span className="font-bold text-mono-black">{fdr.maturity_date}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Designated Beneficiary</span>
                <span className="font-semibold text-mono-black">{fdr.beneficiary_name}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Joint Holder</span>
                <span className="text-mono-dark">{fdr.joint_holder_name || 'None'}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Predecessor FDR</span>
                <span className="font-mono text-mono-gray">{fdr.predecessor_fdr_id || 'Initial Grant (Root)'}</span>
              </div>
              <div className="py-2.5 flex justify-between">
                <span className="text-mono-gray">Successor FDR</span>
                <span className="font-mono text-mono-gray">{fdr.successor_fdr_id || 'None (Active Terminal)'}</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Tab 2: Documents & OCR */}
      {activeTab === 'documents' && (
        <div className="space-y-6 animate-fade-in">
          {/* Upload Form */}
          {(isStaff || isAdmin) && (
            <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm">
              <h3 className="text-sm font-bold text-mono-black mb-3">Upload Supporting Instrument PDF</h3>
              <form onSubmit={handleUploadDocument} className="flex flex-col sm:flex-row items-center gap-4">
                <div className="flex-1 w-full">
                  <input
                    type="file"
                    accept=".pdf,application/pdf,image/png,image/jpeg"
                    required
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    className="w-full text-xs text-mono-gray file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-neutral-100 file:text-mono-black hover:file:bg-neutral-200 cursor-pointer"
                  />
                  <p className="mt-1 text-[10px] text-mono-gray">
                    Supports digital and scanned PDFs up to 10MB (max 10 pages). Automatic SHA-256 verification and OCR text extraction will execute upon upload.
                  </p>
                </div>
                <div className="w-full sm:w-auto flex items-center gap-2">
                  <select
                    value={uploadType}
                    onChange={(e) => setUploadType(e.target.value)}
                    className="rounded-lg border border-mono-lighter bg-white px-3 py-2 text-xs text-mono-black"
                  >
                    <option value="FDR_RECEIPT">FDR Bank Receipt</option>
                    <option value="LIEN_LETTER">Bank Lien Confirmation Letter</option>
                    <option value="DISCHARGE_FORM">Discharge Voucher</option>
                  </select>
                  <Button
                    type="submit"
                    variant="primary"
                    size="md"
                    isLoading={isUploading}
                    leftIcon={<Upload className="h-4 w-4" />}
                  >
                    Upload & Extract
                  </Button>
                </div>
              </form>
            </div>
          )}

          {documents.length === 0 ? (
            <EmptyState
              title="No Supporting Documents Uploaded"
              description="Upload the scanned or digital FDR receipt to initiate automated OCR extraction, side-by-side evidence inspection, and discrepancy detection."
            />
          ) : (
            <div className="space-y-6 w-full">
              {/* 1. Collapsible Attached Supporting Documents Bar */}
              {(() => {
                const selectedDoc = documents.find((d) => d.id === selectedDocId) || documents[0];
                const isPdfDoc =
                  selectedDoc?.mime_type === 'application/pdf' ||
                  /\.pdf$/i.test(selectedDoc?.document_name || '');
                const bankReceiptDoc = primaryBankReceiptDoc;
                const isReceiptPdfDoc =
                  bankReceiptDoc?.mime_type === 'application/pdf' ||
                  /\.pdf$/i.test(bankReceiptDoc?.document_name || '');
                return (
                  <>
                    <div className="w-full rounded-2xl border border-mono-lighter bg-white p-4 shadow-xs space-y-3">
                      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-3">
                          <div className="flex items-center gap-2">
                            <Paperclip className="h-4 w-4 text-mono-black" />
                            <span className="text-xs font-bold text-mono-black uppercase tracking-wider">
                              Attached Supporting Documents
                            </span>
                            <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-[10px] font-bold text-mono-black border border-mono-lighter font-mono">
                              {documents.length}
                            </span>
                          </div>

                          <div className="h-4 w-px bg-mono-lighter hidden sm:block" />

                          {/* Active Document Selector */}
                          <div className="flex items-center gap-2">
                            <span className="text-[11px] text-mono-gray font-medium">Active Instrument:</span>
                            <select
                              value={selectedDocId || ''}
                              onChange={(e) => {
                                const docId = e.target.value;
                                setSelectedDocId(docId);
                                if (id) loadExtraction(id, docId);
                              }}
                              className="text-xs font-semibold text-mono-black bg-neutral-50 border border-mono-lighter rounded-lg px-2.5 py-1 focus:outline-hidden focus:ring-1 focus:ring-mono-black cursor-pointer max-w-xs truncate"
                            >
                              {documents.map((doc) => (
                                <option key={doc.id} value={doc.id}>
                                  {doc.document_name} ({(doc.file_size_bytes ? doc.file_size_bytes / 1024 : 0).toFixed(1)} KB)
                                </option>
                              ))}
                            </select>
                          </div>
                        </div>

                        {/* Right Actions */}
                        <div className="flex items-center gap-2 self-end md:self-auto">
                          {selectedDoc && (
                            <button
                              type="button"
                              onClick={() => handleDownloadDoc(selectedDoc.id, selectedDoc.document_name)}
                              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg border border-mono-lighter bg-white text-xs font-semibold text-mono-black hover:bg-neutral-50 transition-smooth"
                            >
                              <Download className="h-3.5 w-3.5 text-mono-gray" />
                              <span>Download Active</span>
                            </button>
                          )}

                          {isStaff && (
                            <button
                              type="button"
                              onClick={() => {
                                const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement | null;
                                if (fileInput) {
                                  fileInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
                                  fileInput.click();
                                }
                              }}
                              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-mono-black text-white text-xs font-semibold hover:bg-neutral-800 transition-smooth"
                            >
                              <Upload className="h-3.5 w-3.5" />
                              <span>Upload New</span>
                            </button>
                          )}

                          <button
                            type="button"
                            onClick={() => setIsAttachmentsExpanded(!isAttachmentsExpanded)}
                            className="inline-flex items-center gap-1 px-3 py-1 rounded-lg border border-mono-lighter bg-neutral-50 hover:bg-neutral-100 text-xs font-bold text-mono-black transition-smooth"
                          >
                            <span>{isAttachmentsExpanded ? 'Hide Files' : `All Files (${documents.length})`}</span>
                            {isAttachmentsExpanded ? (
                              <ChevronUp className="h-3.5 w-3.5" />
                            ) : (
                              <ChevronDown className="h-3.5 w-3.5" />
                            )}
                          </button>
                        </div>
                      </div>

                      {/* Expanded Grid View */}
                      {isAttachmentsExpanded && (
                        <div className="pt-3 border-t border-mono-lighter">
                          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
                            {documents.map((doc) => {
                              const isDocActive = selectedDocId === doc.id;
                              const isImg =
                                doc.mime_type?.startsWith('image/') ||
                                /\.(png|jpe?g|webp|gif|bmp|tiff)$/i.test(doc.document_name);
                              return (
                                <div
                                  key={doc.id}
                                  onClick={() => {
                                    setSelectedDocId(doc.id);
                                    if (id) loadExtraction(id, doc.id);
                                  }}
                                  className={`p-3.5 rounded-xl border text-xs cursor-pointer transition-smooth relative ${
                                    isDocActive
                                      ? 'border-mono-black bg-neutral-50 ring-1 ring-mono-black shadow-xs'
                                      : 'border-mono-lighter bg-white hover:border-neutral-400'
                                  }`}
                                >
                                  <div className="flex items-start justify-between gap-2">
                                    <div className="flex items-center gap-2 min-w-0">
                                      {isImg ? (
                                        <div className="p-1.5 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 shrink-0">
                                          <ImageIcon className="h-4 w-4" />
                                        </div>
                                      ) : (
                                        <div className="p-1.5 rounded-lg bg-rose-50 text-rose-600 border border-rose-100 shrink-0">
                                          <FileText className="h-4 w-4" />
                                        </div>
                                      )}
                                      <div className="min-w-0">
                                        <span className="font-semibold text-mono-black block truncate" title={doc.document_name}>
                                          {doc.document_name}
                                        </span>
                                        <span className="text-[10px] text-mono-gray font-mono">
                                          {(doc.file_size_bytes ? doc.file_size_bytes / 1024 : 0).toFixed(1)} KB • {doc.document_type}
                                        </span>
                                      </div>
                                    </div>
                                    {isDocActive && (
                                      <span className="rounded-full bg-mono-black text-white text-[9px] font-bold px-1.5 py-0.5 tracking-wider uppercase shrink-0">
                                        Active
                                      </span>
                                    )}
                                  </div>

                                  <div className="mt-2 text-[10px] text-mono-gray flex items-center justify-between font-mono bg-neutral-100/60 rounded px-1.5 py-0.5">
                                    <span className="truncate">
                                      SHA: {doc.checksum_sha256 ? `${doc.checksum_sha256.slice(0, 14)}...` : 'Pending'}
                                    </span>
                                    <span
                                      className={`inline-flex items-center px-1.5 py-0.5 rounded text-[9px] font-bold ${
                                        doc.integrity_status === 'VERIFIED'
                                          ? 'bg-emerald-100 text-emerald-800'
                                          : doc.integrity_status === 'MISMATCH'
                                          ? 'bg-rose-100 text-rose-800 animate-pulse'
                                          : doc.integrity_status === 'FILE_UNAVAILABLE'
                                          ? 'bg-zinc-200 text-zinc-700'
                                          : 'bg-amber-100 text-amber-800'
                                      }`}
                                    >
                                      {doc.integrity_status || 'UNVERIFIED'}
                                    </span>
                                  </div>

                                  <div className="mt-2 pt-2 border-t border-mono-lighter flex items-center justify-between">
                                    <button
                                      type="button"
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        handleVerifyDocumentIntegrity(doc.id);
                                      }}
                                      disabled={verifyingIntegrityDocId === doc.id}
                                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-700 hover:underline disabled:opacity-50"
                                    >
                                      <Fingerprint className={`h-3 w-3 ${verifyingIntegrityDocId === doc.id ? 'animate-spin' : ''}`} />
                                      <span>{verifyingIntegrityDocId === doc.id ? 'Checking...' : 'Verify Hash'}</span>
                                    </button>
                                    <button
                                      type="button"
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        handleDownloadDoc(doc.id, doc.document_name);
                                      }}
                                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-mono-black hover:underline"
                                    >
                                      <Download className="h-3 w-3" />
                                      <span>Download</span>
                                    </button>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>

                    {/* 2. Full-Width FDR Extraction & OCR Scrutiny Workbench */}
                    <div className="w-full rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-6">
                      {/* Header with Layout View Switcher & Reprocess Button */}
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between border-b border-mono-lighter pb-4 gap-3">
                        <div>
                          <div className="flex items-center gap-2">
                            <h4 className="text-sm font-bold text-mono-black">FDR Extraction & OCR Scrutiny Workbench</h4>
                            <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-[10px] font-semibold text-neutral-800 border border-mono-lighter font-mono">
                              {extraction?.engine || 'Docling Engine'}
                            </span>
                          </div>
                          <p className="text-[11px] text-mono-gray mt-0.5">
                            Multi-stage layout parsing, 16-field extraction, and side-by-side discrepancy scrutiny
                          </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          {/* Workbench Layout Switcher */}
                          <div className="flex items-center rounded-lg border border-mono-lighter bg-neutral-50 p-0.5 text-xs">
                            <button
                              type="button"
                              onClick={() => setWorkbenchLayout('split')}
                              className={`px-2.5 py-1 text-[11px] font-bold rounded-md transition-smooth ${
                                workbenchLayout === 'split' ? 'bg-mono-black text-white shadow-xs' : 'text-mono-gray hover:text-mono-black'
                              }`}
                              title="Side-by-side view: Original instrument alongside extracted OCR table"
                            >
                              Split View
                            </button>
                            <button
                              type="button"
                              onClick={() => setWorkbenchLayout('image-only')}
                              className={`px-2.5 py-1 text-[11px] font-bold rounded-md transition-smooth ${
                                workbenchLayout === 'image-only' ? 'bg-mono-black text-white shadow-xs' : 'text-mono-gray hover:text-mono-black'
                              }`}
                              title="Full-width instrument inspection"
                            >
                              Image View
                            </button>
                            <button
                              type="button"
                              onClick={() => setWorkbenchLayout('data-only')}
                              className={`px-2.5 py-1 text-[11px] font-bold rounded-md transition-smooth ${
                                workbenchLayout === 'data-only' ? 'bg-mono-black text-white shadow-xs' : 'text-mono-gray hover:text-mono-black'
                              }`}
                              title="Full-width clean extracted table view"
                            >
                              Table Only
                            </button>
                          </div>

                          <Button
                            variant="primary"
                            size="sm"
                            onClick={handleDownloadExtractionPdf}
                            isLoading={isDownloadingPdf}
                            leftIcon={<Download className="h-3.5 w-3.5" />}
                          >
                            Download Extracted PDF
                          </Button>

                          <Button
                            variant="outline"
                            size="sm"
                            onClick={handleReprocessExtraction}
                            leftIcon={<RefreshCw className="h-3 w-3" />}
                          >
                            Reprocess OCR
                          </Button>
                        </div>
                      </div>

                      <div className="space-y-6 text-xs">
                        {/* Cryptographic SHA-256 Document Integrity Sentinel Panel */}
                          {selectedDoc && (
                            <div className="rounded-xl border border-mono-lighter bg-neutral-50/70 p-4 space-y-3">
                              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                                <div className="flex flex-wrap items-center gap-2">
                                  <Fingerprint className="h-4 w-4 text-mono-dark" />
                                  <h5 className="font-bold text-mono-black text-xs">
                                    Document Cryptographic Integrity Sentinel
                                  </h5>
                                  <span
                                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                      selectedDoc.integrity_status === 'VERIFIED'
                                        ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                                        : selectedDoc.integrity_status === 'MISMATCH'
                                        ? 'bg-rose-100 text-rose-800 border border-rose-300 animate-pulse'
                                        : selectedDoc.integrity_status === 'FILE_UNAVAILABLE'
                                        ? 'bg-zinc-200 text-zinc-800 border border-zinc-300'
                                        : 'bg-amber-100 text-amber-800 border border-amber-300'
                                    }`}
                                  >
                                    {selectedDoc.integrity_status === 'VERIFIED' && <CheckCircle2 className="h-3 w-3" />}
                                    {selectedDoc.integrity_status === 'MISMATCH' && <AlertTriangle className="h-3 w-3" />}
                                    <span>{selectedDoc.integrity_status || 'UNVERIFIED'}</span>
                                  </span>
                                  <span className="text-[10px] text-mono-gray font-mono">
                                    Algorithm: {selectedDoc.hash_algorithm || 'SHA-256'}
                                  </span>
                                </div>

                                <div className="flex items-center gap-2">
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => handleVerifyDocumentIntegrity(selectedDoc.id)}
                                    isLoading={verifyingIntegrityDocId === selectedDoc.id}
                                    leftIcon={<ShieldCheck className="h-3.5 w-3.5" />}
                                  >
                                    Verify Document Integrity
                                  </Button>
                                </div>
                              </div>

                              {/* Baseline Hash & Copy Action */}
                              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 bg-white rounded-lg p-2.5 border border-mono-lighter text-[11px]">
                                <div className="flex items-center gap-2 min-w-0">
                                  <span className="text-mono-gray shrink-0 font-medium">Stored Baseline:</span>
                                  <code className="font-mono text-mono-black truncate text-[11px] select-all">
                                    {selectedDoc.checksum_sha256 || 'No baseline checksum on record'}
                                  </code>
                                </div>
                                {selectedDoc.checksum_sha256 && (
                                  <button
                                    type="button"
                                    onClick={() => handleCopyHash(selectedDoc.checksum_sha256!)}
                                    className="inline-flex items-center gap-1 text-[11px] font-medium text-mono-dark hover:text-mono-black shrink-0 px-2 py-0.5 rounded border border-mono-lighter bg-neutral-50 hover:bg-neutral-100"
                                  >
                                    {copiedHash === selectedDoc.checksum_sha256 ? (
                                      <>
                                        <Check className="h-3 w-3 text-emerald-600" />
                                        <span className="text-emerald-700 font-semibold">Copied!</span>
                                      </>
                                    ) : (
                                      <>
                                        <Copy className="h-3 w-3" />
                                        <span>Copy SHA-256</span>
                                      </>
                                    )}
                                  </button>
                                )}
                              </div>

                              {/* Mismatch Alert Warning */}
                              {selectedDoc.integrity_status === 'MISMATCH' && (
                                <div className="rounded-lg border border-rose-300 bg-rose-50 p-3.5 text-xs text-rose-950 flex items-start gap-3">
                                  <ShieldAlert className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
                                  <div className="space-y-1">
                                    <h6 className="font-bold text-rose-950">
                                      SECURITY INCIDENT DETECTED: Physical File Byte Tampering / Checksum Mismatch
                                    </h6>
                                    <p className="text-rose-800 text-[11px]">
                                      The physical file on the storage server does not match the cryptographic baseline hash registered at document upload.
                                      The baseline has been preserved to prevent tampering, and an immutable security incident audit event
                                      (<code className="font-mono font-bold">DOCUMENT_INTEGRITY_MISMATCH</code>) has been logged.
                                    </p>
                                    {selectedDoc.integrity_remarks && (
                                      <p className="font-mono text-[10px] text-rose-900 bg-rose-100/70 rounded p-1.5 mt-1">
                                        {selectedDoc.integrity_remarks}
                                      </p>
                                    )}
                                    {integrityResults[selectedDoc.id]?.computed_hash && (
                                      <p className="font-mono text-[10px] text-rose-800">
                                        Actual Computed Disk Hash: {integrityResults[selectedDoc.id].computed_hash}
                                      </p>
                                    )}
                                  </div>
                                </div>
                              )}

                              {selectedDoc.last_verified_at && (
                                <div className="text-[10px] text-mono-gray flex items-center gap-2">
                                  <span>Last verified: {new Date(selectedDoc.last_verified_at).toLocaleString()}</span>
                                  {selectedDoc.integrity_remarks && selectedDoc.integrity_status !== 'MISMATCH' && (
                                    <span>• {selectedDoc.integrity_remarks}</span>
                                  )}
                                </div>
                              )}
                            </div>
                          )}

                          {extraction ? (
                            <>
                              {/* Extraction Diagnostics Bar */}
                          <div className="rounded-xl bg-neutral-50 p-4 border border-mono-lighter flex flex-wrap items-center justify-between gap-4">
                            <div className="flex items-center gap-4">
                              <div>
                                <span className="text-[10px] uppercase tracking-wider text-mono-gray block font-semibold">Engine / Mode</span>
                                <span className="font-mono text-xs font-bold text-mono-black">{extraction.engine}</span>
                              </div>
                              <div className="h-7 w-px bg-mono-lighter" />
                              <div>
                                <span className="text-[10px] uppercase tracking-wider text-mono-gray block font-semibold">Status</span>
                                <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold ${
                                  extraction.extracted_fields?._metadata?.extraction_status === 'CONFIDENT'
                                    ? 'bg-emerald-100 text-emerald-800'
                                    : extraction.extracted_fields?._metadata?.extraction_status === 'AMBIGUOUS_FIELD_VALUE'
                                    ? 'bg-purple-100 text-purple-800'
                                    : 'bg-amber-100 text-amber-800'
                                }`}>
                                  {extraction.extracted_fields?._metadata?.extraction_status || 'PROCESSED'}
                                </span>
                              </div>
                              <div className="h-7 w-px bg-mono-lighter" />
                              <div>
                                <span className="text-[10px] uppercase tracking-wider text-mono-gray block font-semibold">Document Pages</span>
                                <span className="font-mono text-xs font-bold text-mono-black">
                                  {extraction.extracted_fields?._metadata?.page_count || 1} Page(s)
                                </span>
                              </div>
                            </div>

                            <div className="flex items-center gap-2">
                              <span className="text-[10px] uppercase tracking-wider text-mono-gray font-semibold">Calibrated Confidence:</span>
                              <div className="flex items-center gap-2">
                                <div className="w-24 h-2.5 rounded-full bg-neutral-200 overflow-hidden">
                                  <div
                                    className={`h-full rounded-full transition-all ${
                                      (extraction.confidence || 0) >= 0.85
                                        ? 'bg-emerald-500'
                                        : (extraction.confidence || 0) >= 0.60
                                        ? 'bg-amber-500'
                                        : 'bg-rose-500'
                                    }`}
                                    style={{ width: `${Math.round((extraction.confidence || 0) * 100)}%` }}
                                  />
                                </div>
                                <span className="font-bold text-mono-black font-mono">
                                  {Math.round((extraction.confidence || 0) * 100)}%
                                </span>
                              </div>
                            </div>
                          </div>

                          {/* SECTION A: Visual Instrument Inspection + Extracted Text & Layout */}
                          <div className={`grid gap-4 ${
                            workbenchLayout === 'split' ? 'grid-cols-1 lg:grid-cols-2' : 'grid-cols-1'
                          }`}>
                            {/* PANEL 1: Uploaded Image / Document Preview Viewer */}
                            {workbenchLayout !== 'data-only' && (
                              <div className="rounded-xl border border-mono-lighter overflow-hidden bg-white flex flex-col">
                                <div className="border-b border-mono-lighter bg-neutral-50 px-4 py-2.5 flex items-center justify-between">
                                  {/* Sub-Tabs: Candidate Insights vs Raw Document Preview */}
                                  <div className="flex items-center gap-1.5">
                                    <button
                                      type="button"
                                      onClick={() => setLeftPanelTab('insights')}
                                      className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-smooth flex items-center gap-1.5 ${
                                        leftPanelTab === 'insights'
                                          ? 'bg-mono-black text-white shadow-xs'
                                          : 'bg-white text-mono-gray hover:text-mono-black border border-mono-lighter'
                                      }`}
                                    >
                                      <FileText className="h-3.5 w-3.5" />
                                      <span>Official Scrutiny Note</span>
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => setLeftPanelTab('preview')}
                                      className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-smooth flex items-center gap-1.5 ${
                                        leftPanelTab === 'preview'
                                          ? 'bg-mono-black text-white shadow-xs'
                                          : 'bg-white text-mono-gray hover:text-mono-black border border-mono-lighter'
                                      }`}
                                    >
                                      <Eye className="h-3.5 w-3.5" />
                                      <span>Instrument Preview</span>
                                    </button>
                                    {selectedDoc && (
                                      <span className="text-[10px] text-mono-gray font-mono truncate hidden lg:inline ml-1" title={selectedDoc.document_name}>
                                        • {selectedDoc.document_name}
                                      </span>
                                    )}
                                  </div>

                                  {/* Viewer Controls (Visible when in Preview tab) */}
                                  {leftPanelTab === 'preview' ? (
                                    <div className="flex items-center gap-1 shrink-0">
                                      <button
                                        type="button"
                                        onClick={() => {
                                          setIsFitToScreen(!isFitToScreen);
                                          if (!isFitToScreen) setZoomLevel(100);
                                        }}
                                        className={`px-2 py-1 rounded text-[10px] font-bold border transition-smooth flex items-center gap-1 ${
                                          isFitToScreen
                                            ? 'bg-mono-black text-white border-mono-black'
                                            : 'bg-white text-mono-black border-mono-lighter hover:border-neutral-400'
                                        }`}
                                        title="Toggle fit to screen"
                                      >
                                        <Maximize2 className="h-3 w-3" />
                                        <span className="hidden sm:inline">Fit</span>
                                      </button>

                                      <button
                                        type="button"
                                        onClick={() => {
                                          setZoomLevel((prev) => Math.max(prev - 25, 25));
                                          setIsFitToScreen(false);
                                        }}
                                        className="p-1 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100"
                                        title="Zoom Out"
                                      >
                                        <ZoomOut className="h-3 w-3" />
                                      </button>

                                      <span className="text-[10px] font-mono font-bold text-mono-black px-1.5 py-0.5 rounded bg-neutral-100 min-w-[36px] text-center">
                                        {zoomLevel}%
                                      </span>

                                      <button
                                        type="button"
                                        onClick={() => {
                                          setZoomLevel((prev) => Math.min(prev + 25, 300));
                                          setIsFitToScreen(false);
                                        }}
                                        className="p-1 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100"
                                        title="Zoom In"
                                      >
                                        <ZoomIn className="h-3 w-3" />
                                      </button>

                                      <button
                                        type="button"
                                        onClick={() => setPreviewRotation((prev) => (prev + 90) % 360)}
                                        className="p-1 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100"
                                        title="Rotate 90 degrees"
                                      >
                                        <RotateCw className="h-3 w-3" />
                                      </button>

                                      <button
                                        type="button"
                                        onClick={() => {
                                          setZoomLevel(100);
                                          setIsFitToScreen(true);
                                          setPreviewRotation(0);
                                        }}
                                        className="p-1 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100"
                                        title="Reset Zoom & Orientation"
                                      >
                                        <RotateCcw className="h-3 w-3" />
                                      </button>

                                      {previewBlobUrl && (
                                        <a
                                          href={previewBlobUrl}
                                          target="_blank"
                                          rel="noreferrer"
                                          className="p-1 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 ml-1"
                                          title="Open Fullscreen in New Window"
                                        >
                                          <ExternalLink className="h-3 w-3" />
                                        </a>
                                      )}
                                    </div>
                                  ) : (
                                    <div className="flex items-center gap-2">
                                      <span className="text-[10px] font-bold text-slate-500 uppercase">Status:</span>
                                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
                                        {extraction.extracted_fields?._metadata?.extraction_status || 'PROCESSED'}
                                      </span>
                                    </div>
                                  )}
                                </div>

                                {/* Panel 1 Content: Natural Structured Government Scrutiny Note OR Document Preview */}
                                {leftPanelTab === 'insights' ? (
                                  (() => {
                                    const extFields: Record<string, any> = extraction.extracted_fields || {};
                                    const normText = (v: unknown) =>
                                      String(v ?? '')
                                        .trim()
                                        .toLowerCase()
                                        .replace(/\s+/g, ' ');

                                    // 1. FDR Number Audit
                                    const extFdrNo = extFields.fdr_number ? String(extFields.fdr_number).trim() : null;
                                    const fdrNoStatus: 'MATCHED' | 'MISMATCH' | 'MISSING' = !extFdrNo
                                      ? 'MISSING'
                                      : normText(extFdrNo) === normText(fdr.fdr_number) ||
                                        normText(extFdrNo).includes(normText(fdr.fdr_number)) ||
                                        normText(fdr.fdr_number).includes(normText(extFdrNo))
                                      ? 'MATCHED'
                                      : 'MISMATCH';

                                    // 2. Bank Name Audit
                                    const extBank = extFields.bank_name ? String(extFields.bank_name).trim() : null;
                                    const bankStatus: 'MATCHED' | 'MISMATCH' | 'MISSING' = !extBank
                                      ? 'MISSING'
                                      : normText(extBank) === normText(fdr.bank_name) ||
                                        normText(extBank).includes(normText(fdr.bank_name)) ||
                                        normText(fdr.bank_name).includes(normText(extBank))
                                      ? 'MATCHED'
                                      : 'MISMATCH';

                                    // 3. Principal Amount Audit
                                    const hasExtAmt =
                                      extFields.principal_amount !== undefined &&
                                      extFields.principal_amount !== null &&
                                      !Number.isNaN(Number(extFields.principal_amount));
                                    const extAmtNum = hasExtAmt ? Number(extFields.principal_amount) : null;
                                    const subAmtNum = Number(fdr.principal_amount);
                                    const amtStatus: 'MATCHED' | 'MISMATCH' | 'MISSING' =
                                      extAmtNum === null
                                        ? 'MISSING'
                                        : Math.abs(extAmtNum - subAmtNum) <= 1
                                        ? 'MATCHED'
                                        : 'MISMATCH';

                                    // 4. Maturity Date Audit
                                    const extMatDate = extFields.maturity_date ? String(extFields.maturity_date).trim() : null;
                                    const matStatus: 'MATCHED' | 'MISMATCH' | 'MISSING' = !extMatDate
                                      ? 'MISSING'
                                      : extMatDate === String(fdr.maturity_date).trim()
                                      ? 'MATCHED'
                                      : 'MISMATCH';

                                    // 5. Interest Rate Audit
                                    const extRate = extFields.interest_rate ? String(extFields.interest_rate).trim() : null;
                                    const subRate = fdr.interest_rate ? String(fdr.interest_rate).trim() : null;
                                    const rateStatus: 'MATCHED' | 'MISMATCH' | 'EXTRACTED' | 'MISSING' = !extRate
                                      ? 'MISSING'
                                      : !subRate
                                      ? 'EXTRACTED'
                                      : Math.abs(Number(extRate) - Number(subRate)) < 0.05
                                      ? 'MATCHED'
                                      : 'MISMATCH';

                                    // 6. AICTE Lien Clause Audit
                                    const declaredHasAicte =
                                      /aicte|member\s*secretary/i.test(fdr.joint_holder_name || '') ||
                                      /aicte|member\s*secretary/i.test(fdr.beneficiary_name || '');
                                    const receiptHasAicte = extFields.joint_with_aicte === true;
                                    const extBeneficiary = extFields.beneficiary ? String(extFields.beneficiary).trim() : null;
                                    const lienStatus: 'COMPLIANT' | 'CHECK LIEN CERT' = receiptHasAicte
                                      ? 'COMPLIANT'
                                      : 'CHECK LIEN CERT';

                                    // Dynamic Tenure computation from declared dates
                                    const computeTenureDisplay = (issueStr?: string, matStr?: string): string => {
                                      if (!issueStr || !matStr) return 'Tenure: Not Specified';
                                      const d1 = new Date(issueStr);
                                      const d2 = new Date(matStr);
                                      if (Number.isNaN(d1.getTime()) || Number.isNaN(d2.getTime()) || d2 <= d1) {
                                        return 'Tenure: Check Dates';
                                      }
                                      const months = Math.round(((d2.getTime() - d1.getTime()) / (1000 * 60 * 60 * 24)) / 30.4375);
                                      if (months >= 12 && months % 12 === 0) {
                                        const yrs = months / 12;
                                        return `Tenure: ${yrs} Year${yrs === 1 ? '' : 's'} (${months} Months)`;
                                      }
                                      return `Tenure: ${months} Month${months === 1 ? '' : 's'}`;
                                    };

                                    const coreChecks = [
                                      { label: 'FDR Number', status: fdrNoStatus },
                                      { label: 'Bank Name', status: bankStatus },
                                      { label: 'Deposit Principal', status: amtStatus },
                                      { label: 'Maturity Date', status: matStatus },
                                    ];
                                    const mismatchedFields = coreChecks
                                      .filter((c) => c.status === 'MISMATCH')
                                      .map((c) => c.label);
                                    const missingFields = coreChecks
                                      .filter((c) => c.status === 'MISSING')
                                      .map((c) => c.label);

                                    const renderAuditBadge = (
                                      st: 'MATCHED' | 'MISMATCH' | 'MISSING' | 'EXTRACTED' | 'COMPLIANT' | 'CHECK LIEN CERT'
                                    ) => {
                                      if (st === 'MATCHED' || st === 'COMPLIANT') {
                                        return (
                                          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200 whitespace-nowrap">
                                            {st}
                                          </span>
                                        );
                                      }
                                      if (st === 'MISMATCH') {
                                        return (
                                          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-200 whitespace-nowrap">
                                            MISMATCH
                                          </span>
                                        );
                                      }
                                      if (st === 'EXTRACTED') {
                                        return (
                                          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-blue-100 text-blue-800 border border-blue-200 whitespace-nowrap">
                                            EXTRACTED
                                          </span>
                                        );
                                      }
                                      return (
                                        <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-200 whitespace-nowrap">
                                          {st}
                                        </span>
                                      );
                                    };

                                    return (
                                      <div className="h-[500px] overflow-y-auto p-4 bg-slate-50/70 space-y-3.5 text-slate-900 font-sans">
                                        {/* Government Tri-Color Top Accent Bar */}
                                        <div className="h-1.5 w-full rounded-t-lg bg-gradient-to-r from-amber-500 via-white to-emerald-600 border border-slate-300" />

                                        {/* Official Government Memorandum Header */}
                                        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                                          <div className="text-center pb-2.5 border-b border-slate-200 space-y-0.5">
                                            <p className="text-[10px] font-extrabold tracking-widest text-slate-600 uppercase">
                                              Government of India • Ministry of Education
                                            </p>
                                            <h3 className="text-sm font-black tracking-tight text-slate-900 uppercase">
                                              All India Council for Technical Education (AICTE)
                                            </h3>
                                            <p className="text-[10px] text-slate-500 font-medium">
                                              Security Deposit Scrutiny & Regulatory Verification Memorandum
                                            </p>
                                          </div>

                                          {/* Official Document Reference Strip */}
                                          <div className="pt-2 flex flex-wrap items-center justify-between text-[10px] text-slate-600 gap-1.5">
                                            <div>
                                              <span className="font-semibold text-slate-500">Memorandum Ref: </span>
                                              <span className="font-mono font-bold text-slate-900">
                                                AICTE/SDM/SCRUTINY/{fdr.reference_number}
                                              </span>
                                            </div>
                                            <div>
                                              <span className="font-semibold text-slate-500">Date: </span>
                                              <span className="font-mono font-bold text-slate-900">
                                                {new Date().toLocaleDateString('en-GB', {
                                                  day: '2-digit',
                                                  month: 'short',
                                                  year: 'numeric',
                                                })}
                                              </span>
                                            </div>
                                            {mismatchedFields.length > 0 ? (
                                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-rose-50 text-rose-800 border border-rose-300">
                                                <AlertTriangle className="h-3 w-3" />
                                                DISCREPANCY FLAGGED ({mismatchedFields.length})
                                              </span>
                                            ) : missingFields.length > 0 ? (
                                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-300">
                                                <AlertTriangle className="h-3 w-3" />
                                                MANUAL SCRUTINY REQUIRED
                                              </span>
                                            ) : (
                                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-300">
                                                <CheckCircle2 className="h-3 w-3" />
                                                VERIFIED & MATCHED
                                              </span>
                                            )}
                                          </div>
                                        </div>

                                        {/* Part I: Particulars of the Fixed Deposit Instrument */}
                                        <div className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-2 shadow-xs">
                                          <div className="border-b border-slate-100 pb-1.5 flex items-center justify-between">
                                            <h5 className="text-[11px] font-bold uppercase tracking-wider text-slate-800">
                                              Part I — Particulars of the Fixed Deposit Instrument (Declared)
                                            </h5>
                                            <span className="text-[10px] font-mono text-slate-500">Form SDM-1</span>
                                          </div>
                                          <div className="grid grid-cols-2 gap-2 text-xs">
                                            <div className="p-2 rounded bg-slate-50 border border-slate-100">
                                              <span className="text-[10px] text-slate-500 block">Scheduled Custodian Bank</span>
                                              <strong className="text-slate-900 block truncate">{fdr.bank_name}</strong>
                                              <span className="text-[10px] text-slate-500 font-mono">
                                                IFSC: {fdr.ifsc_code || extFields.ifsc_code || 'Not Specified'}
                                              </span>
                                            </div>
                                            <div className="p-2 rounded bg-slate-50 border border-slate-100">
                                              <span className="text-[10px] text-slate-500 block">FDR Certificate Number</span>
                                              <strong className="font-mono text-slate-900 block">{fdr.fdr_number}</strong>
                                              <span className="text-[10px] text-slate-500 font-mono">
                                                Branch: {fdr.branch_name || extFields.branch_name || 'Not Specified'}
                                              </span>
                                            </div>
                                            <div className="p-2 rounded bg-slate-50 border border-slate-100">
                                              <span className="text-[10px] text-slate-500 block">Principal Deposit Corpus</span>
                                              <strong className="font-mono text-slate-900 block">
                                                {fdr.currency}{' '}
                                                {Number(fdr.principal_amount).toLocaleString('en-IN', {
                                                  minimumFractionDigits: 2,
                                                })}
                                              </strong>
                                              <span
                                                className={`text-[10px] font-semibold ${
                                                  declaredHasAicte ? 'text-emerald-700' : 'text-amber-700'
                                                }`}
                                              >
                                                {declaredHasAicte ? 'AICTE Joint Lien Declared' : 'Institutional Holder'}
                                              </span>
                                            </div>
                                            <div className="p-2 rounded bg-slate-50 border border-slate-100">
                                              <span className="text-[10px] text-slate-500 block">Statutory Validity Period</span>
                                              <strong className="font-mono text-slate-900 block">
                                                {fdr.issue_date} to {fdr.maturity_date}
                                              </strong>
                                              <span className="text-[10px] text-indigo-700 font-semibold">
                                                {computeTenureDisplay(fdr.issue_date, fdr.maturity_date)}
                                              </span>
                                            </div>
                                          </div>
                                        </div>

                                        {/* Part II: Comparative Parameter Scrutiny Table */}
                                        <div className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-2 shadow-xs">
                                          <div className="border-b border-slate-100 pb-1.5 flex items-center justify-between">
                                            <h5 className="text-[11px] font-bold uppercase tracking-wider text-slate-800">
                                              Part II — Comparative Parameter Scrutiny Table
                                            </h5>
                                            <span className="text-[10px] text-slate-500 font-medium">
                                              Live OCR Reconciliation
                                            </span>
                                          </div>
                                          <div className="overflow-x-auto">
                                            <table className="w-full text-left text-xs border border-slate-200 rounded-lg overflow-hidden">
                                              <thead className="bg-slate-100 text-[10px] font-bold text-slate-600 uppercase border-b border-slate-200">
                                                <tr>
                                                  <th className="py-2 px-2.5 w-8">#</th>
                                                  <th className="py-2 px-2.5">Statutory Parameter</th>
                                                  <th className="py-2 px-2.5">Applicant Portal Declaration</th>
                                                  <th className="py-2 px-2.5">Bank Receipt OCR Finding</th>
                                                  <th className="py-2 px-2.5 text-center">Audit Result</th>
                                                </tr>
                                              </thead>
                                              <tbody className="divide-y divide-slate-100 text-[11px]">
                                                <tr>
                                                  <td className="py-2 px-2.5 font-bold text-slate-500">1</td>
                                                  <td className="py-2 px-2.5 font-semibold text-slate-800">FDR Number</td>
                                                  <td className="py-2 px-2.5 font-mono text-slate-900">{fdr.fdr_number}</td>
                                                  <td
                                                    className={`py-2 px-2.5 font-mono ${
                                                      fdrNoStatus === 'MISMATCH'
                                                        ? 'text-rose-700 font-bold'
                                                        : extFdrNo
                                                        ? 'text-slate-900'
                                                        : 'text-slate-400 italic'
                                                    }`}
                                                  >
                                                    {extFdrNo || 'Not Detected'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-center">{renderAuditBadge(fdrNoStatus)}</td>
                                                </tr>
                                                <tr>
                                                  <td className="py-2 px-2.5 font-bold text-slate-500">2</td>
                                                  <td className="py-2 px-2.5 font-semibold text-slate-800">Bank Name</td>
                                                  <td className="py-2 px-2.5 text-slate-900">{fdr.bank_name}</td>
                                                  <td
                                                    className={`py-2 px-2.5 ${
                                                      bankStatus === 'MISMATCH'
                                                        ? 'text-rose-700 font-bold'
                                                        : extBank
                                                        ? 'text-slate-900'
                                                        : 'text-slate-400 italic'
                                                    }`}
                                                  >
                                                    {extBank || 'Not Detected'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-center">{renderAuditBadge(bankStatus)}</td>
                                                </tr>
                                                <tr>
                                                  <td className="py-2 px-2.5 font-bold text-slate-500">3</td>
                                                  <td className="py-2 px-2.5 font-semibold text-slate-800">Deposit Principal</td>
                                                  <td className="py-2 px-2.5 font-mono text-slate-900">
                                                    ₹{subAmtNum.toLocaleString('en-IN')}
                                                  </td>
                                                  <td
                                                    className={`py-2 px-2.5 font-mono ${
                                                      amtStatus === 'MISMATCH'
                                                        ? 'text-rose-700 font-bold'
                                                        : extAmtNum !== null
                                                        ? 'text-slate-900'
                                                        : 'text-slate-400 italic'
                                                    }`}
                                                  >
                                                    {extAmtNum !== null ? `₹${extAmtNum.toLocaleString('en-IN')}` : 'Not Detected'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-center">{renderAuditBadge(amtStatus)}</td>
                                                </tr>
                                                <tr>
                                                  <td className="py-2 px-2.5 font-bold text-slate-500">4</td>
                                                  <td className="py-2 px-2.5 font-semibold text-slate-800">Maturity Date</td>
                                                  <td className="py-2 px-2.5 font-mono text-slate-900">{fdr.maturity_date}</td>
                                                  <td
                                                    className={`py-2 px-2.5 font-mono ${
                                                      matStatus === 'MISMATCH'
                                                        ? 'text-rose-700 font-bold'
                                                        : extMatDate
                                                        ? 'text-slate-900'
                                                        : 'text-slate-400 italic'
                                                    }`}
                                                  >
                                                    {extMatDate || 'Not Detected'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-center">{renderAuditBadge(matStatus)}</td>
                                                </tr>
                                                <tr>
                                                  <td className="py-2 px-2.5 font-bold text-slate-500">5</td>
                                                  <td className="py-2 px-2.5 font-semibold text-slate-800">Interest Rate</td>
                                                  <td className="py-2 px-2.5 font-mono text-slate-900">
                                                    {subRate ? `${subRate}% p.a.` : 'Not Specified'}
                                                  </td>
                                                  <td
                                                    className={`py-2 px-2.5 font-mono ${
                                                      rateStatus === 'MISMATCH'
                                                        ? 'text-rose-700 font-bold'
                                                        : extRate
                                                        ? 'text-slate-900'
                                                        : 'text-slate-400 italic'
                                                    }`}
                                                  >
                                                    {extRate ? `${extRate}% p.a.` : 'Not Detected'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-center">{renderAuditBadge(rateStatus)}</td>
                                                </tr>
                                                <tr>
                                                  <td className="py-2 px-2.5 font-bold text-slate-500">6</td>
                                                  <td className="py-2 px-2.5 font-semibold text-slate-800">Holder / Lien Clause</td>
                                                  <td className="py-2 px-2.5 text-slate-900 truncate max-w-[140px]">
                                                    {fdr.joint_holder_name || fdr.beneficiary_name || 'Pledged to AICTE'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-slate-900">
                                                    {receiptHasAicte
                                                      ? 'AICTE Joint Lien Endorsed'
                                                      : extBeneficiary
                                                      ? `${extBeneficiary} (Single Name)`
                                                      : 'AICTE Lien Not Stated on Face'}
                                                  </td>
                                                  <td className="py-2 px-2.5 text-center">{renderAuditBadge(lienStatus)}</td>
                                                </tr>
                                              </tbody>
                                            </table>
                                          </div>
                                        </div>

                                        {/* Part III: Regulatory Observation & Verification Directive */}
                                        <div className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-2 shadow-xs">
                                          <h5 className="text-[11px] font-bold uppercase tracking-wider text-slate-800">
                                            Part III — Scrutiny Finding & Recommendation
                                          </h5>
                                          {mismatchedFields.length > 0 ? (
                                            <p className="text-[11px] text-rose-900 leading-relaxed bg-rose-50 p-2.5 rounded-lg border border-rose-200">
                                              <strong>Scrutiny Discrepancy Alert:</strong> Automated optical inspection of{' '}
                                              <span className="font-mono font-semibold">{selectedDoc?.document_name}</span>{' '}
                                              detected {mismatchedFields.length} statutory mismatch(es) against portal declaration{' '}
                                              <span className="font-mono font-semibold">{fdr.reference_number}</span> in:{' '}
                                              <strong>{mismatchedFields.join(', ')}</strong>. Core Banking System (CBS) clearance is
                                              held pending institutional rectification or authorized officer waiver in Section C.
                                            </p>
                                          ) : missingFields.length > 0 ? (
                                            <p className="text-[11px] text-amber-900 leading-relaxed bg-amber-50 p-2.5 rounded-lg border border-amber-200">
                                              <strong>Manual Verification Notice:</strong> Automated OCR extracted{' '}
                                              {4 - missingFields.length} of 4 core statutory fields from{' '}
                                              <span className="font-mono font-semibold">{selectedDoc?.document_name}</span> (unable to
                                              auto-detect: <strong>{missingFields.join(', ')}</strong>). Officer should visually inspect
                                              the physical bank receipt proof below before CBS confirmation.
                                            </p>
                                          ) : (
                                            <p className="text-[11px] text-emerald-950 leading-relaxed bg-emerald-50/70 p-2.5 rounded-lg border border-emerald-200">
                                              Certified that the Fixed Deposit Receipt (
                                              <span className="font-mono font-semibold">{selectedDoc?.document_name}</span>) uploaded by
                                              the educational institution has been scrutinized in accordance with the AICTE Approval
                                              Process Handbook. All core banking parameters (FDR No.{' '}
                                              <span className="font-mono font-semibold">{extFdrNo}</span>, {extBank}, Principal ₹
                                              {extAmtNum?.toLocaleString('en-IN')}, Maturity {extMatDate}) match the applicant&apos;s
                                              portal submission. Cleared for Core Banking System (CBS) SFMS confirmation.
                                            </p>
                                          )}
                                        </div>

                                        {/* Part IV: Official Sign-off & Seal Block */}
                                        <div className="rounded-xl border border-slate-200 bg-white p-3.5 flex flex-wrap items-center justify-between gap-3 text-[10px] text-slate-600 shadow-xs">
                                          <div>
                                            <span className="text-slate-500 font-semibold block">Digital Verification Digest:</span>
                                            <span className="font-mono font-bold text-slate-800">
                                              SHA-256: {selectedDoc?.checksum_sha256 ? `${selectedDoc.checksum_sha256.substring(0, 28)}...` : 'Pending'} ({selectedDoc?.integrity_status || 'VERIFIED'})
                                            </span>
                                          </div>
                                          <div className="text-right">
                                            <span className="font-bold text-slate-900 block uppercase">
                                              Authorized Scrutiny Directorate
                                            </span>
                                            <span className="text-slate-500">
                                              AICTE Approval Bureau, New Delhi
                                            </span>
                                          </div>
                                        </div>
                                      </div>
                                    );
                                  })()
                                ) : (
                                  /* Viewer Canvas */
                                  <div className={`relative w-full ${
                                    workbenchLayout === 'image-only' ? 'h-[650px]' : 'h-[500px]'
                                  } bg-neutral-900 overflow-auto flex items-center justify-center p-4`}>
                                    {isPreviewLoading ? (
                                      <div className="flex flex-col items-center gap-2 text-white">
                                        <LoadingSpinner size="md" />
                                        <span className="text-xs text-neutral-400">Loading document image...</span>
                                      </div>
                                    ) : previewBlobUrl ? (
                                      isPdfDoc ? (
                                        <iframe
                                          src={previewBlobUrl}
                                          title="PDF Document Scrutiny Viewer"
                                          className="w-full h-full border-0 rounded-lg bg-white"
                                        />
                                      ) : (
                                        <div
                                          className="relative inline-block transition-transform duration-150 ease-out"
                                          style={{
                                            transform: `scale(${zoomLevel / 100}) rotate(${previewRotation}deg)`,
                                            transformOrigin: 'center center',
                                          }}
                                        >
                                          <img
                                            src={previewBlobUrl}
                                            alt={selectedDoc?.document_name || 'Uploaded FDR Document'}
                                            className={`rounded shadow-2xl select-none ${
                                              isFitToScreen ? 'max-w-full max-h-[460px] object-contain' : 'max-w-none'
                                            }`}
                                          />
                                        </div>
                                      )
                                    ) : (
                                      <div className="text-center text-neutral-400">
                                        <ImageIcon className="h-10 w-10 mx-auto mb-2 opacity-40" />
                                        <p className="text-xs font-semibold">No Image Preview Available</p>
                                        <p className="text-[10px] text-neutral-500 mt-1">Select an attached file to preview</p>
                                      </div>
                                    )}
                                  </div>
                                )}
                              </div>
                            )}

                            {/* PANEL 2: Clean Structured OCR Extraction Table (Table-Only Output) */}
                            {workbenchLayout !== 'image-only' && (
                              <div className="rounded-xl border border-mono-lighter overflow-hidden bg-white flex flex-col">
                                <div className="border-b border-mono-lighter bg-neutral-50 px-4 py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                                  <div className="flex items-center gap-2">
                                    <Table className="h-4 w-4 text-mono-black" />
                                    <div>
                                      <span className="text-xs font-bold text-mono-black uppercase tracking-wider block">
                                        Extracted Structured FDR Table (16 Parameters)
                                      </span>
                                      <span className="text-[10px] text-mono-gray">
                                        Clean, ISO-normalized OCR output ready for compliance verification & PDF export
                                      </span>
                                    </div>
                                  </div>

                                  <div className="flex flex-wrap items-center gap-1.5">
                                    {(['ALL', 'EXTRACTED', 'MISSING', 'AMBIGUOUS'] as const).map((filter) => (
                                      <button
                                        key={filter}
                                        type="button"
                                        onClick={() => setOcrFieldFilter(filter)}
                                        className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase transition-smooth ${
                                          ocrFieldFilter === filter
                                            ? 'bg-mono-black text-white'
                                            : 'bg-white border border-mono-lighter text-mono-gray hover:text-mono-black'
                                        }`}
                                      >
                                        {filter}
                                      </button>
                                    ))}
                                    <button
                                      type="button"
                                      onClick={handleDownloadExtractionPdf}
                                      disabled={isDownloadingPdf}
                                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-700 text-white text-[10px] font-bold hover:bg-emerald-800 transition-smooth ml-1 disabled:opacity-50"
                                      title="Download Extracted OCR Table as PDF"
                                    >
                                      <Download className="h-3 w-3" />
                                      <span>{isDownloadingPdf ? 'Generating...' : 'PDF Report'}</span>
                                    </button>
                                  </div>
                                </div>

                                <div className={`overflow-auto ${
                                  workbenchLayout === 'data-only' ? 'max-h-[700px]' : 'max-h-[500px]'
                                }`}>
                                  <table className="w-full text-left text-xs">
                                    <thead className="border-b border-mono-lighter bg-neutral-50/90 text-[10px] font-semibold text-mono-gray uppercase tracking-wider sticky top-0 z-10">
                                      <tr>
                                        <th className="px-4 py-2.5">Parameter</th>
                                        <th className="px-4 py-2.5">Extracted Value</th>
                                        <th className="px-4 py-2.5">Normalized Value</th>
                                        <th className="px-4 py-2.5">Confidence</th>
                                        <th className="px-4 py-2.5">Status</th>
                                        {workbenchLayout === 'data-only' && (
                                          <th className="px-4 py-2.5">Verification Evidence</th>
                                        )}
                                      </tr>
                                    </thead>
                                    <tbody className="divide-y divide-mono-lighter">
                                      {(() => {
                                        const descriptors: Record<string, any> =
                                          (extraction.extracted_fields?._metadata?.descriptors as Record<string, any>) ||
                                          (extraction.extracted_fields?.fields as Record<string, any>) ||
                                          {};
                                        const fieldsList = [
                                          { key: 'bank_name', label: '1. Bank Name' },
                                          { key: 'branch_name', label: '2. Branch Name' },
                                          { key: 'ifsc_code', label: '3. IFSC Code' },
                                          { key: 'fdr_number', label: '4. FDR Number' },
                                          { key: 'principal_amount', label: '5. Principal Amount' },
                                          { key: 'currency', label: '6. Currency' },
                                          { key: 'issue_date', label: '7. Issue Date' },
                                          { key: 'maturity_date', label: '8. Maturity Date' },
                                          { key: 'interest_rate', label: '9. Interest Rate' },
                                          { key: 'tenure_months', label: '10. Tenure (Months)' },
                                          { key: 'joint_with_aicte', label: '11. AICTE Joint Lien' },
                                          { key: 'beneficiary', label: '12. Beneficiary Name' },
                                          { key: 'account_number', label: '13. Account Number' },
                                          { key: 'doc_type', label: '14. Document Type' },
                                          { key: 'nominee', label: '15. Nominee' },
                                          { key: 'remarks', label: '16. Remarks / Lien' },
                                        ];

                                        const cleanStr = (val: unknown): string | null => {
                                          if (val === undefined || val === null) return null;
                                          if (typeof val === 'boolean') return val ? 'Yes' : 'No';
                                          const s = String(val)
                                            .replace(/[|~^_]+/g, ' ')
                                            .replace(/\s{2,}/g, ' ')
                                            .trim();
                                          return s.length > 0 ? s : null;
                                        };

                                        const filtered = fieldsList.filter((item) => {
                                          const desc = descriptors[item.key] || {};
                                          const rawVal = extraction.extracted_fields?.[item.key] ?? desc.raw_value;
                                          const status =
                                            desc.status || (rawVal !== undefined && rawVal !== null ? 'extracted' : 'missing');
                                          if (ocrFieldFilter === 'ALL') return true;
                                          if (ocrFieldFilter === 'EXTRACTED') return status === 'extracted';
                                          if (ocrFieldFilter === 'MISSING') return status === 'missing';
                                          if (ocrFieldFilter === 'AMBIGUOUS')
                                            return status === 'ambiguous' || status === 'needs_review';
                                          return true;
                                        });

                                        return filtered.map((item) => {
                                          const desc = descriptors[item.key] || {};
                                          const rawVal = extraction.extracted_fields?.[item.key] ?? desc.raw_value;
                                          const normVal = desc.normalized_value ?? rawVal;
                                          const conf =
                                            typeof desc.confidence === 'number'
                                              ? desc.confidence
                                              : rawVal !== undefined && rawVal !== null
                                              ? 0.90
                                              : 0.0;
                                          const status =
                                            desc.status || (rawVal !== undefined && rawVal !== null ? 'extracted' : 'missing');
                                          const evidence =
                                            cleanStr(
                                              desc.evidence_text ||
                                                extraction.extracted_fields?._metadata?.evidence?.[item.key]
                                            ) || '—';

                                          let displayRaw = cleanStr(desc.raw_value ?? rawVal);
                                          let displayNorm = cleanStr(normVal);

                                          if (item.key === 'principal_amount' && displayNorm && !Number.isNaN(Number(displayNorm))) {
                                            const formattedAmt = Number(displayNorm).toLocaleString('en-IN', {
                                              minimumFractionDigits: 2,
                                              maximumFractionDigits: 2,
                                            });
                                            displayRaw = `₹${formattedAmt}`;
                                          }

                                          return (
                                            <tr key={item.key} className="hover:bg-neutral-50/80 transition-smooth">
                                              <td className="px-4 py-2.5 font-semibold text-mono-black whitespace-nowrap">
                                                {item.label}
                                              </td>
                                              <td className="px-4 py-2.5 font-medium text-mono-dark">
                                                {displayRaw ? (
                                                  <span className="text-mono-black">{displayRaw}</span>
                                                ) : (
                                                  <span className="text-mono-gray italic">Not Detected</span>
                                                )}
                                              </td>
                                              <td className="px-4 py-2.5 font-mono text-mono-black font-semibold">
                                                {displayNorm ? (
                                                  displayNorm
                                                ) : (
                                                  <span className="text-mono-gray italic">—</span>
                                                )}
                                              </td>
                                              <td className="px-4 py-2.5 whitespace-nowrap">
                                                {displayRaw ? (
                                                  <div className="flex items-center gap-1.5">
                                                    <div className="w-12 h-1.5 rounded-full bg-neutral-200 overflow-hidden">
                                                      <div
                                                        className="h-full bg-emerald-500 rounded-full"
                                                        style={{ width: `${Math.round(conf * 100)}%` }}
                                                      />
                                                    </div>
                                                    <span className="text-[10px] font-mono text-mono-dark font-semibold">
                                                      {Math.round(conf * 100)}%
                                                    </span>
                                                  </div>
                                                ) : (
                                                  <span className="text-[10px] text-mono-gray">0%</span>
                                                )}
                                              </td>
                                              <td className="px-4 py-2.5">
                                                <span
                                                  className={`inline-flex rounded-full px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider ${
                                                    status === 'extracted'
                                                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                                      : status === 'ambiguous'
                                                      ? 'bg-amber-50 text-amber-700 border border-amber-200'
                                                      : status === 'needs_review'
                                                      ? 'bg-purple-50 text-purple-700 border border-purple-200'
                                                      : 'bg-rose-50 text-rose-700 border border-rose-200'
                                                  }`}
                                                >
                                                  {status}
                                                </span>
                                              </td>
                                              {workbenchLayout === 'data-only' && (
                                                <td className="px-4 py-2.5 text-[11px] text-mono-gray max-w-xs truncate">
                                                  {evidence}
                                                </td>
                                              )}
                                            </tr>
                                          );
                                        });
                                      })()}
                                    </tbody>
                                  </table>
                                </div>
                              </div>
                            )}
                          </div>
                        </>
                      ) : (
                        <div className="rounded-xl border border-dashed border-mono-lighter bg-neutral-50/70 p-4 text-center">
                          <FileText className="h-6 w-6 text-mono-gray mx-auto mb-1.5 opacity-50" />
                          <p className="font-semibold text-xs text-mono-black">Automated OCR Extraction Record Pending</p>
                          <p className="text-[11px] text-mono-gray mt-0.5">Click "Reprocess OCR" above to extract the 16 structured parameters. The uploaded physical instrument proof is displayed below for direct scrutiny reconciliation.</p>
                        </div>
                      )}

                          {/* ============================================================== */}
                          {/* UPLOADED FDR RECEIPT DISPLAY (DIRECTLY ABOVE SECTION C) */}
                          {/* Strictly displays ONLY the uploaded Bank Receipt (FDR_RECEIPT / FDR_COPY) */}
                          {/* ============================================================== */}
                          <div className="w-full rounded-2xl border border-mono-lighter bg-white shadow-xs overflow-hidden">
                            {/* Header */}
                            <div className="border-b border-mono-lighter bg-neutral-50 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
                              <div className="flex items-center gap-3">
                                <div className="w-8 h-8 rounded-lg bg-mono-black text-white flex items-center justify-center shrink-0">
                                  <FileText className="h-4 w-4" />
                                </div>
                                <div>
                                  <div className="flex items-center gap-2">
                                    <span className="text-xs font-bold text-mono-black uppercase tracking-wider">
                                      Uploaded FDR Bank Receipt (Physical Instrument Proof)
                                    </span>
                                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300">
                                      {bankReceiptDoc?.document_type?.replace(/_/g, ' ') || 'BANK FDR RECEIPT'}
                                    </span>
                                  </div>
                                  <p className="text-[11px] text-mono-gray">
                                    Dedicated view of the original Bank Fixed Deposit Receipt uploaded for this FDR (supporting letters & certificates are excluded from this frame).
                                  </p>
                                </div>
                              </div>

                              {/* Toolbar Controls */}
                              <div className="flex items-center gap-1.5">
                                {receiptBlobUrl && (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() => setReceiptZoomLevel((prev) => Math.max(prev - 25, 25))}
                                      className="p-1.5 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 transition-smooth"
                                      title="Zoom Out"
                                    >
                                      <ZoomOut className="h-3.5 w-3.5" />
                                    </button>
                                    <span className="text-[10px] font-mono font-bold text-mono-black px-2 py-1 rounded bg-neutral-100 min-w-[40px] text-center">
                                      {receiptZoomLevel}%
                                    </span>
                                    <button
                                      type="button"
                                      onClick={() => setReceiptZoomLevel((prev) => Math.min(prev + 25, 300))}
                                      className="p-1.5 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 transition-smooth"
                                      title="Zoom In"
                                    >
                                      <ZoomIn className="h-3.5 w-3.5" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => setReceiptRotation((prev) => (prev + 90) % 360)}
                                      className="p-1.5 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 transition-smooth"
                                      title="Rotate 90 degrees"
                                    >
                                      <RotateCw className="h-3.5 w-3.5" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setReceiptZoomLevel(100);
                                        setReceiptRotation(0);
                                      }}
                                      className="p-1.5 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 transition-smooth"
                                      title="Reset Zoom & Orientation"
                                    >
                                      <RotateCcw className="h-3.5 w-3.5" />
                                    </button>
                                    <a
                                      href={receiptBlobUrl}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="p-1.5 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 transition-smooth"
                                      title="Open Fullscreen in New Tab"
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" />
                                    </a>
                                    {bankReceiptDoc && (
                                      <button
                                        type="button"
                                        onClick={() => handleDownloadDoc(bankReceiptDoc.id, bankReceiptDoc.document_name)}
                                        className="p-1.5 rounded text-mono-black border border-mono-lighter bg-white hover:bg-neutral-100 transition-smooth"
                                        title="Download Uploaded Bank Receipt"
                                      >
                                        <Download className="h-3.5 w-3.5" />
                                      </button>
                                    )}
                                  </>
                                )}
                              </div>
                            </div>

                            {/* Document Preview Canvas */}
                            <div className="relative w-full h-[520px] bg-neutral-900/95 overflow-auto flex items-center justify-center p-4">
                              {isReceiptLoading ? (
                                <div className="flex flex-col items-center gap-2 text-white">
                                  <LoadingSpinner size="lg" />
                                  <span className="text-xs text-neutral-300">Loading uploaded Bank FDR receipt preview...</span>
                                </div>
                              ) : receiptBlobUrl && bankReceiptDoc ? (
                                isReceiptPdfDoc ? (
                                  <iframe
                                    src={receiptBlobUrl}
                                    title="Uploaded Bank FDR Receipt Preview"
                                    className="w-full h-full border-0 rounded-lg bg-white shadow-lg"
                                  />
                                ) : (
                                  <div
                                    className="relative inline-block transition-transform duration-150 ease-out"
                                    style={{
                                      transform: `scale(${receiptZoomLevel / 100}) rotate(${receiptRotation}deg)`,
                                      transformOrigin: 'center center',
                                    }}
                                  >
                                    <img
                                      src={receiptBlobUrl}
                                      alt={bankReceiptDoc.document_name || 'Uploaded Bank FDR Receipt'}
                                      className="rounded-lg shadow-2xl select-none max-w-full max-h-[480px] object-contain bg-white border border-neutral-700"
                                    />
                                  </div>
                                )
                              ) : (
                                <div className="text-center text-neutral-400 py-12">
                                  <ImageIcon className="h-12 w-12 mx-auto mb-3 opacity-40" />
                                  <p className="text-sm font-semibold text-neutral-300">No Bank Receipt Uploaded Yet</p>
                                  <p className="text-xs text-neutral-500 mt-1">Upload an FDR Bank Receipt PDF or image to view the physical instrument proof here.</p>
                                </div>
                              )}
                            </div>

                            {/* Footer Bar */}
                            {bankReceiptDoc && (
                              <div className="border-t border-mono-lighter bg-neutral-50 px-4 py-2.5 flex flex-wrap items-center justify-between text-xs text-mono-gray">
                                <div className="flex flex-wrap items-center gap-3">
                                  <span className="font-semibold text-mono-black">{bankReceiptDoc.document_name}</span>
                                  <span>•</span>
                                  <span>{(bankReceiptDoc.file_size_bytes ? bankReceiptDoc.file_size_bytes / 1024 : 0).toFixed(1)} KB</span>
                                  <span>•</span>
                                  <span className="font-mono text-[11px]">SHA-256: {bankReceiptDoc.checksum_sha256?.substring(0, 20)}...</span>
                                </div>
                                <div className="flex items-center gap-2">
                                  <span
                                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                                      bankReceiptDoc.integrity_status === 'VERIFIED'
                                        ? 'bg-emerald-100 text-emerald-800'
                                        : 'bg-amber-100 text-amber-800'
                                    }`}
                                  >
                                    <CheckCircle2 className="h-3 w-3" />
                                    {bankReceiptDoc.integrity_status || 'VERIFIED'}
                                  </span>
                                </div>
                              </div>
                            )}
                          </div>

                          {/* SECTION C: Side-by-Side Discrepancy & Scrutiny Review */}
                          <div className="w-full rounded-xl border border-mono-lighter overflow-hidden bg-white">
                            <div className="border-b border-mono-lighter bg-neutral-50 px-4 py-3 flex items-center justify-between">
                              <div>
                                <span className="text-xs font-bold text-mono-black uppercase tracking-wider">
                                  Section C: Discrepancy & Scrutiny Comparison
                                </span>
                                <p className="text-[10px] text-mono-gray">
                                  Direct reconciliation between applicant declared values and Docling extraction findings
                                </p>
                              </div>
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                                  discrepancies.filter((d) => d.status === 'OPEN').length === 0
                                    ? 'bg-emerald-100 text-emerald-800'
                                    : 'bg-rose-100 text-rose-800'
                                }`}
                              >
                                {discrepancies.filter((d) => d.status === 'OPEN').length} Open Discrepanc
                                {discrepancies.filter((d) => d.status === 'OPEN').length === 1 ? 'y' : 'ies'}
                              </span>
                            </div>

                            <div className="p-4">
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                <div className="rounded-lg border border-mono-lighter bg-neutral-50 p-3 space-y-2">
                                  <span className="text-[10px] font-bold text-mono-gray uppercase tracking-wider block">
                                    Applicant Submitted Form Values
                                  </span>
                                  <div className="space-y-1 text-xs">
                                    <div className="flex justify-between py-1 border-b border-mono-lighter">
                                      <span className="text-mono-gray">FDR Number:</span>
                                      <strong className="font-mono text-mono-black">{fdr.fdr_number}</strong>
                                    </div>
                                    <div className="flex justify-between py-1 border-b border-mono-lighter">
                                      <span className="text-mono-gray">Issuing Bank:</span>
                                      <strong className="text-mono-black">{fdr.bank_name}</strong>
                                    </div>
                                    <div className="flex justify-between py-1 border-b border-mono-lighter">
                                      <span className="text-mono-gray">Principal Amount:</span>
                                      <strong className="font-mono text-mono-black">
                                        {fdr.currency} {fdr.principal_amount}
                                      </strong>
                                    </div>
                                    <div className="flex justify-between py-1">
                                      <span className="text-mono-gray">Maturity Date:</span>
                                      <strong className="font-mono text-mono-black">{fdr.maturity_date}</strong>
                                    </div>
                                  </div>
                                </div>

                                <div className="rounded-lg border border-mono-lighter bg-neutral-50 p-3 space-y-2">
                                  <span className="text-[10px] font-bold text-mono-gray uppercase tracking-wider block">
                                    Docling OCR Candidate Extracted Values
                                  </span>
                                  <div className="space-y-1 text-xs">
                                    <div className="flex justify-between py-1 border-b border-mono-lighter">
                                      <span className="text-mono-gray">FDR Number:</span>
                                      <strong className="font-mono text-mono-black">
                                        {extraction?.extracted_fields?.fdr_number || '—'}
                                      </strong>
                                    </div>
                                    <div className="flex justify-between py-1 border-b border-mono-lighter">
                                      <span className="text-mono-gray">Issuing Bank:</span>
                                      <strong className="text-mono-black">
                                        {extraction?.extracted_fields?.bank_name || '—'}
                                      </strong>
                                    </div>
                                    <div className="flex justify-between py-1 border-b border-mono-lighter">
                                      <span className="text-mono-gray">Principal Amount:</span>
                                      <strong className="font-mono text-mono-black">
                                        {extraction?.extracted_fields?.currency || 'INR'}{' '}
                                        {String(extraction?.extracted_fields?.principal_amount || '—')}
                                      </strong>
                                    </div>
                                    <div className="flex justify-between py-1">
                                      <span className="text-mono-gray">Maturity Date:</span>
                                      <strong className="font-mono text-mono-black">
                                        {extraction?.extracted_fields?.maturity_date || '—'}
                                      </strong>
                                    </div>
                                  </div>
                                </div>
                              </div>

                              {discrepancies.length > 0 && (
                                <div className="mt-4 pt-4 border-t border-mono-lighter">
                                  <span className="text-[10px] font-bold uppercase tracking-wider text-mono-gray block mb-2">
                                    Discrepancy Resolution Desk
                                  </span>
                                  <div className="space-y-2">
                                    {discrepancies.map((disc) => (
                                      <div
                                        key={disc.id}
                                        className="flex items-center justify-between p-3 rounded-lg border border-mono-lighter bg-white text-xs"
                                      >
                                        <div className="space-y-0.5">
                                          <div className="flex items-center gap-2">
                                            <strong className="font-mono text-mono-black uppercase">{disc.field_name}</strong>
                                            <StatusBadge status={disc.severity} type="severity" size="sm" />
                                            <StatusBadge status={disc.status} size="sm" />
                                          </div>
                                          <div className="text-[11px] text-mono-gray">
                                            Declared: <span className="font-mono text-mono-black">{disc.submitted_value}</span>{' '}
                                            | Extracted:{' '}
                                            <span className="font-mono text-mono-black">{disc.extracted_value}</span>
                                          </div>
                                        </div>

                                        <div>
                                          {disc.status === 'OPEN' && canVerify ? (
                                            <Button
                                              size="sm"
                                              variant="outline"
                                              onClick={() => {
                                                setSelectedDiscrepancy(disc);
                                                setResolutionNote('');
                                              }}
                                            >
                                              Resolve / Waive
                                            </Button>
                                          ) : (
                                            <span className="text-[11px] text-mono-gray italic">
                                              {disc.resolution_note || 'Resolved'}
                                            </span>
                                          )}
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                  </>
                );
              })()}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Bank Verification */}
      {activeTab === 'verification' && (
        <div className="space-y-6 animate-fade-in">
          <SimulatedBanner
            providerName={verifyProvider === 'PRISM' ? 'Stoplight Prism Mock Server (OpenAPI 3.1.0)' : 'AICTE Bank CBS Simulator'}
            message={
              verifyProvider === 'PRISM'
                ? 'Active Mode: Stoplight Prism contract-driven mock server running in container aicte_fdr_prism on port 4010. Validates requests against openapi/bank-verification-api.yaml.'
                : 'Active Mode: Simulated mock provider. Match and discrepancy outcomes reflect test fixture scenarios.'
            }
          />

          {/* Trigger Console */}
          {canVerify && (
            <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-mono-black">Dispatch Bank Verification Check</h3>
                  <p className="text-xs text-mono-gray">
                    Executes an automated query against the banking verification gateway to confirm instrument authenticity, principal, tenure, and AICTE lien.
                  </p>
                </div>
                <span className="rounded bg-neutral-100 px-2 py-0.5 text-[10px] font-semibold text-mono-dark border border-mono-lighter">
                  Provider: {verifyProvider}
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <div>
                  <label className="block text-[10px] font-semibold text-mono-gray uppercase tracking-wider mb-1">
                    Gateway Provider
                  </label>
                  <select
                    value={verifyProvider}
                    onChange={(e) => setVerifyProvider(e.target.value as typeof verifyProvider)}
                    className="rounded-lg border border-mono-lighter bg-white px-3 py-2 text-xs text-mono-black font-medium"
                  >
                    <option value="PRISM">Stoplight Prism Mock Server (OpenAPI 3.1.0)</option>
                    <option value="SIMULATED">Local Synthetic Simulator</option>
                    <option value="SANDBOX">Scheduled Bank CBS Sandbox Gateway</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[10px] font-semibold text-mono-gray uppercase tracking-wider mb-1">
                    Verification Scenario
                  </label>
                  <select
                    value={verifyScenario}
                    onChange={(e) => setVerifyScenario(e.target.value)}
                    className="rounded-lg border border-mono-lighter bg-white px-3 py-2 text-xs text-mono-black font-medium"
                  >
                    <option value="MATCH">MATCH: Confirmed Deposit (All Fields Match)</option>
                    <option value="MISMATCH_AMOUNT">MISMATCH_AMOUNT: Principal Balance Mismatch</option>
                    <option value="MISMATCH_IDENTIFIER">MISMATCH_IDENTIFIER: Branch IFSC / Cert Mismatch</option>
                    <option value="MISMATCH_DATE">MISMATCH_DATE: Maturity Date / Tenure Mismatch</option>
                    <option value="EXPIRED">EXPIRED: Deposit Liquidated or Closed at Bank</option>
                    <option value="UNSUPPORTED_FIELDS">UNSUPPORTED_FIELDS: Confirmed with Unsupported Subfields</option>
                    <option value="NOT_FOUND">NOT_FOUND: Instrument Not Found (HTTP 404)</option>
                    <option value="UNAVAILABLE">UNAVAILABLE: CBS Gateway Down (HTTP 503)</option>
                    <option value="RATE_LIMITED">RATE_LIMITED: Gateway Quota Exceeded (HTTP 429)</option>
                    <option value="TIMEOUT">TIMEOUT: Core Banking Timeout (HTTP 504)</option>
                  </select>
                </div>

                <div className="pt-4">
                  <Button
                    variant="primary"
                    size="md"
                    isLoading={isVerifying}
                    leftIcon={<ShieldCheck className="h-4 w-4" />}
                    onClick={handleExecuteVerification}
                  >
                    Execute Verification Now
                  </Button>
                </div>
              </div>
            </div>
          )}

          {/* Field Comparison & OPA Evaluation Matrix */}
          {latestVerificationResult && (
            <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-5 animate-fade-in">
              <div className="flex items-center justify-between border-b border-mono-lighter pb-4">
                <div>
                  <h3 className="text-sm font-bold text-mono-black">
                    Latest Verification Findings: {latestVerificationResult.result}
                  </h3>
                  <p className="text-xs text-mono-gray">
                    Provider: <span className="font-semibold text-mono-black">{latestVerificationResult.provider}</span> &bull; Mode: <span className="font-mono text-mono-dark">{latestVerificationResult.mode}</span> &bull; HTTP {latestVerificationResult.status_code}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`rounded-md px-2 py-1 text-xs font-bold border ${
                    latestVerificationResult.result.includes('MATCH') || latestVerificationResult.result === 'CONFIRMED'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : latestVerificationResult.result.includes('MISMATCH') || latestVerificationResult.result === 'EXPIRED'
                      ? 'bg-rose-50 text-rose-700 border-rose-200'
                      : 'bg-amber-50 text-amber-700 border-amber-200'
                  }`}>
                    {latestVerificationResult.result}
                  </span>
                </div>
              </div>

              {/* Audit & Tracking Reference Badges */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs bg-neutral-50 p-4 rounded-xl border border-mono-lighter">
                <div>
                  <span className="text-[10px] font-semibold text-mono-gray uppercase tracking-wider">Correlation Request ID</span>
                  <p className="font-mono text-mono-black font-semibold truncate mt-0.5">{latestVerificationResult.request_id}</p>
                </div>
                <div>
                  <span className="text-[10px] font-semibold text-mono-gray uppercase tracking-wider">CBS Reference ID</span>
                  <p className="font-mono text-mono-black font-semibold truncate mt-0.5">
                    {latestVerificationResult.cbs_reference_id || 'N/A'}
                  </p>
                </div>
                <div>
                  <span className="text-[10px] font-semibold text-mono-gray uppercase tracking-wider">Verification Timestamp</span>
                  <p className="text-mono-dark font-medium mt-0.5">{latestVerificationResult.checked_at}</p>
                </div>
              </div>

              {/* OPA Policy Engine Decision Banner */}
              {latestVerificationResult.opa_decision && (
                <div className={`p-4 rounded-xl border flex items-center justify-between text-xs ${
                  latestVerificationResult.opa_decision === 'ALLOW'
                    ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                    : latestVerificationResult.opa_decision === 'REQUIRE_REVIEW'
                    ? 'bg-amber-50/70 border-amber-200 text-amber-900'
                    : 'bg-rose-50/70 border-rose-200 text-rose-900'
                }`}>
                  <div className="flex items-center gap-2.5">
                    <ShieldCheck className="h-4 w-4 shrink-0" />
                    <div>
                      <span className="font-bold">OPA Policy Decision: {latestVerificationResult.opa_decision}</span>
                      <p className="text-[11px] opacity-90 mt-0.5">
                        Evaluated against active AICTE Bank Verification policies in Open Policy Agent.
                      </p>
                    </div>
                  </div>
                  {latestVerificationResult.opa_reason_codes && latestVerificationResult.opa_reason_codes.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {latestVerificationResult.opa_reason_codes.map((code) => (
                        <span key={code} className="bg-white/80 px-2 py-0.5 rounded text-[10px] font-mono font-semibold border border-current">
                          {code}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Field-by-Field Comparison Matrix */}
              {latestVerificationResult.field_comparisons && latestVerificationResult.field_comparisons.length > 0 && (
                <div>
                  <h4 className="text-xs font-bold text-mono-black uppercase tracking-wider mb-2">
                    Field-by-Field Reconciliation Matrix
                  </h4>
                  <div className="overflow-x-auto rounded-xl border border-mono-lighter">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-mono-lighter bg-neutral-50/80 text-[11px] font-semibold text-mono-gray uppercase tracking-wider">
                        <tr>
                          <th className="px-4 py-2.5">Instrument Field</th>
                          <th className="px-4 py-2.5">Applicant Submitted</th>
                          <th className="px-4 py-2.5">Bank CBS Registry</th>
                          <th className="px-4 py-2.5">Comparison Status</th>
                          <th className="px-4 py-2.5">Remarks</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-mono-lighter">
                        {latestVerificationResult.field_comparisons.map((fc, i) => (
                          <tr key={i} className="hover:bg-neutral-50/50">
                            <td className="px-4 py-2.5 font-bold font-mono text-mono-black">{fc.field}</td>
                            <td className="px-4 py-2.5 text-mono-dark">{String(fc.submitted_value)}</td>
                            <td className="px-4 py-2.5 font-medium text-mono-black">{String(fc.bank_value)}</td>
                            <td className="px-4 py-2.5">
                              <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                fc.status === 'MATCH'
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : fc.status === 'MISMATCH'
                                  ? 'bg-rose-100 text-rose-800'
                                  : 'bg-amber-100 text-amber-800'
                              }`}>
                                {fc.status}
                              </span>
                            </td>
                            <td className="px-4 py-2.5 text-mono-gray text-[11px]">{fc.message || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Verification Checks Ledger */}
          <div className="rounded-2xl border border-mono-lighter bg-white shadow-sm overflow-hidden">
            <div className="border-b border-mono-lighter px-6 py-4">
              <h4 className="text-sm font-bold text-mono-black">Verification Audit Ledger</h4>
              <p className="text-[11px] text-mono-gray">Chronological record of all external banking queries for this instrument</p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-mono-lighter bg-neutral-50/70 text-[11px] font-semibold text-mono-gray uppercase tracking-wider">
                  <tr>
                    <th className="px-6 py-3">Checked At</th>
                    <th className="px-6 py-3">Provider</th>
                    <th className="px-6 py-3">Mode</th>
                    <th className="px-6 py-3">Request ID</th>
                    <th className="px-6 py-3">Result</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mono-lighter">
                  {verifications.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-6 py-8 text-center text-mono-gray">
                        No verification checks have been executed yet for this FDR.
                      </td>
                    </tr>
                  ) : (
                    verifications.map((chk) => (
                      <tr key={chk.id} className="hover:bg-neutral-50/80 transition-smooth">
                        <td className="px-6 py-3.5 text-mono-dark">{chk.checked_at}</td>
                        <td className="px-6 py-3.5 font-semibold text-mono-black">{chk.provider}</td>
                        <td className="px-6 py-3.5">
                          <span className="rounded bg-neutral-100 px-2 py-0.5 text-[10px] font-semibold text-neutral-700 border border-mono-lighter">
                            {chk.mode}
                          </span>
                        </td>
                        <td className="px-6 py-3.5 font-mono text-[11px] text-mono-gray truncate max-w-xs">
                          {chk.request_id}
                        </td>
                        <td className="px-6 py-3.5">
                          <StatusBadge status={chk.result} type="verification" size="sm" />
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Tab 4: Discrepancy Desk */}
      {activeTab === 'discrepancies' && (
        <div className="space-y-6 animate-fade-in">
          <div className="rounded-2xl border border-mono-lighter bg-white shadow-sm overflow-hidden">
            <div className="border-b border-mono-lighter px-6 py-4">
              <h3 className="text-sm font-bold text-mono-black">Identified Field Discrepancies</h3>
              <p className="text-[11px] text-mono-gray">
                Mismatches between applicant submitted values and OCR/bank verification findings
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-mono-lighter bg-neutral-50/70 text-[11px] font-semibold text-mono-gray uppercase tracking-wider">
                  <tr>
                    <th className="px-6 py-3">Field</th>
                    <th className="px-6 py-3">Submitted Value</th>
                    <th className="px-6 py-3">Extracted / Verified Value</th>
                    <th className="px-6 py-3">Severity</th>
                    <th className="px-6 py-3">Status</th>
                    <th className="px-6 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mono-lighter">
                  {discrepancies.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="px-6 py-8 text-center text-mono-gray">
                        &check; No discrepancies detected for this FDR instrument.
                      </td>
                    </tr>
                  ) : (
                    discrepancies.map((disc) => (
                      <tr key={disc.id} className="hover:bg-neutral-50/80 transition-smooth">
                        <td className="px-6 py-3.5 font-semibold text-mono-black font-mono">
                          {disc.field_name}
                        </td>
                        <td className="px-6 py-3.5 text-mono-dark">{disc.submitted_value}</td>
                        <td className="px-6 py-3.5 text-mono-dark font-medium">{disc.extracted_value}</td>
                        <td className="px-6 py-3.5">
                          <StatusBadge status={disc.severity} type="severity" size="sm" />
                        </td>
                        <td className="px-6 py-3.5">
                          <StatusBadge status={disc.status} size="sm" />
                        </td>
                        <td className="px-6 py-3.5 text-right">
                          {disc.status === 'OPEN' && canVerify ? (
                            <button
                              onClick={() => {
                                setSelectedDiscrepancy(disc);
                                setResolutionNote('');
                              }}
                              className="rounded-lg border border-mono-black bg-mono-black px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-neutral-800 transition-smooth cursor-pointer"
                            >
                              Resolve / Waive
                            </button>
                          ) : (
                            <span className="text-[11px] text-mono-gray italic">
                              {disc.resolution_note || 'Closed'}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Tab 5: Release & Refund */}
      {activeTab === 'release' && (
        <div className="space-y-6 animate-fade-in">
          {releaseRequests.length === 0 ? (
            <EmptyState
              title="No Release Requests on Record"
              description="Institutions may initiate a release or refund request once all regulatory obligations are satisfied."
              actionText={fdr.status === 'ACTIVE' || fdr.status === 'MATURED' ? 'Initiate Release Request' : undefined}
              onAction={() => setIsReleaseModalOpen(true)}
            />
          ) : (
            <div className="space-y-4">
              {releaseRequests.map((req) => (
                <div key={req.id} className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-4">
                  <div className="flex items-center justify-between border-b border-mono-lighter pb-3">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-mono-black">Release Request</span>
                      <StatusBadge status={req.status} type="release" size="sm" />
                    </div>
                    <span className="text-xs text-mono-gray font-mono">{req.created_at}</span>
                  </div>

                  <div className="space-y-2 text-xs">
                    <div>
                      <span className="text-mono-gray">Institution Justification:</span>
                      <p className="mt-1 font-medium text-mono-black bg-neutral-50 p-3 rounded-lg border border-mono-lighter">
                        {req.reason}
                      </p>
                    </div>

                    {req.decision_reason && (
                      <div>
                        <span className="text-mono-gray">Officer Regulatory Decision:</span>
                        <p className="mt-1 font-semibold text-mono-black bg-neutral-100 p-3 rounded-lg border border-mono-lighter">
                          {req.decision_reason}
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Officer Decision Action */}
                  {req.status === 'PENDING' && canApprove && (
                    <div className="pt-3 border-t border-mono-lighter flex justify-end">
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => setSelectedReleaseReq(req)}
                      >
                        Review Regulatory Release
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 6: Renewal Lineage */}
      {activeTab === 'lineage' && (
        <div className="space-y-6 animate-fade-in">
          <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm">
            <h3 className="text-sm font-bold text-mono-black mb-1">Deposit Instrument Succession Chain</h3>
            <p className="text-xs text-mono-gray mb-6">
              Complete historical lineage tracing prior replaced instruments, renewals, and current active deposit
            </p>

            {lineageChain.length === 0 ? (
              <p className="text-xs text-mono-gray">This is a standalone deposit with no prior renewals.</p>
            ) : (
              <div className="space-y-4">
                {lineageChain.map((node, idx) => (
                  <div
                    key={node.id}
                    className={`p-4 rounded-xl border flex items-center justify-between text-xs transition-smooth ${
                      node.id === fdr.id
                        ? 'border-mono-black bg-neutral-50 font-semibold shadow-sm'
                        : 'border-mono-lighter bg-white'
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      <div className="flex h-6 w-6 items-center justify-center rounded-full bg-mono-black text-white text-[10px] font-bold">
                        {idx + 1}
                      </div>
                      <div>
                        <span className="font-mono text-mono-black text-xs font-bold">{node.fdr_number}</span>
                        <div className="text-[10px] text-mono-gray">
                          {node.bank_name} &bull; INR {node.principal_amount}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <StatusBadge status={node.status} type="fdr" size="sm" />
                      {node.id !== fdr.id && (
                        <Link
                          to={`/fdrs/${node.id}`}
                          className="text-[11px] font-semibold text-mono-black hover:underline"
                        >
                          View &rarr;
                        </Link>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 7: Maturity Sentinel & Reminders */}
      {activeTab === 'reminders' && (
        <div className="space-y-6 animate-fade-in">
          <div className="rounded-2xl border border-mono-lighter bg-white p-6 shadow-sm space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-mono-lighter gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-bold text-mono-black">
                    Maturity Compliance Sentinel & Reminder History
                  </h3>
                  <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-[10px] font-semibold text-mono-dark border border-mono-lighter">
                    APScheduler Monitored
                  </span>
                </div>
                <p className="text-xs text-mono-gray mt-1">
                  Automated background compliance monitoring across configured warning windows [90, 60, 30, 15, 0 days].
                </p>
              </div>

              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={loadReminderHistory}
                  isLoading={loadingReminders}
                  leftIcon={<RotateCw className="h-3 w-3" />}
                >
                  Refresh Logs
                </Button>
                <Link
                  to="/scheduler"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-mono-black text-white text-xs font-semibold hover:bg-neutral-800 transition-smooth"
                >
                  <Clock className="h-3.5 w-3.5" />
                  <span>Scheduler Console</span>
                </Link>
              </div>
            </div>

            {/* Instrument Maturity Overview Status Banner */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="p-4 rounded-xl border border-mono-lighter bg-neutral-50/50">
                <span className="text-[11px] font-medium text-mono-gray uppercase tracking-wider block">
                  Maturity Date
                </span>
                <span className="text-sm font-bold text-mono-black font-mono">
                  {reminderHistory?.maturity_date || fdr.maturity_date}
                </span>
              </div>

              <div className="p-4 rounded-xl border border-mono-lighter bg-neutral-50/50">
                <span className="text-[11px] font-medium text-mono-gray uppercase tracking-wider block">
                  Days to Maturity
                </span>
                <span
                  className={`text-sm font-bold ${
                    (reminderHistory?.days_to_maturity ?? 0) < 0
                      ? 'text-red-700 font-bold'
                      : (reminderHistory?.days_to_maturity ?? 0) === 0
                      ? 'text-rose-600 font-bold'
                      : (reminderHistory?.days_to_maturity ?? 0) <= 30
                      ? 'text-amber-600 font-bold'
                      : 'text-emerald-700 font-bold'
                  }`}
                >
                  {(reminderHistory?.days_to_maturity ?? 0) < 0
                    ? `${Math.abs(reminderHistory?.days_to_maturity ?? 0)} days overdue`
                    : (reminderHistory?.days_to_maturity ?? 0) === 0
                    ? 'Matures Today'
                    : `${reminderHistory?.days_to_maturity} days remaining`}
                </span>
              </div>

              <div className="p-4 rounded-xl border border-mono-lighter bg-neutral-50/50">
                <span className="text-[11px] font-medium text-mono-gray uppercase tracking-wider block">
                  Alerts & Notices Dispatched
                </span>
                <span className="text-sm font-bold text-mono-black">
                  {(reminderHistory?.alerts?.length || 0) + (reminderHistory?.notifications?.length || 0)} Total Logs
                </span>
              </div>
            </div>

            {/* Maturity Alerts Table */}
            <div className="space-y-3">
              <h4 className="text-xs font-bold text-mono-black uppercase tracking-wider">
                Maturity Sentinel Alerts ({reminderHistory?.alerts?.length || 0})
              </h4>
              <div className="rounded-xl border border-mono-lighter overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-neutral-50 border-b border-mono-lighter text-mono-gray uppercase text-[10px]">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">Alert Type</th>
                      <th className="px-4 py-2.5 font-semibold">Threshold</th>
                      <th className="px-4 py-2.5 font-semibold">Status</th>
                      <th className="px-4 py-2.5 font-semibold">Triggered At</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mono-lighter text-mono-dark">
                    {!reminderHistory?.alerts || reminderHistory.alerts.length === 0 ? (
                      <tr>
                        <td colSpan={4} className="px-4 py-6 text-center text-mono-gray">
                          No maturity alerts recorded yet for this instrument.
                        </td>
                      </tr>
                    ) : (
                      reminderHistory.alerts.map((al) => (
                        <tr key={al.id} className="hover:bg-neutral-50/50">
                          <td className="px-4 py-2.5 font-mono font-semibold text-mono-black">
                            {al.alert_type}
                          </td>
                          <td className="px-4 py-2.5 text-mono-gray">
                            {al.threshold_days} days
                          </td>
                          <td className="px-4 py-2.5">
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                              {al.status}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 font-mono text-[11px] text-mono-gray">
                            {new Date(al.created_at).toLocaleString()}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Notification Reminders Table */}
            <div className="space-y-3">
              <h4 className="text-xs font-bold text-mono-black uppercase tracking-wider">
                Delivered Reminders & Communications ({reminderHistory?.notifications?.length || 0})
              </h4>
              <div className="rounded-xl border border-mono-lighter overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-neutral-50 border-b border-mono-lighter text-mono-gray uppercase text-[10px]">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">Channel</th>
                      <th className="px-4 py-2.5 font-semibold">Event Type</th>
                      <th className="px-4 py-2.5 font-semibold">Recipient</th>
                      <th className="px-4 py-2.5 font-semibold">Subject</th>
                      <th className="px-4 py-2.5 font-semibold">Status</th>
                      <th className="px-4 py-2.5 font-semibold">Sent At</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-mono-lighter text-mono-dark">
                    {!reminderHistory?.notifications || reminderHistory.notifications.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="px-4 py-6 text-center text-mono-gray">
                          No notifications dispatched yet for this instrument.
                        </td>
                      </tr>
                    ) : (
                      reminderHistory.notifications.map((notif) => (
                        <tr key={notif.id} className="hover:bg-neutral-50/50">
                          <td className="px-4 py-2.5 font-bold text-[10px] uppercase">
                            {notif.channel}
                          </td>
                          <td className="px-4 py-2.5 font-mono text-[11px] text-mono-black">
                            {notif.event_type}
                          </td>
                          <td className="px-4 py-2.5 font-mono text-[11px] text-mono-gray">
                            {notif.recipient}
                          </td>
                          <td className="px-4 py-2.5 truncate max-w-[200px]" title={notif.subject}>
                            {notif.subject}
                          </td>
                          <td className="px-4 py-2.5">
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                              {notif.status}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 font-mono text-[11px] text-mono-gray">
                            {notif.sent_at ? new Date(notif.sent_at).toLocaleString() : 'Pending'}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Modal: Resolve Discrepancy */}
      <Modal
        isOpen={Boolean(selectedDiscrepancy)}
        onClose={() => setSelectedDiscrepancy(null)}
        title="Resolve or Waive Detected Discrepancy"
        subtitle={`Field: ${selectedDiscrepancy?.field_name}`}
      >
        <form onSubmit={handleResolveDiscrepancy} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">Action Choice *</label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setResolveAction('RESOLVE')}
                className={`p-3 rounded-lg border text-center font-semibold transition-smooth ${
                  resolveAction === 'RESOLVE'
                    ? 'border-mono-black bg-mono-black text-white'
                    : 'border-mono-lighter bg-white text-mono-black'
                }`}
              >
                Resolve Mismatch
              </button>
              <button
                type="button"
                onClick={() => setResolveAction('WAIVE')}
                className={`p-3 rounded-lg border text-center font-semibold transition-smooth ${
                  resolveAction === 'WAIVE'
                    ? 'border-mono-black bg-mono-black text-white'
                    : 'border-mono-lighter bg-white text-mono-black'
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
              placeholder="Provide exact justification and cross-reference to supporting banking evidence..."
              className="w-full rounded-lg border border-mono-lighter bg-white p-2.5 text-xs text-mono-black focus:border-mono-black focus:outline-none"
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
              Submit Discrepancy Decision
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Request Release */}
      <Modal
        isOpen={isReleaseModalOpen}
        onClose={() => setIsReleaseModalOpen(false)}
        title="Initiate Security Deposit Release Request"
        subtitle="Formal application to AICTE for deposit discharge and refund"
      >
        <form onSubmit={handleSubmitRelease} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Justification / Completion of Term Reason *
            </label>
            <textarea
              required
              rows={4}
              value={releaseReason}
              onChange={(e) => setReleaseReason(e.target.value)}
              placeholder="Explain fulfillment of AICTE institutional norms or conclusion of security deposit tenure..."
              className="w-full rounded-lg border border-mono-lighter bg-white p-2.5 text-xs text-mono-black focus:border-mono-black focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setIsReleaseModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isSubmittingRelease}
              disabled={releaseReason.trim().length < 5}
            >
              Submit Release Application
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Officer Release Decision */}
      <Modal
        isOpen={Boolean(selectedReleaseReq)}
        onClose={() => setSelectedReleaseReq(null)}
        title="AICTE Regulatory Decision on Release Request"
        subtitle={`Request ID: ${selectedReleaseReq?.id}`}
      >
        <form onSubmit={handleOfficerReleaseDecision} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">Decision Action *</label>
            <div className="grid grid-cols-3 gap-2">
              {(['APPROVED', 'REJECTED', 'RETURNED'] as const).map((dec) => (
                <button
                  key={dec}
                  type="button"
                  onClick={() => setOfficerDecision(dec)}
                  className={`p-2.5 rounded-lg border text-center font-semibold transition-smooth ${
                    officerDecision === dec
                      ? 'border-mono-black bg-mono-black text-white'
                      : 'border-mono-lighter bg-white text-mono-black'
                  }`}
                >
                  {dec}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Decision Reason & Remarks (Min 5 chars) *
            </label>
            <textarea
              required
              rows={3}
              value={officerReason}
              onChange={(e) => setOfficerReason(e.target.value)}
              placeholder="State regulatory justification, audit remarks, and conditions..."
              className="w-full rounded-lg border border-mono-lighter bg-white p-2.5 text-xs text-mono-black focus:border-mono-black focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setSelectedReleaseReq(null)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isDecidingRelease}
              disabled={officerReason.trim().length < 5}
            >
              Confirm Official Decision
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Link Renewal */}
      <Modal
        isOpen={isRenewalModalOpen}
        onClose={() => setIsRenewalModalOpen(false)}
        title="Link Successor Renewal Instrument"
        subtitle="Connects this matured deposit to its replacement FDR"
      >
        <form onSubmit={handleLinkRenewal} className="space-y-4 text-xs">
          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Successor FDR Instrument ID (UUID) *
            </label>
            <input
              type="text"
              required
              value={successorFdrId}
              onChange={(e) => setSuccessorFdrId(e.target.value)}
              placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
              className="w-full rounded-lg border border-mono-lighter bg-white px-3 py-2 text-xs text-mono-black font-mono focus:border-mono-black focus:outline-none"
            />
          </div>

          <div>
            <label className="block font-semibold text-mono-dark mb-1">
              Renewal Reason / Notes *
            </label>
            <textarea
              required
              rows={3}
              value={renewalReason}
              onChange={(e) => setRenewalReason(e.target.value)}
              placeholder="Explain extension of deposit tenure under regulatory provisions..."
              className="w-full rounded-lg border border-mono-lighter bg-white p-2.5 text-xs text-mono-black focus:border-mono-black focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setIsRenewalModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="sm"
              isLoading={isSubmittingRenewal}
              disabled={!successorFdrId.trim() || renewalReason.trim().length < 5}
            >
              Link Renewal Succession
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
