import React from 'react';
import type {
  DiscrepancySeverity,
  DiscrepancyStatus,
  DocumentReviewStatus,
  FDRStatus,
  ReleaseRequestStatus,
  SourceVerificationStatus,
} from '../../types';

interface StatusBadgeProps {
  status:
    | FDRStatus
    | DocumentReviewStatus
    | SourceVerificationStatus
    | DiscrepancySeverity
    | DiscrepancyStatus
    | ReleaseRequestStatus
    | string;
  size?: 'sm' | 'md';
  type?: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({
  status,
  size = 'md',
  ...rest
}) => {
  void rest;
  const getStyle = () => {
    switch (status) {
      // FDR Lifecycles
      case 'DRAFT':
        return 'bg-neutral-100 text-neutral-700 border-neutral-300';
      case 'SUBMITTED':
        return 'bg-blue-50 text-blue-700 border-blue-200';
      case 'ACTIVE':
        return 'bg-emerald-50 text-emerald-800 border-emerald-300';
      case 'EXPIRING':
        return 'bg-amber-50 text-amber-800 border-amber-300 animate-pulse-slow';
      case 'MATURED':
        return 'bg-orange-50 text-orange-800 border-orange-300';
      case 'REPLACED':
        return 'bg-purple-50 text-purple-700 border-purple-200';
      case 'RELEASED':
        return 'bg-mono-black text-white border-mono-black';
      case 'CLOSED':
        return 'bg-neutral-200 text-neutral-800 border-neutral-400';

      // Verification Statuses
      case 'SOURCE_CONFIRMED':
        return 'bg-emerald-100 text-emerald-900 border-emerald-400 font-semibold';
      case 'SIMULATED_MATCH':
        return 'bg-neutral-100 text-neutral-900 border-neutral-400';
      case 'SIMULATED_MISMATCH':
        return 'bg-rose-50 text-rose-800 border-rose-300';
      case 'SOURCE_UNAVAILABLE':
      case 'NOT_CHECKED':
        return 'bg-neutral-100 text-neutral-600 border-neutral-300';

      // Discrepancy Severities
      case 'CRITICAL':
        return 'bg-rose-100 text-rose-900 border-rose-400 font-bold';
      case 'HIGH':
        return 'bg-orange-50 text-orange-800 border-orange-300 font-semibold';
      case 'MEDIUM':
        return 'bg-amber-50 text-amber-800 border-amber-300';
      case 'LOW':
        return 'bg-blue-50 text-blue-700 border-blue-200';

      // Release Request Statuses
      case 'PENDING':
        return 'bg-amber-50 text-amber-800 border-amber-300';
      case 'UNDER_REVIEW':
        return 'bg-blue-50 text-blue-800 border-blue-300';
      case 'APPROVED':
        return 'bg-emerald-50 text-emerald-800 border-emerald-300 font-semibold';
      case 'REJECTED':
        return 'bg-rose-50 text-rose-800 border-rose-300';
      case 'RETURNED':
        return 'bg-purple-50 text-purple-800 border-purple-200';

      // Notification Delivery Statuses
      case 'ACCEPTED_BY_GMAIL':
        return 'bg-emerald-100 text-emerald-900 border-emerald-400 font-semibold';
      case 'DELIVERED':
        return 'bg-emerald-50 text-emerald-800 border-emerald-300 font-medium';
      case 'SIMULATED':
        return 'bg-indigo-50 text-indigo-800 border-indigo-200 font-medium';
      case 'QUEUED':
        return 'bg-slate-100 text-slate-700 border-slate-300';
      case 'FAILED':
        return 'bg-rose-50 text-rose-800 border-rose-300 font-semibold';

      // Generic
      default:
        return 'bg-neutral-100 text-neutral-700 border-neutral-200';
    }
  };

  const sizeClasses =
    size === 'sm'
      ? 'px-2 py-0.5 text-[11px] tracking-wide'
      : 'px-2.5 py-1 text-xs tracking-wider';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium uppercase transition-smooth ${sizeClasses} ${getStyle()}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
      {status.replace(/_/g, ' ')}
    </span>
  );
};
