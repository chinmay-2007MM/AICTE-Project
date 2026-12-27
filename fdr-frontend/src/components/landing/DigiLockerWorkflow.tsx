import React from 'react';
import {
  RegisterUserIcon,
  FingerprintVerifyIcon,
  FetchDocumentIcon,
  ShareDocumentIcon,
} from './DigiLockerAssets';

const steps = [
  {
    number: 1,
    title: 'Register yourself',
    icon: RegisterUserIcon,
  },
  {
    number: 2,
    title: 'Verify yourself',
    icon: FingerprintVerifyIcon,
  },
  {
    number: 3,
    title: 'Fetch your documents',
    icon: FetchDocumentIcon,
  },
  {
    number: 4,
    title: 'Share your documents',
    icon: ShareDocumentIcon,
  },
];

export const DigiLockerWorkflow: React.FC = () => {
  return (
    <section
      id="how-it-works"
      aria-labelledby="workflow-heading"
      className="relative bg-[#f0f2fd] py-20 px-4 sm:px-6 lg:px-8 border-y border-slate-200/70"
    >
      <div className="mx-auto max-w-7xl">
        {/* Section Header */}
        <div className="mx-auto mb-16 max-w-3xl text-center">
          <span className="text-xs font-bold uppercase tracking-wider text-blue-700 bg-blue-100/70 px-3 py-1 rounded-full">
            Simple 4-Step Process
          </span>
          <h2
            id="workflow-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-slate-900 mt-3 mb-4"
          >
            One Clear Workflow. Complete Lifecycle Visibility.
          </h2>
          <p className="text-slate-600 text-base sm:text-lg max-w-2xl mx-auto leading-relaxed">
            From initial institutional submission through verification, automated OCR scrutiny, and authorized financial release.
          </p>
        </div>

        {/* Complete Horizontal Workflow Matching media_1793365668144_b9b53544.png */}
        <div className="w-full overflow-x-auto pb-4 pt-2">
          <div className="min-w-[680px] max-w-4xl mx-auto flex flex-row items-start justify-between px-4 sm:px-8">
            {steps.map((step, idx) => {
              const Icon = step.icon;
              return (
                <React.Fragment key={step.number}>
                  {/* Step Item with Circle + Label */}
                  <div className="flex flex-col items-center text-center w-36 sm:w-44 shrink-0 group">
                    {/* Circular White Badge */}
                    <div className="relative mb-5 flex h-24 w-24 sm:h-28 sm:w-28 items-center justify-center rounded-full bg-white shadow-sm border border-slate-200/80 group-hover:scale-105 group-hover:shadow-md transition-all duration-300">
                      <div className="flex items-center justify-center">
                        <Icon className="w-10 h-10 sm:w-12 sm:h-12" />
                      </div>
                    </div>

                    {/* Step Title matching DigiLocker screenshot */}
                    <h3 className="text-sm sm:text-base font-semibold text-slate-800 tracking-tight">
                      {step.title}
                    </h3>
                  </div>

                  {/* Clean Horizontal Black Arrow between steps */}
                  {idx < steps.length - 1 && (
                    <div className="flex items-center justify-center mt-9 sm:mt-11 shrink-0 text-slate-900 px-2 sm:px-4">
                      <svg
                        className="w-7 h-7 sm:w-9 sm:h-9 stroke-current"
                        viewBox="0 0 24 24"
                        fill="none"
                        strokeWidth="2.6"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <line x1="3" y1="12" x2="21" y2="12" />
                        <polyline points="14 5 21 12 14 19" />
                      </svg>
                    </div>
                  )}
                </React.Fragment>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
};

