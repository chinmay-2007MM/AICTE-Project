import React from 'react';
import { Loader2 } from 'lucide-react';

interface LoadingSpinnerProps {
  label?: string;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

export const LoadingSpinner: React.FC<LoadingSpinnerProps> = ({
  label = 'Loading data...',
  size = 'md',
  className = '',
}) => {
  const sizeMap = {
    sm: 'h-4 w-4',
    md: 'h-6 w-6',
    lg: 'h-8 w-8',
  };

  return (
    <div className={`flex flex-col items-center justify-center p-8 text-center text-mono-gray ${className}`}>
      <Loader2 className={`animate-spin text-mono-black ${sizeMap[size]}`} />
      {label && <p className="mt-3 text-xs font-medium tracking-wide text-neutral-600">{label}</p>}
    </div>
  );
};
