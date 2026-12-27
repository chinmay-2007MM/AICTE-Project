import React, { useState, useRef } from 'react';
import { NavLink, Link, useNavigate, useLocation } from 'react-router-dom';
import {
  LogOut,
  ChevronDown,
  Search,
  LayoutDashboard,
  FileText,
  PlusCircle,
  ShieldCheck,
  AlertOctagon,
  ArrowRightLeft,
  RotateCcw,
  Scale,
  History,
  Cpu,
  Bell,
  MailCheck,
  BarChart3,
  Building2,
  ArrowRight,
  Menu,
  X,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

interface NavSubItem {
  to: string;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
}

interface NavQuickLink {
  label: string;
  to: string;
  external?: boolean;
}

interface NavSection {
  id: string;
  label: string;
  items: NavSubItem[];
  quickLinks: NavQuickLink[];
}

export const Navbar: React.FC = () => {
  const { user, logout, isStaff, isAdmin, isVerifier, isApprover, isAuditor } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [activeDropdown, setActiveDropdown] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const closeTimeoutRef = useRef<number | null>(null);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleMouseEnterSection = (sectionId: string) => {
    if (closeTimeoutRef.current) {
      window.clearTimeout(closeTimeoutRef.current);
      closeTimeoutRef.current = null;
    }
    setActiveDropdown(sectionId);
  };

  const handleMouseLeaveSection = () => {
    closeTimeoutRef.current = window.setTimeout(() => {
      setActiveDropdown(null);
    }, 160);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/fdrs?search=${encodeURIComponent(searchQuery.trim())}`);
    } else {
      navigate('/fdrs');
    }
  };

  const navSections: NavSection[] = [
    {
      id: 'main',
      label: 'Main',
      items: [
        {
          to: '/dashboard',
          label: 'Dashboard',
          description: 'Executive portfolio metrics & real-time compliance posture',
          icon: LayoutDashboard,
        },
        {
          to: '/fdrs',
          label: 'FDR Repository',
          description: 'Browse, filter & inspect registered security deposit receipts',
          icon: FileText,
        },
        ...(isStaff || isAdmin
          ? [
              {
                to: '/fdrs/new',
                label: 'Create Deposit Draft',
                description: 'Register a new FDR instrument and upload receipt PDF',
                icon: PlusCircle,
                badge: 'NEW',
              },
            ]
          : []),
      ],
      quickLinks: [
        { label: 'Executive Overview', to: '/dashboard' },
        { label: 'All FDR Instruments', to: '/fdrs' },
        { label: 'Landing Page', to: '/landing' },
      ],
    },
    {
      id: 'verification',
      label: 'Verification & Scrutiny',
      items: [
        {
          to: '/verifications',
          label: 'Bank Verification',
          description: 'Confirm deposit authenticity against issuing bank gateways',
          icon: ShieldCheck,
        },
        {
          to: '/discrepancies',
          label: 'Discrepancy Desk',
          description: 'Inspect and resolve OCR vs. declared parameter mismatches',
          icon: AlertOctagon,
          badge: 'OCR',
        },
        {
          to: '/releases',
          label: 'Release & Refunds',
          description: 'Manage security deposit release and encashment requests',
          icon: ArrowRightLeft,
        },
        {
          to: '/renewals',
          label: 'Renewals & Lineage',
          description: 'Track tenure extensions and predecessor-successor chains',
          icon: RotateCcw,
        },
      ],
      quickLinks: [
        { label: 'Scrutiny Workbench', to: '/verifications' },
        { label: 'Discrepancy Queue', to: '/discrepancies' },
        { label: 'Renewal Lineage', to: '/renewals' },
      ],
    },
    {
      id: 'governance',
      label: 'Governance & Rules',
      items: [
        {
          to: '/policies',
          label: 'Policy Governance (OPA)',
          description: 'Author and evaluate Open Policy Agent compliance rulesets',
          icon: Scale,
          badge: 'OPA',
        },
        {
          to: '/audit',
          label: 'Tamper-Proof Audit',
          description: 'Verify SHA-256 cryptographic hash chains & event logs',
          icon: History,
        },
      ],
      quickLinks: [
        { label: 'OPA Rule Engine', to: '/policies' },
        { label: 'Hash Chain Ledger', to: '/audit' },
        { label: 'API Docs (Swagger)', to: 'http://localhost:8000/docs', external: true },
      ],
    },
    {
      id: 'monitoring',
      label: 'Monitoring & Logs',
      items: [
        {
          to: '/scheduler',
          label: 'Automation & Scheduler',
          description: 'Calendar maturity manager & official Email/SMS triggers',
          icon: Cpu,
          badge: 'LIVE',
        },
        {
          to: '/alerts',
          label: 'Maturity Alerts',
          description: 'Automated 90/60/30/15-day maturity & overdue notifications',
          icon: Bell,
        },
        {
          to: '/notifications',
          label: 'Event Notifications',
          description: 'Official Email & SMS delivery ledger for institutions',
          icon: MailCheck,
        },
        {
          to: '/reports',
          label: 'Reports & Analytics',
          description: 'Regulatory compliance summaries & downloadable CSV reports',
          icon: BarChart3,
        },
        ...(isAdmin || isVerifier || isApprover || isAuditor
          ? [
              {
                to: '/institutions',
                label: 'Institutions Registry',
                description: 'Directory of AICTE institutions & official contact channels',
                icon: Building2,
              },
            ]
          : []),
      ],
      quickLinks: [
        { label: 'Calendar Scheduler', to: '/scheduler' },
        { label: 'Notification Outbox', to: '/notifications' },
        { label: 'Analytics & Exports', to: '/reports' },
      ],
    },
  ];

  const isSectionActive = (section: NavSection) =>
    section.items.some(
      (item) =>
        location.pathname === item.to ||
        (item.to !== '/dashboard' && location.pathname.startsWith(item.to))
    );

  return (
    <header className="sticky top-0 z-50 w-full border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex h-20 max-w-[1600px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        {/* Left: Brand Logo (Clicking navigates to Landing Page) + Search Pill */}
        <div className="flex items-center gap-6">
          <Link
            to="/landing"
            title="Click to open Main Landing Page"
            className="flex items-center gap-3 group shrink-0"
          >
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0d0c22] text-white shadow-sm transition-transform duration-200 group-hover:scale-105 group-hover:bg-[#ea4c89]">
              <svg className="h-5 w-5 fill-current" viewBox="0 0 128 128">
                <path d="M50.4 78.5a75.1 75.1 0 0 0-28.5 6.9l24.2-65.7c.7-2 1.9-3.2 3.4-3.2h29c1.5 0 2.7 1.2 3.4 3.2l24.2 65.7s-11.6-7-28.5-7L67 45.5c-.4-1.7-1.6-2.8-2.9-2.8-1.3 0-2.5 1.1-2.9 2.7L50.4 78.5Zm-1.1 28.2Zm-4.2-20.2c-2 6.6-.6 15.8 4.2 20.2a17.5 17.5 0 0 1 .2-.7 5.5 5.5 0 0 1 5.7-4.5c2.8.1 4.3 1.5 4.7 4.7.2 1.1.2 2.3.2 3.5v.4c0 2.7.7 5.2 2.2 7.4a13 13 0 0 0 5.7 4.9v-.3l-.2-.3c-1.8-5.6-.5-9.5 4.4-12.8l1.5-1a73 73 0 0 0 3.2-2.2 16 16 0 0 0 6.8-11.4c.3-2 .1-4-.6-6l-.8.6-1.6 1a37 37 0 0 1-22.4 2.7c-5-.7-9.7-2-13.2-6.2Z" />
              </svg>
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-xl font-extrabold tracking-tight text-[#0d0c22] group-hover:text-[#ea4c89] transition-colors">
                  FDRPravah
                </span>
                <span className="h-2 w-2 rounded-full bg-[#ea4c89]" />
              </div>
              <p className="text-[10px] font-medium text-slate-500 leading-none">
                Security Deposit Portal
              </p>
            </div>
          </Link>

          {/* Dribbble-Inspired Search Pill */}
          <form
            onSubmit={handleSearchSubmit}
            className="hidden xl:flex items-center rounded-full bg-[#f3f3f6] hover:bg-[#ededf2] focus-within:bg-white focus-within:ring-2 focus-within:ring-[#ea4c89]/25 border border-transparent focus-within:border-[#ea4c89]/40 pl-4 pr-1.5 py-1.5 w-72 transition-all"
          >
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="What FDR are you looking for?"
              className="w-full bg-transparent text-xs font-medium text-[#0d0c22] placeholder-slate-500 focus:outline-none"
            />
            <button
              type="submit"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#ea4c89] text-white hover:bg-[#d93b78] transition-colors shadow-sm"
              title="Search FDR Repository"
            >
              <Search className="h-3.5 w-3.5" />
            </button>
          </form>
        </div>

        {/* Center: 4 Main Horizontal Navigation Sections with Hover Mega-Menus */}
        <nav className="hidden lg:flex items-center gap-2">
          {navSections.map((section) => {
            const isOpen = activeDropdown === section.id;
            const isActive = isSectionActive(section);

            return (
              <div
                key={section.id}
                className="relative"
                onMouseEnter={() => handleMouseEnterSection(section.id)}
                onMouseLeave={handleMouseLeaveSection}
              >
                <button
                  type="button"
                  onClick={() =>
                    setActiveDropdown((prev) => (prev === section.id ? null : section.id))
                  }
                  className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2.5 text-sm font-semibold transition-all ${
                    isOpen
                      ? 'text-[#ea4c89] bg-pink-50/70'
                      : isActive
                      ? 'text-[#0d0c22] bg-slate-100/90'
                      : 'text-[#0d0c22] hover:text-[#6e6d7a] hover:bg-slate-50'
                  }`}
                >
                  <span>{section.label}</span>
                  <ChevronDown
                    className={`h-4 w-4 transition-transform duration-200 ${
                      isOpen ? 'rotate-180 text-[#ea4c89]' : 'text-slate-500'
                    }`}
                  />
                </button>

                {/* Hover Dropdown Panel (Dribbble-style Floating Card) */}
                {isOpen && (
                  <div
                    className={`absolute top-full pt-3 z-50 ${
                      section.id === 'monitoring' || section.id === 'governance'
                        ? 'right-0'
                        : 'left-0'
                    }`}
                  >
                    <div className="w-[540px] rounded-2xl border border-slate-100 bg-white p-6 shadow-[0_20px_60px_-10px_rgba(13,12,34,0.16)] ring-1 ring-slate-900/5 animate-fade-in">
                      <div className="grid grid-cols-12 gap-6">
                        {/* Left Column: Detailed Component Cards with Icons & Subtitles */}
                        <div className="col-span-8 space-y-1.5 pr-4 border-r border-slate-100">
                          {section.items.map((item) => {
                            const Icon = item.icon;
                            return (
                              <NavLink
                                key={item.to}
                                to={item.to}
                                onClick={() => setActiveDropdown(null)}
                                className={({ isActive: itemActive }) =>
                                  `group/item flex items-start gap-3.5 rounded-xl p-3 transition-all ${
                                    itemActive
                                      ? 'bg-pink-50/60 text-[#0d0c22]'
                                      : 'hover:bg-slate-50 text-[#0d0c22]'
                                  }`
                                }
                              >
                                <div className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200/80 bg-white text-[#0d0c22] shadow-2xs group-hover/item:border-[#ea4c89]/40 group-hover/item:text-[#ea4c89] transition-colors">
                                  <Icon className="h-4 w-4" />
                                </div>
                                <div className="flex-1 min-w-0">
                                  <div className="flex items-center gap-2">
                                    <span className="text-sm font-bold text-[#0d0c22] group-hover/item:text-[#ea4c89] transition-colors">
                                      {item.label}
                                    </span>
                                    {item.badge && (
                                      <span className="rounded-md bg-[#ea4c89] px-1.5 py-0.5 text-[9px] font-extrabold uppercase tracking-wider text-white">
                                        {item.badge}
                                      </span>
                                    )}
                                  </div>
                                  <p className="mt-0.5 text-xs text-slate-500 leading-snug">
                                    {item.description}
                                  </p>
                                </div>
                              </NavLink>
                            );
                          })}
                        </div>

                        {/* Right Column: Quick Links with Arrows */}
                        <div className="col-span-4 flex flex-col justify-between py-1">
                          <div className="space-y-3">
                            <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                              Quick Links
                            </p>
                            <ul className="space-y-2.5">
                              {section.quickLinks.map((ql) => (
                                <li key={ql.label}>
                                  {ql.external ? (
                                    <a
                                      href={ql.to}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      onClick={() => setActiveDropdown(null)}
                                      className="group/ql inline-flex items-center gap-1.5 text-xs font-semibold text-[#0d0c22] hover:text-[#ea4c89] transition-colors"
                                    >
                                      <span>{ql.label}</span>
                                      <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover/ql:translate-x-0.5" />
                                    </a>
                                  ) : (
                                    <Link
                                      to={ql.to}
                                      onClick={() => setActiveDropdown(null)}
                                      className="group/ql inline-flex items-center gap-1.5 text-xs font-semibold text-[#0d0c22] hover:text-[#ea4c89] transition-colors"
                                    >
                                      <span>{ql.label}</span>
                                      <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover/ql:translate-x-0.5" />
                                    </Link>
                                  )}
                                </li>
                              ))}
                            </ul>
                          </div>

                          <div className="mt-4 rounded-xl bg-slate-50 p-3 border border-slate-100">
                            <p className="text-[11px] font-semibold text-[#0d0c22]">
                              {section.label}
                            </p>
                            <p className="text-[10px] text-slate-500 mt-0.5">
                              AICTE Regulatory Portal
                            </p>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Right: Clean Action Buttons (Removed "AICTE Central Administrator" & "SYSTEM ADMIN") */}
        <div className="flex items-center gap-3">
          {user ? (
            <button
              onClick={handleLogout}
              title="Log out"
              className="inline-flex items-center gap-2 rounded-full bg-[#0d0c22] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#2b2940] transition-colors shadow-sm"
            >
              <span>Log out</span>
              <LogOut className="h-3.5 w-3.5" />
            </button>
          ) : (
            <button
              onClick={() => navigate('/login')}
              className="rounded-full bg-[#0d0c22] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#2b2940] transition-colors"
            >
              Log in
            </button>
          )}

          {/* Mobile Hamburger Trigger */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="flex lg:hidden h-10 w-10 items-center justify-center rounded-xl border border-slate-200 text-[#0d0c22] hover:bg-slate-50"
            aria-label="Toggle Menu"
          >
            {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Responsive Mobile / Tablet Dropdown Menu */}
      {mobileMenuOpen && (
        <div className="lg:hidden border-t border-slate-200 bg-white px-4 py-5 space-y-5 max-h-[80vh] overflow-y-auto shadow-xl">
          {navSections.map((section) => (
            <div key={section.id} className="space-y-2">
              <h4 className="px-2 text-xs font-extrabold uppercase tracking-wider text-[#ea4c89]">
                {section.label}
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={() => setMobileMenuOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-3 rounded-xl px-3 py-2.5 text-xs font-semibold transition ${
                          isActive
                            ? 'bg-[#0d0c22] text-white'
                            : 'text-[#0d0c22] hover:bg-slate-100'
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </header>
  );
};
