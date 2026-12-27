import React, { useState, useEffect } from 'react';
import { ChevronDown, ChevronUp, Sparkles } from 'lucide-react';

export type StudioCardTheme = 'indigo' | 'emerald' | 'amber' | 'rose' | 'slate' | 'violet';

export interface StudioMetric {
  label: string;
  value: React.ReactNode;
  mono?: boolean;
}

export interface StudioCardProps {
  /** Top-left badge inside the visual hero banner (e.g. StatusBadge or code pill) */
  badge?: React.ReactNode;
  /** Top-right secondary badge inside the visual hero banner */
  topRightBadge?: React.ReactNode;
  /** Centerpiece visual icon or emblem rendered next to the hero metric */
  icon?: React.ReactNode;
  /** Large centerpiece metric or amount displayed at the top of the hero banner */
  heroMetric?: React.ReactNode;
  /** Small caption under the hero metric */
  heroLabel?: string;
  /** Primary card title rendered in the clean white bottom pedestal */
  title: React.ReactNode;
  /** Secondary subtitle rendered directly under the title */
  subtitle?: React.ReactNode;
  /** Compact 2- or 3-column metrics strip inside the white pedestal */
  metrics?: StudioMetric[];
  /** Color theme for the icon accent */
  theme?: StudioCardTheme;
  /** Optional bank name (auto-detected from card text if omitted) */
  bankName?: string;
  /** Optional college / technical institution name for institution-scoped cards */
  collegeName?: string;
  /** Optional AICTE permanent institution code (e.g. COEP-001, AICTE-INST-005) */
  collegeCode?: string;
  /** Explicit visual mode override ('auto' resolves bank vs college automatically) */
  visualMode?: 'auto' | 'bank' | 'college';
  /** Whether the inline detail drawer is currently expanded */
  isExpanded?: boolean;
  /** Toggle handler when the user clicks the card */
  onToggleExpand?: () => void;
  /** Expanded content drawer (shown on click) */
  children?: React.ReactNode;
  /** Quick action buttons rendered in the pedestal footer */
  footerActions?: React.ReactNode;
  /** Optional custom className */
  className?: string;
}

interface EntityVisual {
  kind: 'bank' | 'college';
  shortCode: string;
  fullName: string;
  caption: string;
  imageUrl: string;
  fallbackUrl: string;
  headerGradient: string;
}

const resolveBankVisual = (rawText: string): EntityVisual | null => {
  const text = rawText.toLowerCase();

  if (text.includes('state bank') || /\bsbi\b/.test(text) || text.includes('sbin')) {
    return {
      kind: 'bank',
      shortCode: 'SBI',
      fullName: 'State Bank of India',
      caption: 'PSU CUSTODIAN • CBS VERIFIED',
      imageUrl: '/brands/banks/sbi.jpg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#2a0e38] via-[#2b1752] to-[#141742]',
    };
  }
  if (text.includes('hdfc')) {
    return {
      kind: 'bank',
      shortCode: 'HDFC',
      fullName: 'HDFC Bank Limited',
      caption: 'SCHEDULED COMMERCIAL BANK',
      imageUrl: '/brands/banks/hdfc.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#06152d] via-[#0a264f] to-[#3b0c18]',
    };
  }
  if (text.includes('icici')) {
    return {
      kind: 'bank',
      shortCode: 'ICICI',
      fullName: 'ICICI Bank Limited',
      caption: 'CORPORATE TREASURY DESK',
      imageUrl: '/brands/banks/icici.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#2e1109] via-[#4a1810] to-[#0b1936]',
    };
  }
  if (text.includes('axis') || text.includes('utib')) {
    return {
      kind: 'bank',
      shortCode: 'AXIS',
      fullName: 'Axis Bank Limited',
      caption: 'INSTITUTIONAL LIEN SERVICES',
      imageUrl: '/brands/banks/axis.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#33081c] via-[#4d0d29] to-[#1a0924]',
    };
  }
  if (text.includes('punjab national') || /\bpnb\b/.test(text) || text.includes('punb')) {
    return {
      kind: 'bank',
      shortCode: 'PNB',
      fullName: 'Punjab National Bank',
      caption: 'NATIONALIZED PSU BANK',
      imageUrl: '/brands/banks/pnb.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#360718] via-[#4f0b22] to-[#260b19]',
    };
  }
  if (text.includes('canara') || text.includes('cnrb')) {
    return {
      kind: 'bank',
      shortCode: 'CANARA',
      fullName: 'Canara Bank',
      caption: 'GOVT. OF INDIA UNDERTAKING',
      imageUrl: '/brands/banks/canara.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#04223a] via-[#063261] to-[#151636]',
    };
  }
  if (text.includes('baroda') || /\bbob\b/.test(text) || text.includes('barb')) {
    return {
      kind: 'bank',
      shortCode: 'BoB',
      fullName: 'Bank of Baroda',
      caption: 'PUBLIC SECTOR UNDERTAKING',
      imageUrl: '/brands/banks/bob.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#361407] via-[#541f0c] to-[#121f54]',
    };
  }
  if (text.includes('union bank') || text.includes('ubin')) {
    return {
      kind: 'bank',
      shortCode: 'UBI',
      fullName: 'Union Bank of India',
      caption: 'CENTRAL PUBLIC SECTOR BANK',
      imageUrl: '/brands/banks/union.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#330a12] via-[#15285c] to-[#091330]',
    };
  }
  if (text.includes('kotak') || text.includes('kkbk')) {
    return {
      kind: 'bank',
      shortCode: 'KOTAK',
      fullName: 'Kotak Mahindra Bank',
      caption: 'SCHEDULED COMMERCIAL BANK',
      imageUrl: '/brands/banks/kotak.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#061c3d] via-[#0b1f47] to-[#3d0a16]',
    };
  }
  if (
    text.includes('indian bank') ||
    text.includes('idib') ||
    text.includes('bank of india') ||
    text.includes('bkid')
  ) {
    return {
      kind: 'bank',
      shortCode: 'INDIAN',
      fullName: 'Indian Bank',
      caption: 'NATIONALIZED COMMERCIAL BANK',
      imageUrl: '/brands/banks/indian.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#071f4a] via-[#0a2963] to-[#2e2006]',
    };
  }
  if (
    text.includes('idbi') ||
    text.includes('ibkl') ||
    text.includes('indusind') ||
    text.includes('yes bank')
  ) {
    return {
      kind: 'bank',
      shortCode: 'IDBI',
      fullName: 'IDBI Bank Limited',
      caption: 'SFMS & CBS CLEARING',
      imageUrl: '/brands/banks/idbi.svg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-[#042f24] via-[#063f30] to-[#0f172a]',
    };
  }

  return null;
};

interface CollegeMapping {
  keywords: string[];
  slug: string;
  shortCode: string;
  displayName: string;
  cityLabel: string;
}

const COLLEGE_MAPPINGS: CollegeMapping[] = [
  {
    keywords: ['coep', 'coep-001', 'pune'],
    slug: 'coep',
    shortCode: 'COEP-001',
    displayName: 'COEP Technological University',
    cityLabel: 'Pune, Maharashtra',
  },
  {
    keywords: ['vjti', 'vjti-002', 'veermata jijabai', 'matunga'],
    slug: 'vjti',
    shortCode: 'VJTI-002',
    displayName: 'VJTI Mumbai',
    cityLabel: 'Mumbai, Maharashtra',
  },
  {
    keywords: ['aicte-inst-003', 'delhi technological', 'dtu.example.edu', 'dtu'],
    slug: 'dtu',
    shortCode: 'DTU-003',
    displayName: 'Delhi Technological University',
    cityLabel: 'New Delhi',
  },
  {
    keywords: ['aicte-inst-004', 'guindy', 'annauniv', 'ceg'],
    slug: 'ceg',
    shortCode: 'CEG-004',
    displayName: 'College of Engineering, Guindy',
    cityLabel: 'Chennai, Tamil Nadu',
  },
  {
    keywords: ['aicte-inst-005', 'jadavpur'],
    slug: 'jadavpur',
    shortCode: 'JU-005',
    displayName: 'Jadavpur University',
    cityLabel: 'Kolkata, West Bengal',
  },
  {
    keywords: ['aicte-inst-006', 'bms college', 'b.m.s', 'bmsce'],
    slug: 'bmsce',
    shortCode: 'BMSCE-006',
    displayName: 'BMS College of Engineering',
    cityLabel: 'Bengaluru, Karnataka',
  },
  {
    keywords: ['aicte-inst-007', 'r.v. college', 'rv college', 'rvce'],
    slug: 'rvce',
    shortCode: 'RVCE-007',
    displayName: 'R.V. College of Engineering',
    cityLabel: 'Bengaluru, Karnataka',
  },
  {
    keywords: ['aicte-inst-008', 'psg college', 'psgtech', 'psg tech'],
    slug: 'psg',
    shortCode: 'PSG-008',
    displayName: 'PSG College of Technology',
    cityLabel: 'Coimbatore, Tamil Nadu',
  },
  {
    keywords: ['aicte-inst-009', 'thapar', 'patiala'],
    slug: 'thapar',
    shortCode: 'TIET-009',
    displayName: 'Thapar Institute of Engineering',
    cityLabel: 'Patiala, Punjab',
  },
  {
    keywords: ['aicte-inst-010', 'birla institute', 'bitmesra', 'mesra'],
    slug: 'bitmesra',
    shortCode: 'BIT-010',
    displayName: 'BIT Mesra',
    cityLabel: 'Ranchi, Jharkhand',
  },
  {
    keywords: ['aicte-inst-011', 'harcourt butler', 'hbtu'],
    slug: 'hbtu',
    shortCode: 'HBTU-011',
    displayName: 'Harcourt Butler Technical Univ.',
    cityLabel: 'Kanpur, Uttar Pradesh',
  },
  {
    keywords: ['aicte-inst-012', 'chemical technology', 'ictmumbai'],
    slug: 'ict',
    shortCode: 'ICT-012',
    displayName: 'Institute of Chemical Technology',
    cityLabel: 'Mumbai, Maharashtra',
  },
  {
    keywords: ['aicte-inst-013', 'walchand', 'sangli'],
    slug: 'walchand',
    shortCode: 'WCE-013',
    displayName: 'Walchand College of Engineering',
    cityLabel: 'Sangli, Maharashtra',
  },
  {
    keywords: ['aicte-inst-014', 'sardar patel', 'spit.ac.in', 'andheri'],
    slug: 'spit',
    shortCode: 'SPIT-014',
    displayName: 'Sardar Patel Institute of Tech.',
    cityLabel: 'Mumbai, Maharashtra',
  },
  {
    keywords: ['aicte-inst-015', 'motilal nehru', 'mnnit', 'prayagraj', 'allahabad'],
    slug: 'mnnit',
    shortCode: 'MNNIT-015',
    displayName: 'MNNIT Allahabad',
    cityLabel: 'Prayagraj, Uttar Pradesh',
  },
  {
    keywords: ['aicte-inst-016', 'chaitanya bharathi', 'cbit', 'gandipet'],
    slug: 'cbit',
    shortCode: 'CBIT-016',
    displayName: 'Chaitanya Bharathi Inst. of Tech.',
    cityLabel: 'Hyderabad, Telangana',
  },
  {
    keywords: ['aicte-inst-017', 'vasavi', 'vce.ac.in'],
    slug: 'vasavi',
    shortCode: 'VCE-017',
    displayName: 'Vasavi College of Engineering',
    cityLabel: 'Hyderabad, Telangana',
  },
  {
    keywords: ['aicte-inst-018', 'l.d. college', 'l. d. college', 'ldce', 'ahmedabad'],
    slug: 'ldce',
    shortCode: 'LDCE-018',
    displayName: 'L.D. College of Engineering',
    cityLabel: 'Ahmedabad, Gujarat',
  },
  {
    keywords: ['aicte-inst-019', 'government college of technology', 'gct.ac.in'],
    slug: 'gct',
    shortCode: 'GCT-019',
    displayName: 'Govt. College of Technology',
    cityLabel: 'Coimbatore, Tamil Nadu',
  },
  {
    keywords: ['aicte-inst-020', 'netaji subhas', 'nsut', 'dwarka'],
    slug: 'nsut',
    shortCode: 'NSUT-020',
    displayName: 'Netaji Subhas Univ. of Technology',
    cityLabel: 'New Delhi',
  },
  {
    keywords: ['aicte-inst-021', 'indira gandhi delhi', 'igdtuw', 'kashmere gate'],
    slug: 'igdtuw',
    shortCode: 'IGDTUW-021',
    displayName: 'IGDTUW New Delhi',
    cityLabel: 'New Delhi',
  },
  {
    keywords: ['aicte-inst-022', 'osmania', 'uceou'],
    slug: 'osmania',
    shortCode: 'UCEOU-022',
    displayName: 'University College of Engg., Osmania',
    cityLabel: 'Hyderabad, Telangana',
  },
  {
    keywords: ['aicte-inst-023', 'andhra university', 'visakhapatnam'],
    slug: 'andhra',
    shortCode: 'AUCE-023',
    displayName: 'Andhra University College of Engg.',
    cityLabel: 'Visakhapatnam, AP',
  },
  {
    keywords: ['aicte-inst-024', 'thrissur', 'gectcr'],
    slug: 'gectcr',
    shortCode: 'GECT-024',
    displayName: 'Govt. Engineering College Thrissur',
    cityLabel: 'Thrissur, Kerala',
  },
  {
    keywords: ['aicte-inst-025', 'national institute of engineering', 'nie.ac.in', 'mysuru', 'mysore'],
    slug: 'nie',
    shortCode: 'NIE-025',
    displayName: 'National Institute of Engineering',
    cityLabel: 'Mysuru, Karnataka',
  },
];

const resolveCollegeVisual = (rawText: string, explicitCode?: string): EntityVisual | null => {
  const text = `${explicitCode || ''} ${rawText}`.toLowerCase();

  for (const item of COLLEGE_MAPPINGS) {
    if (item.keywords.some((kw) => text.includes(kw))) {
      return {
        kind: 'college',
        shortCode: explicitCode || item.shortCode,
        fullName: item.displayName,
        caption: item.cityLabel,
        imageUrl: `/brands/colleges/${item.slug}.jpg`,
        fallbackUrl: '/brands/colleges/campus_default.jpg',
        headerGradient: 'from-slate-900 via-indigo-950 to-slate-900',
      };
    }
  }

  if (
    explicitCode ||
    text.includes('college') ||
    text.includes('university') ||
    text.includes('institute') ||
    text.includes('aicte-inst') ||
    text.includes('engineering') ||
    text.includes('technical')
  ) {
    return {
      kind: 'college',
      shortCode: explicitCode || 'AICTE CAMPUS',
      fullName: 'AICTE Approved Technical Institution',
      caption: 'Accredited Higher Education Campus',
      imageUrl: '/brands/colleges/campus_default.jpg',
      fallbackUrl: '/brands/banks/aicte.svg',
      headerGradient: 'from-slate-900 via-indigo-950 to-slate-900',
    };
  }

  return null;
};

const DEFAULT_REGULATORY_VISUAL: EntityVisual = {
  kind: 'bank',
  shortCode: 'AICTE • RBI',
  fullName: 'AICTE Regulatory Security Custody',
  caption: 'SCHEDULED CUSTODIAN GATEWAY',
  imageUrl: '/brands/banks/aicte.svg',
  fallbackUrl: '/brands/banks/sbi.jpg',
  headerGradient: 'from-slate-900 via-indigo-950 to-slate-900',
};

const THEME_GLOWS: Record<StudioCardTheme, string> = {
  indigo: 'bg-indigo-500/25 text-indigo-200 border-indigo-400/35',
  emerald: 'bg-emerald-500/25 text-emerald-200 border-emerald-400/35',
  amber: 'bg-amber-500/25 text-amber-200 border-amber-400/35',
  rose: 'bg-rose-500/25 text-rose-200 border-rose-400/35',
  violet: 'bg-violet-500/25 text-violet-200 border-violet-400/35',
  slate: 'bg-slate-500/25 text-slate-200 border-slate-400/35',
};

const nodeToText = (node: React.ReactNode): string => {
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  return '';
};

export const StudioCard: React.FC<StudioCardProps> = ({
  badge,
  topRightBadge,
  icon,
  heroMetric,
  heroLabel,
  title,
  subtitle,
  metrics,
  theme = 'indigo',
  bankName,
  collegeName,
  collegeCode,
  visualMode = 'auto',
  isExpanded = false,
  onToggleExpand,
  children,
  footerActions,
  className = '',
}) => {
  const combinedHint = `${nodeToText(title)} ${nodeToText(subtitle)} ${nodeToText(heroMetric)} ${
    heroLabel || ''
  }`;

  let entityVisual: EntityVisual = DEFAULT_REGULATORY_VISUAL;

  if (visualMode === 'college' || ((collegeName || collegeCode) && !bankName)) {
    entityVisual =
      resolveCollegeVisual(`${collegeName || ''} ${combinedHint}`, collegeCode) ||
      DEFAULT_REGULATORY_VISUAL;
  } else if (visualMode === 'bank' || bankName) {
    entityVisual =
      resolveBankVisual(`${bankName || ''} ${combinedHint}`) ||
      resolveCollegeVisual(`${collegeName || ''} ${combinedHint}`, collegeCode) ||
      DEFAULT_REGULATORY_VISUAL;
  } else {
    entityVisual =
      resolveBankVisual(combinedHint) ||
      resolveCollegeVisual(combinedHint, collegeCode) ||
      DEFAULT_REGULATORY_VISUAL;
  }

  const [imgSrc, setImgSrc] = useState<string>(entityVisual.imageUrl);
  useEffect(() => {
    setImgSrc(entityVisual.imageUrl);
  }, [entityVisual.imageUrl]);

  return (
    <div
      onClick={onToggleExpand}
      className={`studio-card group flex flex-col cursor-pointer select-none ${
        isExpanded ? 'ring-2 ring-indigo-500/30 border-indigo-400' : ''
      } ${className}`}
    >
      {/* Upper Showcase Header — Amount on Top + Respective Bank/College Image Below Amount (Never covers full card) */}
      <div
        className={`studio-card-banner relative w-full overflow-hidden bg-gradient-to-br ${entityVisual.headerGradient} pt-3.5 pb-3 px-3.5`}
      >
        {/* Ambient Subtle Glow */}
        <div className="pointer-events-none absolute -top-12 -right-12 w-36 h-36 rounded-full bg-white/10 blur-2xl" />

        {/* Row 1: Top Floating Status Badges */}
        {(badge || topRightBadge) && (
          <div className="relative z-10 flex items-center justify-between gap-2 mb-2.5 px-0.5">
            <div>{badge}</div>
            <div>{topRightBadge}</div>
          </div>
        )}

        {/* Row 2: Crisp Amount / Hero Metric Bar */}
        <div className="relative z-10 flex items-center justify-between gap-3 px-1 pb-2.5 text-white">
          <div className="flex items-center gap-2.5 min-w-0">
            {icon && (
              <div
                className={`w-9 h-9 shrink-0 rounded-xl border backdrop-blur-md flex items-center justify-center transition-transform duration-500 group-hover:scale-105 ${THEME_GLOWS[theme]}`}
              >
                {icon}
              </div>
            )}
            <div className="min-w-0 text-left">
              {heroMetric && (
                <div className="text-lg sm:text-xl font-extrabold tracking-tight font-mono text-white leading-tight truncate">
                  {heroMetric}
                </div>
              )}
              {heroLabel && (
                <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-300/90 truncate mt-0.5">
                  {heroLabel}
                </div>
              )}
            </div>
          </div>

          <span className="shrink-0 rounded-md bg-white/10 border border-white/15 px-2 py-0.5 font-mono text-[9px] font-bold uppercase tracking-wider text-white/90">
            {entityVisual.shortCode}
          </span>
        </div>

        {/* Row 3: Respective Bank Brand Banner or College Campus Photograph — Strictly Below the Amount */}
        <div className="relative z-10 h-36 w-full overflow-hidden rounded-xl border border-white/15 bg-slate-950 shadow-lg">
          <img
            src={imgSrc}
            alt={entityVisual.fullName}
            loading="lazy"
            onError={() => {
              if (imgSrc !== entityVisual.fallbackUrl) {
                setImgSrc(entityVisual.fallbackUrl);
              }
            }}
            className="studio-card-banner-bg h-full w-full object-cover object-center"
          />

          {/* Animated diagonal sheen on hover */}
          <div className="studio-card-sheen" />

          {/* Subtle bottom caption bar for college campus photos so location/campus identity is crystal clear */}
          {entityVisual.kind === 'college' && (
            <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950/85 via-slate-950/35 to-transparent px-3 pt-5 pb-2 flex items-end justify-between gap-2">
              <span className="text-[10px] font-bold tracking-wide text-white drop-shadow-xs truncate">
                {entityVisual.fullName}
              </span>
              <span className="shrink-0 text-[9px] font-mono font-semibold text-indigo-200 bg-black/40 backdrop-blur-xs px-1.5 py-0.5 rounded border border-white/15">
                {entityVisual.caption}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Bottom White Pedestal — Uncovered Clean White Surface */}
      <div className="flex-1 flex flex-col justify-between bg-white px-5 pt-4 pb-4 text-center">
        <div>
          <h3 className="text-base font-extrabold text-slate-900 tracking-tight leading-snug group-hover:text-indigo-600 transition-colors line-clamp-1">
            {title}
          </h3>
          {subtitle && (
            <div className="text-xs font-medium text-slate-500 mt-1 line-clamp-1">
              {subtitle}
            </div>
          )}

          {/* Optional Compact Metrics Strip */}
          {metrics && metrics.length > 0 && (
            <div
              className={`mt-4 pt-3.5 border-t border-slate-100 grid gap-2 ${
                metrics.length === 3
                  ? 'grid-cols-3'
                  : metrics.length === 2
                  ? 'grid-cols-2'
                  : 'grid-cols-1'
              }`}
            >
              {metrics.map((m, idx) => (
                <div key={idx} className="px-1">
                  <span className="block text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    {m.label}
                  </span>
                  <span
                    className={`block text-xs font-bold text-slate-800 mt-0.5 truncate ${
                      m.mono ? 'font-mono' : ''
                    }`}
                  >
                    {m.value}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Interactive Hover / Click Cue Bar */}
        <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px]">
          {footerActions ? (
            <div onClick={(e) => e.stopPropagation()} className="flex items-center gap-1.5">
              {footerActions}
            </div>
          ) : (
            <span className="inline-flex items-center gap-1 text-slate-400 font-medium group-hover:text-indigo-500 transition-colors">
              <Sparkles className="w-3 h-3" /> Interactive Card
            </span>
          )}

          <span className="inline-flex items-center gap-1 font-bold text-indigo-600 group-hover:translate-x-0.5 transition-transform">
            {isExpanded ? (
              <>
                Close <ChevronUp className="w-3.5 h-3.5" />
              </>
            ) : (
              <>
                Inspect <ChevronDown className="w-3.5 h-3.5" />
              </>
            )}
          </span>
        </div>
      </div>

      {/* Expandable Detail Drawer on Click */}
      {isExpanded && children && (
        <div
          onClick={(e) => e.stopPropagation()}
          className="px-5 py-4 bg-slate-50/95 border-t border-indigo-100 text-left space-y-3 animate-fade-down cursor-default"
        >
          {children}
        </div>
      )}
    </div>
  );
};
