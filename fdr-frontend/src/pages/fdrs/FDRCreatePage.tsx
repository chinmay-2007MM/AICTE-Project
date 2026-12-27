import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ShieldCheck,
  Building,
  AlertTriangle,
  ArrowRight,
  DollarSign,
  Upload,
  FileText,
  CheckCircle2,
  Trash2,
  Info,
  ChevronDown,
  ChevronUp,
  Lock,
  Sparkles,
  FileCheck2,
} from 'lucide-react';
import { fdrsApi } from '../../api/fdrs';
import { documentsApi } from '../../api/documents';
import { institutionsApi } from '../../api/institutions';
import { useAuth } from '../../context/AuthContext';
import type { FDRValidationResponse, Institution } from '../../types';
import { Button } from '../../components/ui/Button';

interface RequiredDocSlot {
  id: string;
  documentType: string;
  title: string;
  badge: string;
  mandatory: boolean;
  shortDesc: string;
  realWorldRequirements: string[];
  issuingAuthority: string;
}

const REAL_WORLD_VERIFICATION_DOCS: RequiredDocSlot[] = [
  {
    id: 'fdr_receipt',
    documentType: 'FDR_COPY',
    title: '1. Original Bank Fixed Deposit Receipt (FDR) Copy',
    badge: 'MANDATORY • PRIMARY OCR',
    mandatory: true,
    shortDesc:
      'High-resolution scan or digital PDF of the Fixed Deposit Receipt issued by a Scheduled Commercial Bank.',
    issuingAuthority: 'Issuing Scheduled Commercial Bank (Nationalized / Approved Private Bank)',
    realWorldRequirements: [
      'Must clearly display the Bank Name, Branch Name, IFSC Code, and 10–16 digit FDR Account/Receipt Number.',
      'Must state Principal Deposit Amount in INR, Interest Rate (% p.a.), Issue Date, and Maturity Date.',
      'Must explicitly show Joint Holder / Beneficiary as "Member Secretary, AICTE" along with the Institution.',
      'Automatically scanned by the 16-parameter OCR engine and hashed with SHA-256 on upload.',
    ],
  },
  {
    id: 'lien_certificate',
    documentType: 'LIEN_CERTIFICATE',
    title: '2. Bank Lien Marking & Non-Encumbrance Certificate',
    badge: 'MANDATORY • BANK LIEN',
    mandatory: true,
    shortDesc:
      'Official bank certificate confirming irrevocable lien noted in favour of AICTE and zero loan/overdraft pledge.',
    issuingAuthority: 'Branch Manager of Issuing Bank (on Official Bank Letterhead with Seal)',
    realWorldRequirements: [
      'Confirms that an unconditional lien is marked in favour of Member Secretary, AICTE New Delhi.',
      'Certifies that no loan, advance, overdraft, or third-party charge is permitted against this FDR.',
      'Confirms that the deposit cannot be prematurely encashed by the institution without AICTE written release.',
    ],
  },
  {
    id: 'covering_letter',
    documentType: 'COVERING_LETTER',
    title: '3. Institutional Forwarding Letter & AICTE LoI / EoA Copy',
    badge: 'REQUIRED • INSTITUTIONAL',
    mandatory: false,
    shortDesc:
      'Official covering letter signed by Principal / Registrar / Trust Chairman with AICTE Application & Permanent ID.',
    issuingAuthority: 'Applicant Educational Institution / Sponsoring Trust or Society',
    realWorldRequirements: [
      'Must be printed on the official letterhead of the Institution or Sponsoring Trust/Society.',
      'Must mention the AICTE Permanent Institute ID (PID), Application Number, and Academic Year.',
      'Must bear the authorized signature and official seal of the Principal, Director, or Registrar.',
    ],
  },
  {
    id: 'cbs_advice',
    documentType: 'RENEWAL_PROOF',
    title: '4. Bank CBS / SFMS Confirmation Advice or RTGS Remittance Proof',
    badge: 'SUPPORTING • CBS / SFMS',
    mandatory: false,
    shortDesc:
      'Core Banking System (CBS) deposit creation advice, SFMS confirmation slip, or prior FDR renewal endorsement.',
    issuingAuthority: 'Core Banking System (CBS) / Treasury Desk of Issuing Bank',
    realWorldRequirements: [
      'Provides secondary banking proof of funds debit (RTGS/NEFT/Account Transfer) into the FDR account.',
      'For rollover deposits, includes the prior matured FDR endorsement linking predecessor to successor.',
      'Accelerates automated Bank Verification Gateway matching and scrutiny sign-off.',
    ],
  },
];

export const FDRCreatePage: React.FC = () => {
  const { user, isAdmin } = useAuth();
  const navigate = useNavigate();

  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [institutionId, setInstitutionId] = useState<string>(user?.institution_id || '');
  const [referenceNumber, setReferenceNumber] = useState(
    `REF-${new Date().getFullYear()}-${Math.floor(1000 + Math.random() * 9000)}`
  );
  const [bankName, setBankName] = useState('State Bank of India');
  const [branchName, setBranchName] = useState('');
  const [branchCode, setBranchCode] = useState('');
  const [ifscCode, setIfscCode] = useState('');
  const [fdrNumber, setFdrNumber] = useState('');
  const [principalAmount, setPrincipalAmount] = useState<number | ''>(1500000);
  const [currency] = useState('INR');
  const [issueDate, setIssueDate] = useState(new Date().toISOString().slice(0, 10));
  const [maturityDate, setMaturityDate] = useState(
    new Date(Date.now() + 365 * 24 * 60 * 60 * 1000 * 3).toISOString().slice(0, 10)
  );
  const [interestRate, setInterestRate] = useState<number | ''>(7.25);
  const [beneficiaryName, setBeneficiaryName] = useState('Member Secretary, AICTE');
  const [jointHolderName, setJointHolderName] = useState('');

  // Document Uploads State (Keyed by slot id)
  const [uploadedFiles, setUploadedFiles] = useState<Record<string, File | null>>({});
  const [expandedDocCardId, setExpandedDocCardId] = useState<string | null>('fdr_receipt');
  const [expandedSectionCard, setExpandedSectionCard] = useState<string | null>(null);
  const [uploadProgressText, setUploadProgressText] = useState<string | null>(null);

  const [isValidating, setIsValidating] = useState(false);
  const [validationResult, setValidationResult] = useState<FDRValidationResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (isAdmin) {
      institutionsApi.list().then((list) => {
        setInstitutions(list);
        if (list.length > 0 && !institutionId) {
          setInstitutionId(list[0].id);
        }
      });
    }
  }, [isAdmin, institutionId]);

  const handleFileSelect = (slotId: string, file: File | null) => {
    setUploadedFiles((prev) => ({
      ...prev,
      [slotId]: file,
    }));
  };

  const selectedFilesCount = Object.values(uploadedFiles).filter(Boolean).length;

  const handlePreValidate = async () => {
    setIsValidating(true);
    setValidationResult(null);
    setErrorMessage(null);

    try {
      const outcome = await fdrsApi.validate({
        reference_number: referenceNumber,
        bank_name: bankName,
        amount: Number(principalAmount) || 0,
        issue_date: issueDate,
        maturity_date: maturityDate,
        institution_id: institutionId || user?.institution_id || '',
        document_ids: [],
      });
      setValidationResult(outcome);
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setErrorMessage(apiErr.message || 'Validation request failed.');
    } finally {
      setIsValidating(false);
    }
  };

  const handleCreateFDR = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setErrorMessage(null);
    setUploadProgressText('Creating FDR Security Deposit record...');

    try {
      const created = await fdrsApi.create({
        reference_number: referenceNumber.trim(),
        institution_id: institutionId || user?.institution_id || '',
        bank_name: bankName.trim(),
        branch_name: branchName.trim() || undefined,
        branch_code: branchCode.trim() || undefined,
        ifsc_code: ifscCode.trim() || undefined,
        fdr_number: fdrNumber.trim(),
        principal_amount: Number(principalAmount),
        currency,
        issue_date: issueDate,
        maturity_date: maturityDate,
        interest_rate: interestRate ? Number(interestRate) : undefined,
        beneficiary_name: beneficiaryName.trim(),
        joint_holder_name: jointHolderName.trim() || undefined,
      });

      // Upload all selected verification documents immediately
      const slotsToUpload = REAL_WORLD_VERIFICATION_DOCS.filter(
        (slot) => uploadedFiles[slot.id] instanceof File
      );

      for (let i = 0; i < slotsToUpload.length; i++) {
        const slot = slotsToUpload[i];
        const fileObj = uploadedFiles[slot.id]!;
        setUploadProgressText(
          `Uploading & running SHA-256 + OCR on (${i + 1}/${slotsToUpload.length}): ${fileObj.name}...`
        );
        await documentsApi.upload(created.id, fileObj, slot.documentType);
      }

      // Redirect directly to detail workbench
      navigate(`/fdrs/${created.id}`);
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setErrorMessage(apiErr.message || 'Failed to create FDR draft or upload documents.');
    } finally {
      setIsSubmitting(false);
      setUploadProgressText(null);
    }
  };

  const popularBanks = [
    'State Bank of India',
    'Punjab National Bank',
    'Bank of Baroda',
    'Canara Bank',
    'Union Bank of India',
    'HDFC Bank',
    'ICICI Bank',
    'Axis Bank',
    'Indian Bank',
    'Bank of India',
  ];

  return (
    <div className="max-w-5xl mx-auto space-y-6 animate-fade-in pb-14">
      {/* Professional Gradient Banner Header */}
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-xl border border-indigo-900/50">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full bg-indigo-500/20 border border-indigo-400/30 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-indigo-200">
              <Sparkles className="h-3.5 w-3.5 text-indigo-300" />
              <span>AICTE APH Regulatory Security Deposit Registration</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
              Register New FDR Security Deposit
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 max-w-2xl leading-relaxed">
              Submit fixed deposit instrument parameters and upload all mandatory real-world banking
              verification documents (Original FDR Receipt, Bank Lien Certificate, Institutional
              Forwarding Letter, and CBS/SFMS Proof) in one unified step.
            </p>
          </div>

          <div className="flex flex-col items-start md:items-end gap-2 shrink-0 bg-white/5 border border-white/10 rounded-xl p-4">
            <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-300">
              Verification Package Status
            </span>
            <div className="text-xl font-extrabold text-white">
              {selectedFilesCount} / {REAL_WORLD_VERIFICATION_DOCS.length} Documents Attached
            </div>
            <span className="text-[11px] text-emerald-300 flex items-center gap-1">
              <Lock className="h-3 w-3" /> Auto SHA-256 & 16-Field OCR Enabled
            </span>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900 flex items-start gap-3 shadow-xs">
          <AlertTriangle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">Submission Blocked</p>
            <p className="text-rose-700 mt-0.5">{errorMessage}</p>
          </div>
        </div>
      )}

      {uploadProgressText && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-xs text-indigo-950 flex items-center gap-3 shadow-xs">
          <div className="h-4 w-4 rounded-full border-2 border-indigo-600 border-t-transparent animate-spin shrink-0" />
          <span className="font-semibold">{uploadProgressText}</span>
        </div>
      )}

      {/* Validation Result Box */}
      {validationResult && (
        <div
          className={`rounded-2xl border p-5 text-xs space-y-2 shadow-sm ${
            validationResult.outcome === 'VALID'
              ? 'border-emerald-300 bg-emerald-50 text-emerald-950'
              : 'border-amber-300 bg-amber-50 text-amber-950'
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="font-bold tracking-wider uppercase text-[11px]">
              Pre-Validation Outcome: {validationResult.outcome}
            </span>
            <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-white/80 text-slate-700">
              OPA + FastAPI Policy Engine
            </span>
          </div>

          {validationResult.errors.length > 0 && (
            <ul className="list-disc list-inside text-rose-700 space-y-0.5">
              {validationResult.errors.map((err, i) => (
                <li key={i}>{err}</li>
              ))}
            </ul>
          )}

          {validationResult.warnings.length > 0 && (
            <ul className="list-disc list-inside text-amber-800 space-y-0.5">
              {validationResult.warnings.map((warn, i) => (
                <li key={i}>{warn}</li>
              ))}
            </ul>
          )}

          {validationResult.outcome === 'VALID' && (
            <p className="text-emerald-800 font-medium">
              &check; All automated constraints passed: Positive principal amount, valid AICTE
              tenure window, and registered institution binding.
            </p>
          )}
        </div>
      )}

      {/* Main Registration + Document Upload Form */}
      <form onSubmit={handleCreateFDR} className="space-y-6">
        {/* CARD 1: Institution & Reference */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm hover:border-indigo-200 transition-all space-y-4">
          <div
            onClick={() =>
              setExpandedSectionCard((prev) => (prev === 'inst' ? null : 'inst'))
            }
            className="flex items-center justify-between cursor-pointer"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700 border border-indigo-100">
                <Building className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  1. Institutional Identification & Reference Binding
                </h2>
                <p className="text-xs text-slate-500">
                  Bind this deposit instrument to the applicant AICTE institution (Click card header
                  for regulatory guidance)
                </p>
              </div>
            </div>
            <span className="text-xs font-semibold text-indigo-600 flex items-center gap-1">
              <span>{expandedSectionCard === 'inst' ? 'Hide Info' : 'More Info'}</span>
              {expandedSectionCard === 'inst' ? (
                <ChevronUp className="h-4 w-4" />
              ) : (
                <ChevronDown className="h-4 w-4" />
              )}
            </span>
          </div>

          {expandedSectionCard === 'inst' && (
            <div className="rounded-xl bg-indigo-50/60 border border-indigo-100 p-4 text-xs text-slate-700 space-y-1.5">
              <p className="font-bold text-indigo-950">
                Real-World Institutional Verification Requirement:
              </p>
              <p>
                Every Fixed Deposit Receipt must be mapped to the institution&apos;s Permanent
                Institute ID (PID) and unique portal reference number so that automated maturity
                reminders (Email & SMS) and bank verification callbacks route to the authorized
                Registrar/Principal.
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
            {isAdmin ? (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Select Target Institution *
                </label>
                <select
                  required
                  value={institutionId}
                  onChange={(e) => setInstitutionId(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
                >
                  {institutions.map((inst) => (
                    <option key={inst.id} value={inst.id}>
                      {inst.institution_name} ({inst.institution_code})
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                  Bound Institution ID
                </label>
                <input
                  type="text"
                  disabled
                  value={user?.institution_id || 'System Institution'}
                  className="w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-xs text-slate-500 font-mono cursor-not-allowed"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Portal Internal Reference Number *
              </label>
              <input
                type="text"
                required
                value={referenceNumber}
                onChange={(e) => setReferenceNumber(e.target.value)}
                placeholder="REF-2026-FDR-001"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 font-mono focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        </div>

        {/* CARD 2: Issuing Bank Details */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm hover:border-indigo-200 transition-all space-y-4">
          <div
            onClick={() =>
              setExpandedSectionCard((prev) => (prev === 'bank' ? null : 'bank'))
            }
            className="flex items-center justify-between cursor-pointer"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-100">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  2. Issuing Scheduled Commercial Bank & CBS Coordinates
                </h2>
                <p className="text-xs text-slate-500">
                  Enter bank name, FDR account/receipt number, branch, and 11-character IFSC code
                </p>
              </div>
            </div>
            <span className="text-xs font-semibold text-emerald-700 flex items-center gap-1">
              <span>{expandedSectionCard === 'bank' ? 'Hide Info' : 'More Info'}</span>
              {expandedSectionCard === 'bank' ? (
                <ChevronUp className="h-4 w-4" />
              ) : (
                <ChevronDown className="h-4 w-4" />
              )}
            </span>
          </div>

          {expandedSectionCard === 'bank' && (
            <div className="rounded-xl bg-emerald-50/60 border border-emerald-200 p-4 text-xs text-slate-700 space-y-1.5">
              <p className="font-bold text-emerald-950">
                Real-World Banking Eligibility Criteria:
              </p>
              <p>
                As per AICTE Approval Process Handbook norms, Security Deposit FDRs must be issued
                only by a Nationalized Bank or a Scheduled Commercial Bank approved by RBI. Co-operative
                Bank deposits are rejected by the OPA Policy Engine.
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Issuing Bank Name *
              </label>
              <input
                type="text"
                required
                list="bank-suggestions"
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
                placeholder="e.g. State Bank of India"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
              <datalist id="bank-suggestions">
                {popularBanks.map((b) => (
                  <option key={b} value={b} />
                ))}
              </datalist>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Bank FDR Account / Instrument Number *
              </label>
              <input
                type="text"
                required
                value={fdrNumber}
                onChange={(e) => setFdrNumber(e.target.value)}
                placeholder="e.g. SBIN40982390123"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 font-mono focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Branch Name
              </label>
              <input
                type="text"
                value={branchName}
                onChange={(e) => setBranchName(e.target.value)}
                placeholder="e.g. Shivaji Nagar Corporate Branch"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Branch Code / CBS Account Reference
              </label>
              <input
                type="text"
                value={branchCode}
                onChange={(e) => setBranchCode(e.target.value)}
                placeholder="e.g. 01234"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 font-mono focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                11-Character Bank IFSC Code
              </label>
              <input
                type="text"
                value={ifscCode}
                onChange={(e) => setIfscCode(e.target.value.toUpperCase())}
                placeholder="e.g. SBIN0001234"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 font-mono focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        </div>

        {/* CARD 3: Financial Terms, Dates & Joint Lien */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm hover:border-indigo-200 transition-all space-y-4">
          <div
            onClick={() =>
              setExpandedSectionCard((prev) => (prev === 'terms' ? null : 'terms'))
            }
            className="flex items-center justify-between cursor-pointer"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-amber-700 border border-amber-100">
                <DollarSign className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  3. Deposit Principal, Tenure Dates & AICTE Joint Lien
                </h2>
                <p className="text-xs text-slate-500">
                  Declare principal amount, issue/maturity dates, and joint holder designation
                </p>
              </div>
            </div>
            <span className="text-xs font-semibold text-amber-700 flex items-center gap-1">
              <span>{expandedSectionCard === 'terms' ? 'Hide Info' : 'More Info'}</span>
              {expandedSectionCard === 'terms' ? (
                <ChevronUp className="h-4 w-4" />
              ) : (
                <ChevronDown className="h-4 w-4" />
              )}
            </span>
          </div>

          {expandedSectionCard === 'terms' && (
            <div className="rounded-xl bg-amber-50/60 border border-amber-200 p-4 text-xs text-slate-700 space-y-1.5">
              <p className="font-bold text-amber-950">
                AICTE Principal & Joint Lien Scrutiny Rules:
              </p>
              <p>
                The declared Principal Amount, Issue Date, and Maturity Date are cross-checked
                against the OCR-extracted values from your uploaded FDR receipt. Any discrepancy is
                automatically routed to the Discrepancy Desk for officer scrutiny.
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Principal Amount (INR) *
              </label>
              <input
                type="number"
                required
                min="1"
                step="0.01"
                value={principalAmount}
                onChange={(e) => setPrincipalAmount(e.target.value ? Number(e.target.value) : '')}
                placeholder="1500000"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 font-mono focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Annual Interest Rate (%)
              </label>
              <input
                type="number"
                min="0"
                step="0.01"
                value={interestRate}
                onChange={(e) => setInterestRate(e.target.value ? Number(e.target.value) : '')}
                placeholder="7.25"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 font-mono focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Currency
              </label>
              <input
                type="text"
                disabled
                value="INR (Indian Rupee)"
                className="w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-xs text-slate-500 cursor-not-allowed"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Issue / Start Date *
              </label>
              <input
                type="date"
                required
                value={issueDate}
                onChange={(e) => setIssueDate(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Maturity Date *
              </label>
              <input
                type="date"
                required
                value={maturityDate}
                onChange={(e) => setMaturityDate(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Joint Holder Name (Institution / AICTE)
              </label>
              <input
                type="text"
                value={jointHolderName}
                onChange={(e) => setJointHolderName(e.target.value)}
                placeholder="e.g. Member Secretary, AICTE & Principal"
                className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Designated Regulatory Beneficiary *
            </label>
            <input
              type="text"
              required
              value={beneficiaryName}
              onChange={(e) => setBeneficiaryName(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-900 focus:border-indigo-600 focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        {/* SECTION 4: REAL-WORLD MANDATORY VERIFICATION DOCUMENTS UPLOAD SUITE (CARDS FORMAT) */}
        <div className="rounded-2xl border-2 border-indigo-200 bg-gradient-to-b from-indigo-50/40 to-white p-6 shadow-md space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-indigo-100 pb-4">
            <div className="flex items-start gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
                <FileCheck2 className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-extrabold text-slate-900">
                    4. Upload Real-World FDR Verification Documents
                  </h2>
                  <span className="rounded-full bg-indigo-100 text-indigo-800 border border-indigo-200 px-2.5 py-0.5 text-[10px] font-bold">
                    Interactive Document Cards
                  </span>
                </div>
                <p className="text-xs text-slate-600 mt-0.5">
                  Upload the required banking & institutional documents below. Click any card to
                  inspect the real-world verification checklist for that document.
                </p>
              </div>
            </div>

            <div className="text-xs font-bold text-indigo-900 bg-indigo-100/80 border border-indigo-200 rounded-xl px-3.5 py-2 shrink-0">
              Attached: {selectedFilesCount} / {REAL_WORLD_VERIFICATION_DOCS.length} Files
            </div>
          </div>

          {/* 4 Interactive Document Upload Cards */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {REAL_WORLD_VERIFICATION_DOCS.map((slot) => {
              const attachedFile = uploadedFiles[slot.id];
              const isExpanded = expandedDocCardId === slot.id;

              return (
                <div
                  key={slot.id}
                  onClick={() =>
                    setExpandedDocCardId((prev) => (prev === slot.id ? null : slot.id))
                  }
                  className={`studio-card p-5 cursor-pointer flex flex-col justify-between ${
                    attachedFile
                      ? 'border-emerald-300 bg-emerald-50/30 shadow-sm'
                      : isExpanded
                      ? 'border-indigo-400 bg-white shadow-md ring-2 ring-indigo-500/10'
                      : 'border-slate-200 bg-white hover:border-indigo-300 shadow-xs'
                  }`}
                >
                  <div className="space-y-3">
                    {/* Top Badge & Expand Indicator */}
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wider border ${
                          attachedFile
                            ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                            : slot.mandatory
                            ? 'bg-rose-50 text-rose-700 border-rose-200'
                            : 'bg-indigo-50 text-indigo-700 border-indigo-200'
                        }`}
                      >
                        {attachedFile ? (
                          <>
                            <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                            <span>READY FOR OCR & SHA-256</span>
                          </>
                        ) : (
                          <span>{slot.badge}</span>
                        )}
                      </span>

                      <span className="text-[11px] font-semibold text-indigo-600 flex items-center gap-1">
                        <Info className="h-3.5 w-3.5" />
                        <span>{isExpanded ? 'Hide Checklist' : 'View Checklist'}</span>
                      </span>
                    </div>

                    {/* Title & Short Description */}
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">{slot.title}</h3>
                      <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                        {slot.shortDesc}
                      </p>
                    </div>

                    {/* Expanded Real-World Verification Checklist */}
                    {isExpanded && (
                      <div
                        onClick={(e) => e.stopPropagation()}
                        className="rounded-xl bg-slate-50 border border-slate-200/80 p-3.5 space-y-2 text-xs animate-fade-in"
                      >
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-bold text-slate-800">Issuing Authority:</span>
                          <span className="text-indigo-700 font-medium">
                            {slot.issuingAuthority}
                          </span>
                        </div>
                        <div className="border-t border-slate-200 pt-2">
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block mb-1.5">
                            Real-World Verification Criteria:
                          </span>
                          <ul className="space-y-1 text-[11px] text-slate-700">
                            {slot.realWorldRequirements.map((req, i) => (
                              <li key={i} className="flex items-start gap-1.5">
                                <CheckCircle2 className="h-3.5 w-3.5 text-indigo-600 shrink-0 mt-0.5" />
                                <span>{req}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* File Upload Action Area */}
                  <div
                    onClick={(e) => e.stopPropagation()}
                    className="mt-4 pt-3 border-t border-slate-100"
                  >
                    {attachedFile ? (
                      <div className="flex items-center justify-between gap-2 rounded-xl bg-white border border-emerald-200 px-3 py-2">
                        <div className="flex items-center gap-2.5 min-w-0">
                          <FileText className="h-4 w-4 text-emerald-600 shrink-0" />
                          <div className="truncate">
                            <p className="text-xs font-bold text-slate-900 truncate">
                              {attachedFile.name}
                            </p>
                            <p className="text-[10px] text-slate-500 font-mono">
                              {(attachedFile.size / 1024).toFixed(1)} KB •{' '}
                              {attachedFile.type || 'application/pdf'}
                            </p>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleFileSelect(slot.id, null)}
                          className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 transition"
                          title="Remove file"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    ) : (
                      <label className="flex items-center justify-center gap-2 w-full rounded-xl border border-dashed border-indigo-300 bg-indigo-50/40 hover:bg-indigo-50 px-4 py-2.5 text-xs font-bold text-indigo-700 cursor-pointer transition">
                        <Upload className="h-4 w-4" />
                        <span>Select PDF / Scanned Image ({slot.documentType})</span>
                        <input
                          type="file"
                          accept=".pdf,.png,.jpg,.jpeg"
                          className="hidden"
                          onChange={(e) => {
                            const f = e.target.files?.[0] || null;
                            handleFileSelect(slot.id, f);
                          }}
                        />
                      </label>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Action Buttons Bar */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-4 border-t border-slate-200">
          <Button
            type="button"
            variant="outline"
            size="md"
            isLoading={isValidating}
            onClick={handlePreValidate}
          >
            Pre-Validate Against AICTE Guidelines
          </Button>

          <div className="flex items-center justify-end gap-3">
            <Button
              type="button"
              variant="ghost"
              size="md"
              onClick={() => navigate('/fdrs')}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              size="lg"
              isLoading={isSubmitting}
              rightIcon={<ArrowRight className="h-4 w-4" />}
            >
              {selectedFilesCount > 0
                ? `Register FDR & Upload ${selectedFilesCount} Document(s)`
                : 'Register FDR & Open Workbench'}
            </Button>
          </div>
        </div>
      </form>
    </div>
  );
};
