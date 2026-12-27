import React from 'react';
import { AlertTriangle, Info } from 'lucide-react';

interface SimulatedBannerProps {
  message?: string;
  providerName?: string;
  variant?: 'warning' | 'info';
  className?: string;
}

export const SimulatedBanner: React.FC<SimulatedBannerProps> = ({
  message,
  providerName = 'Prism Simulated Bank Gateway / Stub Notifier',
  variant = 'warning',
  className = '',
}) => {
  const isWarning = variant === 'warning';

  return (
    <div
      className={`relative overflow-hidden rounded-xl border p-4 text-xs transition-smooth ${
        isWarning
          ? 'border-amber-300 bg-amber-50/70 text-amber-950'
          : 'border-neutral-300 bg-neutral-100/80 text-neutral-900'
      } ${className}`}
    >
      <div className="flex items-start gap-3">
        <div className="mt-0.5 shrink-0">
          {isWarning ? (
            <AlertTriangle className="h-4 w-4 text-amber-600" />
          ) : (
            <Info className="h-4 w-4 text-neutral-600" />
          )}
        </div>
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="font-semibold tracking-wider uppercase text-[11px] px-1.5 py-0.5 rounded bg-amber-200/60 text-amber-900 border border-amber-300">
              SIMULATED PROVIDER
            </span>
            <span className="font-medium text-neutral-800">{providerName}</span>
          </div>
          <p className="leading-relaxed text-neutral-700">
            {message ||
              'This operation executes against an automated simulation adapter. Match results, deficiency codes, and delivery timestamps reflect test fixtures, not real-time banking CBS or carrier SMS network confirmations.'}
          </p>
        </div>
      </div>
    </div>
  );
};
