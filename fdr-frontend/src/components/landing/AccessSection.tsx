import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { QrCode } from '../ui/QrCode';
import {
  GooglePlayBadge,
  AppStoreBadge,
  PartnershipHandshakeIllustration,
} from './DigiLockerAssets';

export const AccessSection: React.FC = () => {
  const [portalUrl, setPortalUrl] = useState('http://localhost:5173/login');

  useEffect(() => {
    if (typeof window !== 'undefined' && window.location) {
      setPortalUrl(`${window.location.origin}/login`);
    }
  }, []);

  return (
    <section
      id="access"
      aria-labelledby="access-services-heading"
      className="relative bg-white py-14 sm:py-20 px-4 sm:px-6 lg:px-8 border-t border-slate-100 overflow-hidden"
    >
      <div className="mx-auto max-w-7xl">
        {/* Two-Column DigiLocker Layout matching media_1793365685346_710c7386.jpg */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          {/* Left Card: Amber Partner Organization Card */}
          <div className="lg:col-span-6">
            <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#f59e0b] via-[#f59e0b] to-[#d97706] p-8 sm:p-10 shadow-lg min-h-[300px] flex flex-col justify-between">
              {/* Subtle pattern background */}
              <div className="absolute -top-12 -left-12 w-48 h-48 rounded-full bg-white/10 pointer-events-none" />
              <div className="absolute -bottom-16 -right-16 w-56 h-56 rounded-full bg-amber-600/20 pointer-events-none" />

              <div className="relative z-10 flex flex-col sm:flex-row items-center justify-between gap-6">
                <div className="max-w-xs text-left">
                  <h3 className="text-2xl sm:text-3xl font-black tracking-tight text-[#0f2c59] leading-tight mb-2">
                    Become an AICTE Partner Organization
                  </h3>
                  <p className="text-xs sm:text-sm font-medium text-[#1e3a8a] leading-relaxed mb-6">
                    Get registered as an AICTE Approved Technical Institution to submit, verify, and manage FDR deposits online!
                  </p>
                  <Link
                    to="/login"
                    className="inline-block rounded-xl bg-white px-7 py-3 text-xs sm:text-sm font-extrabold text-[#0f2c59] hover:bg-slate-50 hover:shadow-md active:scale-95 transition-all uppercase tracking-wider"
                  >
                    Get Registered
                  </Link>
                </div>

                {/* Handshake Illustration matching screenshot */}
                <div className="shrink-0 flex items-center justify-center">
                  <PartnershipHandshakeIllustration className="scale-105" />
                </div>
              </div>
            </div>
          </div>

          {/* Right Section: Download App / QR Code & Smartphone with Purple Disc */}
          <div className="lg:col-span-6 bg-slate-50/70 border border-slate-200/80 rounded-3xl p-6 sm:p-8 shadow-sm">
            <div className="flex flex-col sm:flex-row items-center justify-between gap-6 sm:gap-8">
              {/* QR Code and App Badges Column */}
              <div className="flex flex-col items-center sm:items-start text-center sm:text-left">
                <h3 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 leading-snug mb-3">
                  Download FDRPravah App
                </h3>

                {/* Scannable Functional QR Code */}
                <div className="my-2 p-2.5 bg-white rounded-2xl shadow-sm border border-slate-200 inline-block">
                  <QrCode
                    value={portalUrl}
                    size={132}
                    className="rounded-lg"
                    alt={`Scan QR code to access portal at ${portalUrl}`}
                  />
                </div>

                {/* Official Store Badges matching screenshot */}
                <div className="flex items-center gap-2.5 mt-3">
                  <a
                    href="https://play.google.com/store/apps/details?id=com.digilocker.android"
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label="Get it on Google Play"
                  >
                    <GooglePlayBadge className="scale-95" />
                  </a>
                  <a
                    href="https://apps.apple.com/in/app/digilocker/id1320618078"
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label="Download on the App Store"
                  >
                    <AppStoreBadge className="scale-95" />
                  </a>
                </div>
              </div>

              {/* Smartphone Mockup with Purple Backdrop Circle matching screenshot */}
              <div className="relative shrink-0 flex items-center justify-center pt-2 sm:pt-0">
                {/* Purple Circular Glow/Disc */}
                <div className="absolute w-44 h-44 sm:w-48 sm:h-48 rounded-full bg-[#6366f1] shadow-lg" />

                {/* Tilted Smartphone Mockup */}
                <div className="relative z-10 w-[150px] sm:w-[160px] bg-slate-900 rounded-[32px] p-2.5 shadow-2xl border-2 border-slate-800 transform rotate-[-4deg] hover:rotate-0 transition-transform duration-300">
                  {/* Phone Notch */}
                  <div className="h-3 w-16 bg-slate-950 rounded-full mx-auto mb-2" />

                  {/* Phone Screen */}
                  <div className="bg-white rounded-[22px] p-3 flex flex-col items-center justify-between min-h-[230px] border border-slate-100 text-center">
                    {/* Top Pill */}
                    <div className="w-full flex items-center justify-between pt-1">
                      <span className="text-[8px] font-bold text-slate-700 uppercase">AICTE FDR</span>
                      <span className="text-[8px] font-mono text-emerald-600 font-semibold">LIVE</span>
                    </div>

                    {/* App Logo Emblem */}
                    <div className="my-auto flex flex-col items-center">
                      <div className="w-14 h-14 rounded-2xl bg-gradient-to-tr from-blue-700 to-indigo-600 flex items-center justify-center text-white shadow-md mb-2">
                        {/* Cloud / Document Lock Icon */}
                        <svg className="w-8 h-8 fill-current" viewBox="0 0 24 24">
                          <path d="M19.35 10.04C18.67 6.59 15.64 4 12 4 9.11 4 6.6 5.64 5.35 8.04 2.34 8.36 0 10.91 0 14c0 3.31 2.69 6 6 6h13c2.76 0 5-2.24 5-5 0-2.64-2.05-4.78-4.65-4.96zM14 13v4h-4v-4H7l5-5 5 5h-3z" />
                        </svg>
                      </div>
                      <span className="text-xs font-black tracking-tight text-slate-900 leading-tight">
                        FDRPravah
                      </span>
                      <span className="text-[8.5px] text-slate-500 mt-0.5">AICTE Verified</span>
                    </div>

                    {/* Bottom action pill */}
                    <div className="w-full bg-slate-900 text-white rounded-lg py-1.5 text-[9px] font-bold tracking-wide">
                      Scan &amp; Open
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
