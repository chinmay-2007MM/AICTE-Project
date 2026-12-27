import React from 'react';

/**
 * Rich colorful vector icons inspired by DigiLocker & Government Digital Services
 */

// 1. Centralized FDR Repository (Vault / Safe with documents)
export const RepositoryIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <rect x="4" y="6" width="24" height="20" rx="3" fill="#3B82F6" fillOpacity="0.15" stroke="#2563EB" strokeWidth="2.2" />
    <circle cx="16" cy="16" r="4.5" stroke="#1D4ED8" strokeWidth="2.2" fill="#DBEAFE" />
    <circle cx="16" cy="16" r="1.5" fill="#1D4ED8" />
    <line x1="16" y1="7" x2="16" y2="10" stroke="#2563EB" strokeWidth="2.2" strokeLinecap="round" />
    <line x1="16" y1="22" x2="16" y2="25" stroke="#2563EB" strokeWidth="2.2" strokeLinecap="round" />
    <line x1="7" y1="16" x2="10" y2="16" stroke="#2563EB" strokeWidth="2.2" strokeLinecap="round" />
    <line x1="22" y1="16" x2="25" y2="16" stroke="#2563EB" strokeWidth="2.2" strokeLinecap="round" />
    <circle cx="8" cy="10" r="1" fill="#2563EB" />
    <circle cx="8" cy="22" r="1" fill="#2563EB" />
  </svg>
);

// 2. Document Intelligence with OCR (Document with scanning laser & verified badge)
export const OcrIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <path d="M7 4 C7 2.9, 7.9 2, 9 2 L19 2 L25 8 L25 28 C25 29.1, 24.1 30, 23 30 L9 30 C7.9 30, 7 29.1, 7 28 Z" fill="#10B981" fillOpacity="0.15" stroke="#059669" strokeWidth="2.2" />
    <path d="M19 2 L19 8 L25 8" stroke="#059669" strokeWidth="2" strokeLinejoin="round" />
    {/* Laser scan line */}
    <line x1="4" y1="15" x2="28" y2="15" stroke="#EF4444" strokeWidth="2" strokeDasharray="3 2" />
    {/* Optical brackets */}
    <path d="M4 11 L4 9 L7 9" stroke="#3B82F6" strokeWidth="2" strokeLinecap="round" />
    <path d="M28 11 L28 9 L25 9" stroke="#3B82F6" strokeWidth="2" strokeLinecap="round" />
    <path d="M4 19 L4 21 L7 21" stroke="#3B82F6" strokeWidth="2" strokeLinecap="round" />
    <path d="M28 19 L28 21 L25 21" stroke="#3B82F6" strokeWidth="2" strokeLinecap="round" />
    {/* Document text lines */}
    <line x1="11" y1="19" x2="21" y2="19" stroke="#059669" strokeWidth="1.8" strokeLinecap="round" />
    <line x1="11" y1="23" x2="18" y2="23" stroke="#059669" strokeWidth="1.8" strokeLinecap="round" />
  </svg>
);

// 3. Bank Verification Integration (Golden bank pillars with green check shield)
export const BankVerifyIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    {/* Bank Roof */}
    <path d="M4 11 L16 4 L28 11 Z" fill="#F59E0B" fillOpacity="0.2" stroke="#D97706" strokeWidth="2.2" strokeLinejoin="round" />
    {/* Pillars */}
    <rect x="7" y="11" width="3" height="11" fill="#F59E0B" />
    <rect x="14.5" y="11" width="3" height="11" fill="#F59E0B" />
    <rect x="22" y="11" width="3" height="11" fill="#F59E0B" />
    {/* Foundation */}
    <rect x="4" y="22" width="24" height="3" fill="#D97706" />
    <rect x="2" y="25" width="28" height="2.5" rx="1" fill="#B45309" />
    {/* Verification Badge */}
    <circle cx="23" cy="9" r="6" fill="#10B981" />
    <path d="M20.5 9 L22 10.5 L25.5 7" stroke="white" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

// 4. Maturity and Renewal Monitoring (Clock with calendar alert)
export const MaturityIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <circle cx="16" cy="16" r="12" fill="#F43F5E" fillOpacity="0.12" stroke="#E11D48" strokeWidth="2.2" />
    <circle cx="16" cy="16" r="1.8" fill="#E11D48" />
    {/* Clock hands showing urgency */}
    <line x1="16" y1="16" x2="16" y2="8" stroke="#E11D48" strokeWidth="2.2" strokeLinecap="round" />
    <line x1="16" y1="16" x2="21" y2="16" stroke="#E11D48" strokeWidth="2.2" strokeLinecap="round" />
    {/* Bell alarm indicator */}
    <circle cx="24" cy="7" r="4.5" fill="#EF4444" />
    <path d="M22 7 L26 7 M24 5 L24 9" stroke="white" strokeWidth="1.2" strokeLinecap="round" />
  </svg>
);

// 5. Officer Review & Workflow (Government badge with quill/stamp)
export const WorkflowIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <rect x="5" y="4" width="22" height="24" rx="3" fill="#8B5CF6" fillOpacity="0.15" stroke="#7C3AED" strokeWidth="2.2" />
    <path d="M10 10 H22 M10 15 H18 M10 20 H16" stroke="#7C3AED" strokeWidth="2" strokeLinecap="round" />
    {/* Stamp */}
    <circle cx="21" cy="21" r="5" fill="#8B5CF6" />
    <path d="M19 21 L20.5 22.5 L23.5 19" stroke="white" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

// 6. Audit Trail & Accountability (Cryptographic hash chain / Lock with links)
export const AuditIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <rect x="7" y="13" width="18" height="14" rx="3" fill="#06B6D4" fillOpacity="0.15" stroke="#0891B2" strokeWidth="2.2" />
    <path d="M11 13 V9 C11 6.2, 13.2 4, 16 4 C18.8 4, 21 6.2, 21 9 V13" stroke="#0891B2" strokeWidth="2.2" strokeLinecap="round" />
    <circle cx="16" cy="19" r="2.5" fill="#0891B2" />
    <line x1="16" y1="21.5" x2="16" y2="24" stroke="#0891B2" strokeWidth="2" strokeLinecap="round" />
    {/* Hash Chain Link icon */}
    <rect x="2" y="2" width="6" height="6" rx="1.5" stroke="#3B82F6" strokeWidth="1.5" fill="#EFF6FF" />
    <line x1="6" y1="6" x2="11" y2="10" stroke="#3B82F6" strokeWidth="1.5" />
  </svg>
);

// 7. Role-Based Access Control (Shield with key / users)
export const RbacIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <path d="M16 3 L27 7 V14 C27 21, 22 26.5, 16 29 C10 26.5, 5 21, 5 14 V7 Z" fill="#F97316" fillOpacity="0.15" stroke="#EA580C" strokeWidth="2.2" strokeLinejoin="round" />
    <circle cx="16" cy="12" r="3.5" fill="#EA580C" />
    <path d="M11 20 C11 17.5, 13 16, 16 16 C19 16, 21 17.5, 21 20" stroke="#EA580C" strokeWidth="2" strokeLinecap="round" />
    <rect x="18" y="19" width="7" height="6" rx="1" fill="#F59E0B" stroke="#B45309" strokeWidth="1.2" />
    <circle cx="21.5" cy="21.5" r="0.8" fill="#B45309" />
  </svg>
);

// 8. Dashboards and Reports (Vibrant multi-color bar chart & trend)
export const AnalyticsIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <rect x="4" y="4" width="24" height="24" rx="3" fill="#0284C7" fillOpacity="0.1" stroke="#0284C7" strokeWidth="2" />
    <rect x="8" y="16" width="3.5" height="8" rx="1" fill="#38BDF8" />
    <rect x="14" y="11" width="3.5" height="13" rx="1" fill="#0284C7" />
    <rect x="20" y="8" width="3.5" height="16" rx="1" fill="#0369A1" />
    <path d="M8 13 L14 8 L20 6 L24 4" stroke="#10B981" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    <circle cx="24" cy="4" r="1.5" fill="#10B981" />
  </svg>
);

// 9. End-to-End Lifecycle Management (Circular infinity loop / 360 degree arrows)
export const LifecycleIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 32 32" fill="none" className={className}>
    <circle cx="16" cy="16" r="11" stroke="#8B5CF6" strokeWidth="2.2" strokeDasharray="6 3" />
    <circle cx="16" cy="16" r="4.5" fill="#EC4899" fillOpacity="0.2" stroke="#DB2777" strokeWidth="2" />
    {/* Arrow heads around circle */}
    <path d="M26 12 L28 16 L24 16" fill="#8B5CF6" />
    <path d="M6 20 L4 16 L8 16" fill="#8B5CF6" />
    <circle cx="16" cy="16" r="1.5" fill="#DB2777" />
  </svg>
);

