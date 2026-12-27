import React, { useMemo } from 'react';
import { QrMatrix, qrToSvgPath } from '../../utils/qrCode';

interface QrCodeProps {
  value: string;
  size?: number;
  className?: string;
  fgColor?: string;
  bgColor?: string;
  quietZone?: number;
  alt?: string;
}

export const QrCode: React.FC<QrCodeProps> = ({
  value,
  size = 200,
  className = '',
  fgColor = '#0f172a',
  bgColor = '#ffffff',
  quietZone = 3,
  alt = 'QR Code to access AICTE FDR Portal',
}) => {
  const { path, matrixSize } = useMemo(() => {
    try {
      const qr = QrMatrix.encodeText(value);
      const { path, size: mSize } = qrToSvgPath(qr.modules);
      return { path, matrixSize: mSize };
    } catch (e) {
      console.error('Failed to encode QR code:', e);
      return { path: '', matrixSize: 25 };
    }
  }, [value]);

  const totalSize = matrixSize + quietZone * 2;

  return (
    <div
      className={`inline-block relative overflow-hidden ${className}`}
      style={{ width: size, height: size, backgroundColor: bgColor }}
      role="img"
      aria-label={alt}
    >
      <svg
        viewBox={`0 0 ${totalSize} ${totalSize}`}
        className="w-full h-full block"
        shapeRendering="crispEdges"
      >
        <rect width={totalSize} height={totalSize} fill={bgColor} />
        <g transform={`translate(${quietZone}, ${quietZone})`}>
          <path d={path} fill={fgColor} />
        </g>
      </svg>
    </div>
  );
};

