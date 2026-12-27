import React from 'react';

/**
 * Official Government of India & DigiLocker Vector Assets
 * Pixel-accurate, crisp SVGs styled for AICTE FDRPravah.
 */

// 1. National Emblem of India (Ashoka Lion Capital)
export const EmblemOfIndia: React.FC<{ className?: string; size?: number }> = ({
  className = '',
  size = 48,
}) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 100 120"
    fill="currentColor"
    className={className}
    aria-label="State Emblem of India"
  >
    {/* Ashoka Lion Capital stylized vector representation */}
    <g fill="currentColor">
      {/* Central Lion Head */}
      <path d="M50 12 C44 12, 38 18, 38 26 C38 31, 41 36, 44 38 L44 46 C44 48, 47 50, 50 50 C53 50, 56 48, 56 46 L56 38 C59 36, 62 31, 62 26 C62 18, 56 12, 50 12 Z" opacity="0.95" />
      <circle cx="47" cy="24" r="1.8" fill="#0c1e33" />
      <circle cx="53" cy="24" r="1.8" fill="#0c1e33" />
      <path d="M48 29 L52 29 L50 32 Z" fill="#0c1e33" />
      
      {/* Left Lion Head */}
      <path d="M30 18 C26 18, 22 22, 22 28 C22 33, 25 37, 28 39 L28 47 C28 49, 31 51, 33 51 C35 51, 37 49, 37 47 L36 39 C38 37, 40 33, 40 28 C40 22, 35 18, 30 18 Z" opacity="0.85" />
      <circle cx="28" cy="26" r="1.5" fill="#0c1e33" />
      <circle cx="33" cy="26" r="1.5" fill="#0c1e33" />
      
      {/* Right Lion Head */}
      <path d="M70 18 C65 18, 60 22, 60 28 C60 33, 62 37, 64 39 L63 47 C63 49, 65 51, 67 51 C69 51, 72 49, 72 47 L72 39 C75 37, 78 33, 78 28 C78 22, 74 18, 70 18 Z" opacity="0.85" />
      <circle cx="67" cy="26" r="1.5" fill="#0c1e33" />
      <circle cx="72" cy="26" r="1.5" fill="#0c1e33" />

      {/* Mane details */}
      <path d="M26 36 C22 42, 26 50, 32 54 L34 52 C29 48, 26 42, 29 37 Z" />
      <path d="M74 36 C78 42, 74 50, 68 54 L66 52 C71 48, 74 42, 71 37 Z" />
      
      {/* Abacus Platform */}
      <rect x="18" y="56" width="64" height="8" rx="2" />
      
      {/* Ashoka Chakra in Center of Abacus */}
      <circle cx="50" cy="72" r="8" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="50" cy="72" r="1.5" fill="currentColor" />
      {/* Chakra Spokes */}
      <line x1="50" y1="64" x2="50" y2="80" stroke="currentColor" strokeWidth="0.8" />
      <line x1="42" y1="72" x2="58" y2="72" stroke="currentColor" strokeWidth="0.8" />
      <line x1="44.3" y1="66.3" x2="55.7" y2="77.7" stroke="currentColor" strokeWidth="0.8" />
      <line x1="44.3" y1="77.7" x2="55.7" y2="66.3" stroke="currentColor" strokeWidth="0.8" />
      
      {/* Flanking Animals - Bull on right, Horse on left */}
      <path d="M24 67 C26 66, 30 67, 32 70 C34 72, 33 75, 29 76 C26 76, 23 74, 23 71 Z" />
      <path d="M76 67 C74 66, 70 67, 68 70 C66 72, 67 75, 71 76 C74 76, 77 74, 77 71 Z" />
      
      {/* Lower Base Pedestal */}
      <path d="M12 82 L88 82 L82 89 L18 89 Z" />
      <rect x="22" y="90" width="56" height="4" rx="1" />
      
      {/* Satyameva Jayate Inscription Banner */}
      <text x="50" y="103" textAnchor="middle" fontSize="6.5" fontWeight="bold" letterSpacing="1" fontFamily="sans-serif">
        सत्यमेव जयते
      </text>
    </g>
  </svg>
);

// 2. Digital India Official Logo
export const DigitalIndiaLogo: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`flex items-center gap-2.5 ${className}`}>
    {/* Tricolor Flame Icon */}
    <div className="relative w-8 h-8 shrink-0 flex items-center justify-center">
      <svg viewBox="0 0 40 40" className="w-full h-full">
        {/* Saffron / Orange Flame Petal */}
        <path d="M18 6 C24 8, 30 16, 26 24 C24 20, 22 14, 18 6 Z" fill="#FF9933" />
        {/* White / Cyan Core */}
        <path d="M20 12 C26 16, 28 26, 20 34 C18 28, 18 20, 20 12 Z" fill="#00AEEF" />
        {/* Green Base Petal */}
        <path d="M14 18 C12 24, 16 32, 22 36 C18 36, 14 30, 14 18 Z" fill="#138808" />
        {/* Navy Blue Center Dot */}
        <circle cx="21" cy="24" r="3" fill="#000080" />
      </svg>
    </div>
    <div className="flex flex-col leading-none">
      <span className="text-[15px] font-black tracking-tight text-white font-sans">
        Digital India
      </span>
      <span className="text-[8px] font-medium tracking-wide text-slate-300 uppercase mt-0.5">
        Power To Empower
      </span>
    </div>
  </div>
);

// 3. Official ISO 27001 & ISO 27034 Certification Badges
export const IsoBadge: React.FC<{ code: '27001' | '27034'; year?: string; className?: string }> = ({
  code,
  year = '2022',
  className = '',
}) => (
  <div className={`relative flex flex-col items-center justify-center w-14 h-14 rounded-full border border-sky-400/40 bg-gradient-to-b from-sky-500/20 to-blue-600/30 text-white shadow-sm p-1 text-center select-none ${className}`}>
    <div className="absolute inset-0.5 rounded-full border border-dashed border-sky-300/40" />
    <span className="text-[6.5px] uppercase font-bold tracking-wider text-sky-200">Certified</span>
    <span className="text-[11px] font-black tracking-tighter text-white leading-none my-0.5">ISO</span>
    <span className="text-[7.5px] font-semibold text-sky-100 leading-none">
      {code}
    </span>
    {code === '27001' && <span className="text-[5.5px] text-sky-300 leading-none mt-0.5">{year}</span>}
  </div>
);

// 4. Social Media Official Brand Icons (Facebook, X, Instagram, LinkedIn, YouTube)
export const SocialIcons: React.FC = () => (
  <div className="flex items-center gap-2.5">
    {/* Facebook */}
    <a
      href="https://facebook.com"
      target="_blank"
      rel="noopener noreferrer"
      aria-label="Facebook"
      className="flex h-8 w-8 items-center justify-center rounded-full bg-[#1877F2] text-white hover:opacity-90 hover:scale-105 transition-all shadow-sm"
    >
      <svg className="h-4 w-4 fill-current" viewBox="0 0 24 24">
        <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z" />
      </svg>
    </a>

    {/* X / Twitter */}
    <a
      href="https://twitter.com"
      target="_blank"
      rel="noopener noreferrer"
      aria-label="X (formerly Twitter)"
      className="flex h-8 w-8 items-center justify-center rounded-full bg-black text-white border border-slate-700 hover:opacity-90 hover:scale-105 transition-all shadow-sm"
    >
      <svg className="h-3.5 w-3.5 fill-current" viewBox="0 0 24 24">
        <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
      </svg>
    </a>

    {/* Instagram */}
    <a
      href="https://instagram.com"
      target="_blank"
      rel="noopener noreferrer"
      aria-label="Instagram"
      className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-tr from-[#f09433] via-[#e6683c] via-[#dc2743] to-[#bc1888] text-white hover:opacity-90 hover:scale-105 transition-all shadow-sm"
    >
      <svg className="h-4 w-4 fill-current" viewBox="0 0 24 24">
        <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z" />
      </svg>
    </a>

    {/* LinkedIn */}
    <a
      href="https://linkedin.com"
      target="_blank"
      rel="noopener noreferrer"
      aria-label="LinkedIn"
      className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0A66C2] text-white hover:opacity-90 hover:scale-105 transition-all shadow-sm"
    >
      <svg className="h-4 w-4 fill-current" viewBox="0 0 24 24">
        <path d="M19 0h-14c-2.761 0-5 2.239-5 5v14c0 2.761 2.239 5 5 5h14c2.762 0 5-2.239 5-5v-14c0-2.761-2.238-5-5-5zm-11 19h-3v-11h3v11zm-1.5-12.268c-.966 0-1.75-.79-1.75-1.764s.784-1.764 1.75-1.764 1.75.79 1.75 1.764-.783 1.764-1.75 1.764zm13.5 12.268h-3v-5.604c0-3.368-4-3.113-4 0v5.604h-3v-11h3v1.765c1.396-2.586 7-2.777 7 2.476v6.759z" />
      </svg>
    </a>

    {/* YouTube */}
    <a
      href="https://youtube.com"
      target="_blank"
      rel="noopener noreferrer"
      aria-label="YouTube"
      className="flex h-8 w-8 items-center justify-center rounded-full bg-[#FF0000] text-white hover:opacity-90 hover:scale-105 transition-all shadow-sm"
    >
      <svg className="h-4 w-4 fill-current" viewBox="0 0 24 24">
        <path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z" />
      </svg>
    </a>
  </div>
);

// 5. Official App Store Download Badges
export const GooglePlayBadge: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`flex items-center gap-2 bg-black text-white px-3.5 py-2 rounded-xl border border-slate-700/80 shadow-md hover:bg-slate-900 transition-colors cursor-pointer ${className}`}>
    {/* Google Play Tri-color Play Icon */}
    <svg className="w-5 h-5 shrink-0" viewBox="0 0 24 24">
      <path d="M3.6 1.8L13.7 12 3.6 22.2C3.2 21.8 3 21.2 3 20.4V3.6C3 2.8 3.2 2.2 3.6 1.8Z" fill="#2196F3" />
      <path d="M17.1 8.6L13.7 12 17.1 15.4 20.7 13.3C21.4 12.9 21.4 12.1 20.7 11.7L17.1 8.6Z" fill="#FFC107" />
      <path d="M13.7 12L3.6 1.8C4.1 1.4 4.8 1.4 5.4 1.8L17.1 8.6 13.7 12Z" fill="#4CAF50" />
      <path d="M13.7 12L17.1 15.4 5.4 22.2C4.8 22.6 4.1 22.6 3.6 22.2L13.7 12Z" fill="#F44336" />
    </svg>
    <div className="flex flex-col text-left leading-none">
      <span className="text-[9px] uppercase tracking-wider text-slate-300">GET IT ON</span>
      <span className="text-xs font-bold tracking-tight text-white mt-0.5">Google Play</span>
    </div>
  </div>
);

export const AppStoreBadge: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`flex items-center gap-2 bg-black text-white px-3.5 py-2 rounded-xl border border-slate-700/80 shadow-md hover:bg-slate-900 transition-colors cursor-pointer ${className}`}>
    {/* Apple Logo */}
    <svg className="w-5 h-5 fill-white shrink-0" viewBox="0 0 24 24">
      <path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.81-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M15.97 6.89c.66-.82 1.11-1.96.99-3.1-.97.04-2.14.65-2.83 1.45-.61.7-.85 1.86-.98 3.01 1.09.08 2.16-.54 2.82-1.36z" />
    </svg>
    <div className="flex flex-col text-left leading-none">
      <span className="text-[9px] uppercase tracking-wider text-slate-300">Download on the</span>
      <span className="text-xs font-bold tracking-tight text-white mt-0.5">App Store</span>
    </div>
  </div>
);

export const GovAppStoreBadge: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`flex items-center gap-2 bg-[#0c2340] text-white px-3.5 py-2 rounded-xl border border-sky-400/40 shadow-md hover:bg-[#0e2c52] transition-colors cursor-pointer ${className}`}>
    <div className="w-5 h-5 flex items-center justify-center rounded-full bg-amber-400 text-slate-900 font-bold text-[10px]">
      IN
    </div>
    <div className="flex flex-col text-left leading-none">
      <span className="text-[8.5px] uppercase tracking-wider text-sky-200">Download on</span>
      <span className="text-xs font-bold tracking-tight text-white mt-0.5">Gov.in App Store</span>
    </div>
  </div>
);

// 6. DigiLocker 4-Step Workflow Icons (Pixel-accurate matching media_1793365668144_b9b53544.png)
export const RegisterUserIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 28 28" fill="none" className={className}>
    {/* Blue User avatar with pedestal underline */}
    <circle cx="14" cy="9" r="4.5" stroke="#1d4ed8" strokeWidth="2.5" />
    <path d="M7 21 C7 17.5, 10.5 16, 14 16 C17.5 16, 21 17.5, 21 21" stroke="#1d4ed8" strokeWidth="2.5" strokeLinecap="round" />
    <line x1="6" y1="24.5" x2="22" y2="24.5" stroke="#1d4ed8" strokeWidth="2.5" strokeLinecap="round" />
  </svg>
);

export const FingerprintVerifyIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 28 28" fill="none" className={className}>
    {/* Red Fingerprint biometric rings */}
    <path d="M14 4 C9 4, 5 8, 5 14 C5 18, 7 21, 9 24" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M14 8 C11 8, 8.5 10.5, 8.5 14 C8.5 18, 10 21, 12 24" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M14 12 C13 12, 12 13, 12 14.5 C12 17, 13.5 19, 14.5 22" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M16 14 C16 16.5, 15.5 19, 15 22" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M19.5 14 C19.5 18, 18 21, 16.5 24" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M23 14 C23 9, 19 4, 14 4" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
    <path d="M19.5 14 C19.5 11, 17 8, 14 8" stroke="#dc2626" strokeWidth="2.2" strokeLinecap="round" />
  </svg>
);

export const FetchDocumentIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 28 28" fill="none" className={className}>
    {/* Green Download arrow into inbox bracket */}
    <path d="M14 5 L14 17 M8.5 12 L14 17.5 L19.5 12" stroke="#16a34a" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
    <path d="M5 19 L5 23 C5 23.5, 5.5 24, 6 24 L22 24 C22.5 24, 23 23.5, 23 23 L23 19" stroke="#16a34a" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const ShareDocumentIcon: React.FC<{ className?: string }> = ({ className = 'w-7 h-7' }) => (
  <svg viewBox="0 0 28 28" fill="none" className={className}>
    {/* Purple Share node network */}
    <circle cx="8" cy="14" r="3.5" fill="#7c3aed" />
    <circle cx="20" cy="8" r="3.5" fill="#7c3aed" />
    <circle cx="20" cy="20" r="3.5" fill="#7c3aed" />
    <line x1="11" y1="12.5" x2="17" y2="9.5" stroke="#7c3aed" strokeWidth="2.5" strokeLinecap="round" />
    <line x1="11" y1="15.5" x2="17" y2="18.5" stroke="#7c3aed" strokeWidth="2.5" strokeLinecap="round" />
  </svg>
);

// 7. Partnership Handshake Vector Illustration for Golden Card
export const PartnershipHandshakeIllustration: React.FC<{ className?: string }> = ({ className = '' }) => (
  <div className={`relative w-48 h-44 flex items-center justify-center shrink-0 ${className}`}>
    {/* Soft Circular Backdrop */}
    <div className="absolute inset-0 m-auto w-36 h-36 rounded-full bg-amber-100/70" />
    
    <svg viewBox="0 0 160 140" className="w-full h-full relative z-10">
      {/* Potted Plant */}
      <rect x="130" y="100" width="16" height="20" rx="3" fill="#D97706" />
      <path d="M138 78 C135 85, 132 95, 138 100 C144 95, 141 85, 138 78 Z" fill="#10B981" />
      <path d="M144 86 C148 90, 150 96, 144 100" stroke="#059669" strokeWidth="3" fill="none" strokeLinecap="round" />
      <path d="M132 86 C128 90, 126 96, 132 100" stroke="#059669" strokeWidth="3" fill="none" strokeLinecap="round" />

      {/* Person 1 (Woman in Purple suit & grey trousers) */}
      <circle cx="52" cy="42" r="10" fill="#3B82F6" />
      <path d="M44 38 C42 45, 42 55, 46 60 C50 62, 54 62, 58 60 C62 55, 62 45, 60 38 Z" fill="#1E293B" />
      {/* Torso */}
      <path d="M42 54 L62 54 L64 88 L40 88 Z" fill="#475569" />
      {/* Legs */}
      <rect x="42" y="88" width="9" height="34" rx="2" fill="#334155" />
      <rect x="53" y="88" width="9" height="34" rx="2" fill="#334155" />

      {/* Person 2 (Man in Blue suit & khaki trousers) */}
      <circle cx="108" cy="42" r="10" fill="#F59E0B" />
      <path d="M100 36 C105 32, 114 34, 116 39 L100 39 Z" fill="#92400E" />
      {/* Torso */}
      <path d="M98 54 L118 54 L120 88 L96 88 Z" fill="#0284C7" />
      {/* Legs */}
      <rect x="98" y="88" width="9" height="34" rx="2" fill="#D97706" />
      <rect x="109" y="88" width="9" height="34" rx="2" fill="#D97706" />

      {/* Handshake Arms */}
      <path d="M60 62 L80 74 L84 72 L62 56 Z" fill="#475569" />
      <path d="M100 62 L80 74 L76 72 L98 56 Z" fill="#0284C7" />
      {/* Hands Clasp */}
      <ellipse cx="80" cy="73" rx="5" ry="3.5" fill="#FBBF24" />
    </svg>
  </div>
);

