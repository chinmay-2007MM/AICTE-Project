import React from 'react';
import { FolderX } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description: string;
  icon?: React.ReactNode;
  actionText?: string;
  onAction?: () => void;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  icon,
  actionText,
  onAction,
  className = '',
}) => {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-mono-lighter bg-neutral-50/50 p-12 text-center transition-smooth ${className}`}
    >
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white border border-mono-lighter text-mono-dark shadow-sm">
        {icon || <FolderX className="h-7 w-7 text-neutral-400" />}
      </div>
      <h3 className="mt-4 text-base font-semibold text-mono-black">{title}</h3>
      <p className="mt-1.5 max-w-sm text-xs leading-relaxed text-mono-gray">{description}</p>
      {actionText && onAction && (
        <button
          onClick={onAction}
          className="mt-6 rounded-lg bg-mono-black px-4 py-2 text-xs font-semibold text-white shadow hover:bg-neutral-800 transition-smooth"
        >
          {actionText}
        </button>
      )}
    </div>
  );
};
