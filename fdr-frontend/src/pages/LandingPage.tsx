import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronDown,
  Check,
  Menu,
  X,
  ArrowRight,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { HeroCarousel } from '../components/landing/HeroCarousel';
import { StakeholderCarousel } from '../components/landing/StakeholderCarousel';
import { AccessSection } from '../components/landing/AccessSection';
import { DigiLockerWorkflow } from '../components/landing/DigiLockerWorkflow';
import { DigiLockerFooter } from '../components/landing/DigiLockerFooter';
import {
  RepositoryIcon,
  OcrIcon,
  BankVerifyIcon,
  MaturityIcon,
  WorkflowIcon,
  AuditIcon,
  RbacIcon,
  AnalyticsIcon,
  LifecycleIcon,
} from '../components/landing/ColorfulFeatureIcons';

const featuresContent = [
  {
    icon: RepositoryIcon,
    title: 'Centralized FDR Repository',
    description:
      'Maintain institution-wise and instrument-wise records, including deposit amounts, issuing bank details, reference numbers, issue dates, maturity dates, and administrative status.',
    badge: 'Core Registry',
    badgeColor: 'bg-blue-100 text-blue-800 border-blue-200',
    iconBg: 'bg-blue-50/80 border-blue-200 text-blue-600',
    cardBorder: 'hover:border-blue-400 hover:shadow-blue-100/50',
  },
  {
    icon: OcrIcon,
    title: 'Document Intelligence with OCR',
    description:
      'Extract relevant information from uploaded FDR documents, compare extracted fields with submitted records, and flag potential inconsistencies for human review.',
    badge: 'AI Vision Engine',
    badgeColor: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    iconBg: 'bg-emerald-50/80 border-emerald-200 text-emerald-600',
    cardBorder: 'hover:border-emerald-400 hover:shadow-emerald-100/50',
  },
  {
    icon: BankVerifyIcon,
    title: 'Bank Verification Integration',
    description:
      'Support authorized bank verification through a defined integration interface. The prototype uses a simulated bank API to demonstrate verification scenarios without claiming a live bank connection.',
    badge: 'Direct Gateway',
    badgeColor: 'bg-amber-100 text-amber-800 border-amber-200',
    iconBg: 'bg-amber-50/80 border-amber-200 text-amber-600',
    cardBorder: 'hover:border-amber-400 hover:shadow-amber-100/50',
  },
  {
    icon: MaturityIcon,
    title: 'Maturity & Renewal Monitoring',
    description:
      'Track approaching maturity dates, identify overdue instruments, and generate reminders for renewal, replacement, and other required follow-up actions.',
    badge: 'Automated Alerts',
    badgeColor: 'bg-rose-100 text-rose-800 border-rose-200',
    iconBg: 'bg-rose-50/80 border-rose-200 text-rose-600',
    cardBorder: 'hover:border-rose-400 hover:shadow-rose-100/50',
  },
  {
    icon: WorkflowIcon,
    title: 'Officer Review & Approval Workflow',
    description:
      'Enable authorized officers to review submissions, record scrutiny observations, request corrections, and process release or refund requests through controlled approval stages.',
    badge: 'Multi-Stage Governance',
    badgeColor: 'bg-purple-100 text-purple-800 border-purple-200',
    iconBg: 'bg-purple-50/80 border-purple-200 text-purple-600',
    cardBorder: 'hover:border-purple-400 hover:shadow-purple-100/50',
  },
  {
    icon: AuditIcon,
    title: 'Audit Trail & Accountability',
    description:
      'Maintain a traceable history of submissions, document changes, verification results, officer observations, and approval decisions.',
    badge: 'SHA-256 Ledger',
    badgeColor: 'bg-cyan-100 text-cyan-800 border-cyan-200',
    iconBg: 'bg-cyan-50/80 border-cyan-200 text-cyan-600',
    cardBorder: 'hover:border-cyan-400 hover:shadow-cyan-100/50',
  },
  {
    icon: RbacIcon,
    title: 'Role-Based Access Control',
    description:
      'Separate access and permitted actions for institutional representatives, reviewing officers, administrators, and other authorized stakeholders.',
    badge: 'Zero Trust Security',
    badgeColor: 'bg-orange-100 text-orange-800 border-orange-200',
    iconBg: 'bg-orange-50/80 border-orange-200 text-orange-600',
    cardBorder: 'hover:border-orange-400 hover:shadow-orange-100/50',
  },
  {
    icon: AnalyticsIcon,
    title: 'Dashboards & Reports',
    description:
      'Provide visibility into active, expiring, matured, renewed, released, and pending instruments, helping officials identify cases that require attention.',
    badge: 'Live Analytics',
    badgeColor: 'bg-sky-100 text-sky-800 border-sky-200',
    iconBg: 'bg-sky-50/80 border-sky-200 text-sky-600',
    cardBorder: 'hover:border-sky-400 hover:shadow-sky-100/50',
  },
  {
    icon: LifecycleIcon,
    title: 'End-to-End Lifecycle Management',
    description:
      'Coordinate the complete security deposit journey from initial institutional submission through verification, maturity monitoring, renewal, and authorized release.',
    badge: 'Full Cycle Tracking',
    badgeColor: 'bg-fuchsia-100 text-fuchsia-800 border-fuchsia-200',
    iconBg: 'bg-fuchsia-50/80 border-fuchsia-200 text-fuchsia-600',
    cardBorder: 'hover:border-fuchsia-400 hover:shadow-fuchsia-100/50',
  },
];

const pricingPlans = [
  {
    name: 'Institutional Portal',
    price: 'Authorized',
    period: '/ Institutions',
    description: 'For institutional representatives submitting and managing FDR records',
    features: [
      'FDR detail submission & document upload',
      'Automated field pre-validation',
      'Maturity date and renewal notifications',
      'Release and refund request initiation',
    ],
    ctaText: 'Institutional Access',
    featured: false,
  },
  {
    name: 'Regulation Bureau',
    price: 'Authorized',
    period: '/ AICTE Bureau',
    description: 'For AICTE scrutiny officials reviewing compliance and verification',
    badge: 'PRIMARY SCRUTINY',
    features: [
      'Side-by-side OCR discrepancy inspection',
      'Simulated bank verification console',
      'Scrutiny remarks & deficiency notices',
      'Controlled multi-stage approval workflow',
      'Comprehensive scrutiny audit logs',
    ],
    ctaText: 'Scrutiny Console',
    featured: true,
  },
  {
    name: 'Administration & Audit',
    price: 'Authorized',
    period: '/ Administration',
    description: 'For administrative authorities overseeing system-wide operations',
    features: [
      'Complete audit trail and history inspection',
      'System-wide compliance monitoring',
      'Role-based permission administration',
      'Maturity and overdue reporting',
      'Simulated bank interface parameters',
    ],
    ctaText: 'Administrative Oversight',
    featured: false,
  },
];

const faqItems = [
  {
    question: 'What is FDRPravah?',
    answer:
      'FDRPravah is a centralized portal prototype for managing security deposits and FDR records associated with applicable AICTE approval and compliance processes.',
  },
  {
    question: 'How does document verification work?',
    answer:
      'The system extracts relevant fields from uploaded documents, checks for inconsistencies, and supports verification through a simulated bank API in the prototype. Final scrutiny remains subject to authorized review.',
  },
  {
    question: 'Can institutions track maturity and renewal dates?',
    answer:
      'Yes. The system tracks instrument dates and identifies upcoming maturity, overdue actions, and renewal requirements.',
  },
  {
    question: 'How are release requests handled?',
    answer:
      'Release or refund requests move through a controlled review and approval workflow. The system records actions and decisions; it does not independently authorize a financial release.',
  },
  {
    question: 'Does the prototype connect to real banks?',
    answer:
      'No live bank connection is assumed. The prototype uses synthetic records and simulated bank responses to demonstrate the integration workflow. A production integration would require formal authorization and access to an approved bank verification interface.',
  },
  {
    question: 'How is access and data security managed?',
    answer:
      'FDRPravah is designed around role-based permissions, secure document handling, controlled approval workflows, and auditable administrative actions, restricting access strictly to authorized stakeholders.',
  },
];

export const LandingPage: React.FC = () => {
  const { user } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [openFaqIndex, setOpenFaqIndex] = useState<number | null>(0);
  const [contactSubmitted, setContactSubmitted] = useState(false);

  const portalTarget = user ? '/dashboard' : '/login';

  const handleContactSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setContactSubmitted(true);
    e.currentTarget.reset();
  };

  return (
    <div className="min-h-screen bg-white text-mono-black font-sans antialiased scroll-smooth">
      {/* Top Navigation */}
      <nav className="fixed top-0 z-50 w-full border-b border-slate-200/80 bg-white/95 backdrop-blur-md shadow-xs">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex h-16 items-center justify-between">
            <div className="flex items-center gap-3">
              <Link to={portalTarget} className="flex items-center gap-3 group">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-sky-500 text-white shadow-md shadow-blue-500/20 group-hover:scale-105 transition-transform">
                  <svg className="h-6 w-6 fill-current" viewBox="0 0 24 24">
                    <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM14 13v4h-4v-4H7l5-5 5 5h-3z" />
                  </svg>
                </div>
                <div className="flex flex-col">
                  <div className="flex items-center gap-2">
                    <span className="text-xl font-black text-slate-900 tracking-tight">
                      FDR<span className="text-blue-600">Pravah</span>
                    </span>
                    <span className="rounded-full bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-200/80 px-2 py-0.5 text-[10px] font-extrabold text-blue-700 tracking-wider">
                      GOVT OF INDIA
                    </span>
                  </div>
                  <span className="text-[10px] font-semibold text-slate-500 tracking-tight">
                    AICTE Fixed Deposit Management • SIH2026
                  </span>
                </div>
              </Link>
            </div>

            <div className="hidden items-center space-x-7 md:flex text-sm font-semibold text-slate-600">
              <a href="#features" className="hover:text-blue-600 transition-colors">
                Features
              </a>
              <a href="#how-it-works" className="hover:text-blue-600 transition-colors">
                Workflow
              </a>
              <a href="#pricing" className="hover:text-blue-600 transition-colors">
                Security
              </a>
              <a href="#faq" className="hover:text-blue-600 transition-colors">
                FAQ
              </a>
              <Link
                to={portalTarget}
                className="border border-slate-300 rounded-xl px-4 py-2 text-xs font-bold text-slate-700 hover:bg-slate-100 hover:text-slate-900 transition shadow-xs"
              >
                {user ? 'Back to Portal Dashboard' : 'Portal Login'}
              </Link>
              <Link
                to={portalTarget}
                className="bg-gradient-to-r from-blue-600 to-indigo-600 rounded-xl px-5 py-2.5 text-xs font-bold text-white hover:from-blue-700 hover:to-indigo-700 shadow-md shadow-blue-500/20 hover:shadow-lg transition-all inline-flex items-center gap-1.5"
              >
                <span>Explore Platform</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((prev) => !prev)}
              className="rounded-xl p-2 md:hidden text-slate-700 hover:bg-slate-100"
              aria-label="Toggle navigation menu"
            >
              {mobileMenuOpen ? <X className="h-6 w-6" /> : <Menu className="h-6 w-6" />}
            </button>
          </div>

          {mobileMenuOpen && (
            <div className="pb-4 md:hidden flex flex-col space-y-3">
              <a
                href="#features"
                onClick={() => setMobileMenuOpen(false)}
                className="text-slate-700 font-semibold py-2 hover:text-blue-600"
              >
                Features
              </a>
              <a
                href="#how-it-works"
                onClick={() => setMobileMenuOpen(false)}
                className="text-slate-700 font-semibold py-2 hover:text-blue-600"
              >
                Workflow
              </a>
              <a
                href="#pricing"
                onClick={() => setMobileMenuOpen(false)}
                className="text-slate-700 font-semibold py-2 hover:text-blue-600"
              >
                Security
              </a>
              <a
                href="#faq"
                onClick={() => setMobileMenuOpen(false)}
                className="text-slate-700 font-semibold py-2 hover:text-blue-600"
              >
                FAQ
              </a>
              <Link
                to={portalTarget}
                className="bg-blue-600 rounded-xl px-6 py-3 text-center text-white font-bold"
              >
                {user ? 'Open Portal Dashboard' : 'Portal Login'}
              </Link>
            </div>
          )}
        </div>
      </nav>

      {/* Hero Carousel Section (Auto-Sliding Panoramic Banners) */}
      <HeroCarousel />

      {/* Key Metric Indicators Strip */}
      <section className="bg-slate-50/60 border-b border-slate-200/80 px-4 py-8 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 text-center divide-y sm:divide-y-0 sm:divide-x divide-slate-200/80">
            <div className="pt-3 sm:pt-0 flex flex-col items-center justify-center">
              <div className="mb-2.5 flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 border border-blue-200 text-blue-600 shadow-xs">
                <RepositoryIcon className="h-6 w-6" />
              </div>
              <div className="text-slate-900 text-3xl sm:text-4xl font-black tracking-tight">300+</div>
              <div className="text-slate-600 text-xs sm:text-sm font-bold tracking-wider uppercase mt-1">
                Instruments Tracked
              </div>
            </div>
            <div className="pt-3 sm:pt-0 sm:px-4 flex flex-col items-center justify-center">
              <div className="mb-2.5 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 border border-emerald-200 text-emerald-600 shadow-xs">
                <OcrIcon className="h-6 w-6" />
              </div>
              <div className="text-slate-900 text-3xl sm:text-4xl font-black tracking-tight">16-Field</div>
              <div className="text-slate-600 text-xs sm:text-sm font-bold tracking-wider uppercase mt-1">
                OCR Scrutiny Engine
              </div>
            </div>
            <div className="pt-3 sm:pt-0 sm:px-4 flex flex-col items-center justify-center">
              <div className="mb-2.5 flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-50 border border-purple-200 text-purple-600 shadow-xs">
                <AuditIcon className="h-6 w-6" />
              </div>
              <div className="text-slate-900 text-3xl sm:text-4xl font-black tracking-tight">SHA-256</div>
              <div className="text-slate-600 text-xs sm:text-sm font-bold tracking-wider uppercase mt-1">
                Tamper-Proof Audit
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section with Colorful DigiLocker Style Cards */}
      <section id="features" className="relative bg-white px-4 py-20 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <div className="mx-auto mb-16 max-w-3xl text-center">
            <span className="text-xs font-bold uppercase tracking-wider text-blue-700 bg-blue-50 px-3 py-1 rounded-full border border-blue-100">
              Government-Grade Architecture
            </span>
            <h2 className="text-slate-900 mb-4 text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight mt-3">
              From Fragmented Records to Unified Oversight
            </h2>
            <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
              Manual tracking and fragmented records make it difficult to identify expiring
              instruments, follow up on missing documents, and monitor pending approvals.
              FDRPravah provides a centralized view of FDR records, supporting documents,
              verification outcomes, deadlines, and administrative actions.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-8 md:grid-cols-2 lg:grid-cols-3">
            {featuresContent.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.title}
                  className={`group relative rounded-2xl border border-slate-200/90 bg-white p-8 shadow-sm hover:shadow-xl transition-all duration-300 ${feature.cardBorder}`}
                >
                  <div className="flex items-center justify-between mb-6">
                    <div className={`flex h-14 w-14 items-center justify-center rounded-2xl border ${feature.iconBg} shadow-xs group-hover:scale-110 group-hover:shadow-md transition-all duration-300`}>
                      <Icon className="h-7 w-7" />
                    </div>
                    <span className={`text-[11px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-full border ${feature.badgeColor}`}>
                      {feature.badge}
                    </span>
                  </div>
                  <h3 className="text-slate-900 mb-3 text-xl font-bold tracking-tight group-hover:text-blue-600 transition-colors">
                    {feature.title}
                  </h3>
                  <p className="text-slate-600 text-sm leading-relaxed">{feature.description}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* DigiLocker 4-Step Process matching media_1793365668144_b9b53544.png */}
      <DigiLockerWorkflow />

      {/* Stakeholder Perspectives & System Objectives Carousel */}
      <StakeholderCarousel />

      {/* Security & Access (Pricing) Section */}
      <section
        id="pricing"
        className="border-mono-lighter bg-neutral-100 relative border-t-2 px-4 py-20 sm:px-6 lg:px-8"
      >
        <div className="mx-auto max-w-7xl">
          <div className="mx-auto mb-16 max-w-3xl text-center">
            <h2 className="text-mono-black mb-4 text-4xl font-bold sm:text-5xl">
              Security, Traceability, and Controlled Access
            </h2>
            <p className="text-mono-dark text-xl">
              FDRPravah is designed around role-based permissions, secure document handling,
              controlled approval workflows, and auditable administrative actions.
            </p>
          </div>

          <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 md:grid-cols-3">
            {pricingPlans.map((plan) =>
              plan.featured ? (
                <div
                  key={plan.name}
                  className="border-blue-600 rounded-2xl border-2 p-1.5 shadow-2xl bg-white"
                >
                  <div className="bg-slate-900 rounded-xl p-8 h-full flex flex-col justify-between">
                    <div>
                      <div className="text-white mb-4 inline-block rounded-full bg-blue-600 px-3 py-1 text-xs font-bold uppercase tracking-wider">
                        {plan.badge}
                      </div>
                      <h3 className="mb-2 text-2xl font-bold text-white">{plan.name}</h3>
                      <div className="mb-6">
                        <span className="text-4xl font-extrabold text-white">{plan.price}</span>
                        <span className="text-slate-400 font-medium ml-1.5">{plan.period}</span>
                      </div>
                      <p className="text-slate-300 text-sm mb-6 leading-relaxed">{plan.description}</p>
                      <ul className="mb-8 space-y-3.5">
                        {plan.features.map((feat) => (
                          <li key={feat} className="flex items-start">
                            <div className="mr-3 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-400/20 text-emerald-400 mt-0.5">
                              <Check className="h-3 w-3 stroke-[3]" />
                            </div>
                            <span className="text-slate-200 text-sm">{feat}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <Link
                      to={portalTarget}
                      className="text-slate-900 block w-full rounded-xl bg-white px-6 py-3.5 text-center font-bold hover:bg-slate-100 transition shadow-md"
                    >
                      {plan.ctaText}
                    </Link>
                  </div>
                </div>
              ) : (
                <div
                  key={plan.name}
                  className="border-slate-200 rounded-2xl border bg-white p-8 flex flex-col justify-between shadow-sm hover:shadow-md transition-shadow"
                >
                  <div>
                    <h3 className="text-slate-900 mb-2 text-2xl font-bold">{plan.name}</h3>
                    <div className="mb-6">
                      <span className="text-slate-900 text-4xl font-extrabold">{plan.price}</span>
                      <span className="text-slate-500 font-medium ml-1.5">{plan.period}</span>
                    </div>
                    <p className="text-slate-600 text-sm mb-6 leading-relaxed">{plan.description}</p>
                    <ul className="mb-8 space-y-3.5">
                      {plan.features.map((feat) => (
                        <li key={feat} className="flex items-start">
                          <div className="mr-3 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 mt-0.5">
                            <Check className="h-3 w-3 stroke-[3]" />
                          </div>
                          <span className="text-slate-700 text-sm">{feat}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <Link
                    to={portalTarget}
                    className="border-2 border-slate-900 text-slate-900 block w-full rounded-xl bg-white px-6 py-3.5 text-center font-bold hover:bg-slate-900 hover:text-white transition"
                  >
                    {plan.ctaText}
                  </Link>
                </div>
              )
            )}
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section id="faq" className="relative bg-white px-4 py-20 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-4xl">
          <div className="mb-16 text-center">
            <h2 className="text-mono-black mb-4 text-4xl font-bold sm:text-5xl">
              Frequently Asked Questions
            </h2>
            <p className="text-mono-dark text-xl">
              Everything you need to know about FDRPravah and deposit management
            </p>
          </div>

          <div className="space-y-4">
            {faqItems.map((item, idx) => {
              const isOpen = openFaqIndex === idx;
              return (
                <div key={item.question} className="border-mono-lighter rounded-lg border">
                  <button
                    type="button"
                    onClick={() => setOpenFaqIndex(isOpen ? null : idx)}
                    className="flex w-full items-center justify-between px-6 py-5 text-left"
                  >
                    <span className="text-mono-black pr-8 font-semibold">{item.question}</span>
                    <ChevronDown
                      className={`text-mono-gray h-5 w-5 shrink-0 transition-transform ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </button>
                  {isOpen && (
                    <div className="text-mono-dark px-6 pb-5 leading-relaxed text-sm">
                      {item.answer}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Contact Section */}
      <section id="contact" className="bg-neutral-100 px-4 py-20 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <div className="grid grid-cols-1 items-start gap-12 lg:grid-cols-2">
            <div>
              <h2 className="text-mono-black mb-6 text-4xl font-bold sm:text-5xl">
                Bring Every FDR into Clearer View
              </h2>
              <p className="text-mono-dark mb-8 text-xl leading-relaxed">
                Explore a unified approach to document review, verification tracking, maturity
                monitoring, renewals, and accountable approval workflows.
              </p>

              <ul className="mb-8 space-y-3.5">
                {[
                  'Centralized FDR and security deposit tracking',
                  'Document intelligence with OCR field extraction',
                  'Simulated bank API verification workflow',
                  'Auditable scrutiny and multi-stage approvals',
                ].map((benefit) => (
                  <li key={benefit} className="flex items-center">
                    <div className="mr-3.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 shadow-xs">
                      <Check className="h-3.5 w-3.5 stroke-[3]" />
                    </div>
                    <span className="text-slate-700 font-medium text-sm sm:text-base">{benefit}</span>
                  </li>
                ))}
              </ul>

              <div className="border-slate-200 border-t pt-8">
                <p className="text-slate-500 mb-2 text-sm font-medium">Questions? Reach out to our technical desk:</p>
                <a
                  href="mailto:contact@fdrpravah.gov.in"
                  className="text-blue-600 hover:text-blue-700 font-bold transition-colors"
                >
                  contact@fdrpravah.gov.in
                </a>
              </div>
            </div>

            <div className="border border-slate-200/90 rounded-2xl bg-white p-8 shadow-md">
              {contactSubmitted && (
                <div className="mb-6 rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-800 font-semibold">
                  Thank you for your inquiry. The FDRPravah team has received your submission.
                </div>
              )}
              <form onSubmit={handleContactSubmit} className="space-y-4">
                <div>
                  <label className="text-slate-800 mb-1.5 block text-xs font-bold uppercase tracking-wider">
                    Full Name
                  </label>
                  <input
                    type="text"
                    required
                    className="border-slate-200 w-full rounded-xl border px-4 py-3 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-100 transition-all outline-none"
                    placeholder="Authorized Representative / Officer Name"
                  />
                </div>
                <div>
                  <label className="text-slate-800 mb-1.5 block text-xs font-bold uppercase tracking-wider">
                    Official Email
                  </label>
                  <input
                    type="email"
                    required
                    className="border-slate-200 w-full rounded-xl border px-4 py-3 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-100 transition-all outline-none"
                    placeholder="officer@institution.edu.in"
                  />
                </div>
                <div>
                  <label className="text-slate-800 mb-1.5 block text-xs font-bold uppercase tracking-wider">
                    Institution / Bureau
                  </label>
                  <input
                    type="text"
                    className="border-slate-200 w-full rounded-xl border px-4 py-3 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-100 transition-all outline-none"
                    placeholder="Institution Name or AICTE Bureau Division"
                  />
                </div>
                <div>
                  <label className="text-slate-800 mb-1.5 block text-xs font-bold uppercase tracking-wider">
                    Inquiry / Subject
                  </label>
                  <textarea
                    rows={4}
                    className="border-slate-200 w-full resize-none rounded-xl border px-4 py-3 text-sm focus:border-blue-500 focus:ring-2 focus:ring-blue-100 transition-all outline-none"
                    placeholder="Enter query regarding FDR tracking, scrutiny workflow, or system access..."
                  />
                </div>
                <button
                  type="submit"
                  className="bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 w-full rounded-xl px-6 py-3.5 font-bold text-white shadow-md hover:shadow-lg transition-all"
                >
                  Explore FDRPravah
                </button>
              </form>
            </div>
          </div>
        </div>
      </section>

      {/* Multiple Ways to Access AICTE FDR Services Section (Immediately above the Footer) */}
      <AccessSection />

      {/* Official Government of India / DigiLocker Footer matching media_1793365701228_7906201e.png */}
      <DigiLockerFooter />
    </div>
  );
};

