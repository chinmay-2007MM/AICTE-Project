import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowUp } from 'lucide-react';
import {
  EmblemOfIndia,
  DigitalIndiaLogo,
  IsoBadge,
  SocialIcons,
  GooglePlayBadge,
  AppStoreBadge,
  GovAppStoreBadge,
} from './DigiLockerAssets';

export const DigiLockerFooter: React.FC = () => {
  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <footer className="relative bg-[#0c1e33] text-white pt-14 pb-10 px-4 sm:px-6 lg:px-8 border-t border-slate-800 font-sans">
      <div className="mx-auto max-w-7xl">
        {/* Main Footer Content Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12 gap-10 lg:gap-8 pb-12 border-b border-slate-700/60">
          {/* Left Column: Emblem + Logo + ISO + Socials */}
          <div className="lg:col-span-4 flex flex-col space-y-5">
            {/* Header: State Emblem of India + DigiLocker / FDRPravah Logo */}
            <div className="flex items-center gap-3.5">
              <EmblemOfIndia size={42} className="text-white/90 shrink-0" />
              <div className="h-9 w-px bg-slate-600/70" />
              <div className="flex flex-col">
                <div className="flex items-center gap-2">
                  <div className="w-6 h-6 rounded-md bg-blue-500 flex items-center justify-center text-white">
                    <svg className="w-4 h-4 fill-current" viewBox="0 0 24 24">
                      <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM14 13v4h-4v-4H7l5-5 5 5h-3z" />
                    </svg>
                  </div>
                  <span className="text-xl font-bold tracking-tight text-white">FDR<span className="text-sky-400">Pravah</span></span>
                </div>
                <span className="text-[10px] text-slate-300 font-medium tracking-tight">
                  Centralized Security Deposit &amp; FDR Management Portal
                </span>
              </div>
            </div>

            {/* Description Paragraph matching screenshot */}
            <p className="text-xs text-slate-300 leading-relaxed max-w-sm">
              FDRPravah aims at &apos;Digital Empowerment&apos; by providing access to authentic digital documents and transparent security deposit records to technical institutions and statutory bureaus.
            </p>

            {/* ISO Certification Badges matching screenshot */}
            <div className="flex items-center gap-3 pt-1">
              <IsoBadge code="27001" year="2022" />
              <IsoBadge code="27034" />
            </div>

            {/* FOLLOW US Section */}
            <div className="pt-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-300 block mb-2.5">
                FOLLOW US
              </span>
              <SocialIcons />
            </div>
          </div>

          {/* Middle Column 1: Platform Links */}
          <div className="lg:col-span-2 sm:col-span-1">
            <ul className="space-y-2.5 text-xs text-slate-300">
              <li>
                <a href="#hero" className="hover:text-white hover:underline transition">Home</a>
              </li>
              <li>
                <a href="#features" className="hover:text-white hover:underline transition">About Us</a>
              </li>
              <li>
                <a href="#faq" className="hover:text-white hover:underline transition">FAQ</a>
              </li>
              <li>
                <Link to="/dashboard" className="hover:text-white hover:underline transition">Statistics</Link>
              </li>
              <li>
                <a href="http://localhost:8000/docs" target="_blank" rel="noopener noreferrer" className="hover:text-white hover:underline transition">Resources</a>
              </li>
              <li>
                <Link to="/policies" className="hover:text-white hover:underline transition">Circulars</Link>
              </li>
              <li>
                <Link to="/login" className="hover:text-white hover:underline transition">Explore Portal</Link>
              </li>
            </ul>
          </div>

          {/* Middle Column 2: Governance & Partners */}
          <div className="lg:col-span-2 sm:col-span-1">
            <ul className="space-y-2.5 text-xs text-slate-300">
              <li>
                <a href="mailto:contact@fdrpravah.gov.in" className="hover:text-white hover:underline transition inline-flex items-center gap-1">
                  Support/Feedback <span className="text-[10px]">↗</span>
                </a>
              </li>
              <li>
                <a href="#faq" className="hover:text-white hover:underline transition">Terms &amp; Condition Of Use</a>
              </li>
              <li>
                <a href="#how-it-works" className="hover:text-white hover:underline transition">Informational Videos</a>
              </li>
              <li>
                <a href="#features" className="hover:text-white hover:underline transition">Credits</a>
              </li>
              <li>
                <a href="#access" className="hover:text-white hover:underline transition">Partners</a>
              </li>
              <li>
                <a href="#pricing" className="hover:text-white hover:underline transition">Global Engagements</a>
              </li>
              <li>
                <Link to="/login" className="hover:text-white hover:underline transition inline-flex items-center gap-1">
                  MeriPehchaan <span className="text-[10px]">↗</span>
                </Link>
              </li>
              <li>
                <a href="#faq" className="hover:text-white hover:underline transition">Partner FAQ</a>
              </li>
            </ul>
          </div>

          {/* Right Column: Digital India Branding & App Downloads */}
          <div className="lg:col-span-4 flex flex-col space-y-4">
            {/* Powered by Digital India Logo */}
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-400">Powered by</span>
              <DigitalIndiaLogo />
            </div>

            {/* Ministry & Agency Designation */}
            <div className="text-xs text-slate-300 leading-snug space-y-0.5">
              <p className="font-semibold text-white">National e-Governance Division (NeGD)</p>
              <p>Digital India Corporation</p>
              <p>Ministry of Electronics &amp; IT (MeitY) &amp; Ministry of Education</p>
              <p className="font-medium text-slate-400">Government of India</p>
            </div>

            {/* DOWNLOAD APP Section matching screenshot */}
            <div className="pt-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-300 block mb-2.5">
                DOWNLOAD APP
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <a
                  href="https://play.google.com/store/apps/details?id=com.digilocker.android"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Google Play"
                >
                  <GooglePlayBadge className="scale-90 origin-left" />
                </a>
                <a
                  href="https://apps.apple.com/in/app/digilocker/id1320618078"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="App Store"
                >
                  <AppStoreBadge className="scale-90 origin-left" />
                </a>
                <a
                  href="https://apps.gov.in"
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label="Gov.in App Store"
                >
                  <GovAppStoreBadge className="scale-90 origin-left" />
                </a>
              </div>
            </div>

            {/* Last Updated Timestamp */}
            <div className="pt-1 text-[11px] text-slate-400">
              Last Updated: <span className="text-slate-300 font-medium">Oct 30, 2026</span>
            </div>
          </div>
        </div>

        {/* Bottom Strip: Copyright & Policies */}
        <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-400">
          <p className="text-center sm:text-left">
            Copyright &copy; 2026, Website maintained by National e-Governance Division (NeGD) &amp; All India Council for Technical Education (AICTE) ↗
          </p>
          <div className="flex items-center gap-6">
            <a href="#faq" className="hover:text-white hover:underline transition">Portal Policy</a>
            <a href="#contact" className="hover:text-white hover:underline transition">Contact Us</a>
          </div>
        </div>
      </div>

      {/* Floating Purple Back-to-Top Button matching screenshot on left */}
      <button
        type="button"
        onClick={scrollToTop}
        aria-label="Scroll to top of page"
        className="fixed bottom-6 left-6 z-40 flex h-11 w-11 items-center justify-center rounded-full bg-[#6366f1] text-white shadow-xl hover:bg-[#4f46e5] hover:scale-110 active:scale-95 transition-all focus:outline-none focus:ring-2 focus:ring-white"
      >
        <ArrowUp className="h-5 w-5 stroke-[2.5]" />
      </button>
    </footer>
  );
};

