import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Star, ChevronLeft, ChevronRight } from 'lucide-react';

interface StakeholderTestimonial {
  quote: string;
  author: string;
  role: string;
  initials: string;
  rating: number;
}

const testimonialsData: StakeholderTestimonial[] = [
  {
    quote:
      'A centralized digital repository replaces fragmented manual paperwork, providing instant traceability of security deposits across all participating institutions.',
    author: 'Scrutiny Officer',
    role: 'AICTE Regulation Bureau',
    initials: 'SO',
    rating: 5,
  },
  {
    quote:
      'Automated OCR extraction and side-by-side field validation accelerate initial scrutiny while flagging document discrepancies for authorized human review.',
    author: 'Verification Desk',
    role: 'Bank Integration Liaison',
    initials: 'VD',
    rating: 5,
  },
  {
    quote:
      'Proactive monitoring of approaching maturity dates and overdue renewals ensures institutions maintain required security deposits without compliance gaps.',
    author: 'Institutional Representative',
    role: 'Compliance & Finance Cell',
    initials: 'IR',
    rating: 5,
  },
  {
    quote:
      'Controlled multi-stage approval workflows ensure that deposit release and refund requests are scrutinized thoroughly with an auditable decision history.',
    author: 'Regulation Bureau Official',
    role: 'Approving Authority',
    initials: 'RB',
    rating: 5,
  },
  {
    quote:
      'Role-based permissions separate operational actions across institutions, scrutiny officers, and administrators, maintaining strict procedural security.',
    author: 'Administrative Authority',
    role: 'System Administration',
    initials: 'AA',
    rating: 5,
  },
  {
    quote:
      'Simulated bank API integration demonstrates structured validation workflows, providing clear technical proof of concept for financial instrument verification.',
    author: 'Technical Reviewer',
    role: 'Audit & Systems Oversight',
    initials: 'TR',
    rating: 5,
  },
];

export const StakeholderCarousel: React.FC = () => {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [visibleCount, setVisibleCount] = useState(3);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);

  const touchStartXRef = useRef<number | null>(null);
  const touchCurrentXRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);

  // Responsive visible count calculation
  useEffect(() => {
    const updateVisibleCount = () => {
      const width = window.innerWidth;
      if (width < 768) {
        setVisibleCount(1);
      } else if (width < 1024) {
        setVisibleCount(2);
      } else {
        setVisibleCount(3);
      }
    };

    updateVisibleCount();
    window.addEventListener('resize', updateVisibleCount);
    return () => window.removeEventListener('resize', updateVisibleCount);
  }, []);

  // Accessibility reduced motion check
  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    setPrefersReducedMotion(mediaQuery.matches);
    const handleChange = (e: MediaQueryListEvent) => setPrefersReducedMotion(e.matches);
    mediaQuery.addEventListener('change', handleChange);
    return () => mediaQuery.removeEventListener('change', handleChange);
  }, []);

  const totalCards = testimonialsData.length;
  const maxIndex = Math.max(0, totalCards - visibleCount);

  // Ensure currentIndex stays within bounds when resizing
  useEffect(() => {
    if (currentIndex > maxIndex) {
      setCurrentIndex(maxIndex);
    }
  }, [maxIndex, currentIndex]);

  const goToSlide = useCallback(
    (index: number) => {
      if (index < 0) {
        setCurrentIndex(maxIndex);
      } else if (index > maxIndex) {
        setCurrentIndex(0);
      } else {
        setCurrentIndex(index);
      }
    },
    [maxIndex]
  );

  const nextSlide = useCallback(() => {
    goToSlide(currentIndex >= maxIndex ? 0 : currentIndex + 1);
  }, [currentIndex, maxIndex, goToSlide]);

  const prevSlide = useCallback(() => {
    goToSlide(currentIndex <= 0 ? maxIndex : currentIndex - 1);
  }, [currentIndex, maxIndex, goToSlide]);

  // Autoplay (3 seconds)
  useEffect(() => {
    if (isPaused || prefersReducedMotion) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }

    timerRef.current = window.setInterval(() => {
      nextSlide();
    }, 3000);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [currentIndex, isPaused, prefersReducedMotion, nextSlide]);

  // Touch handlers
  const handleTouchStart = (e: React.TouchEvent) => {
    touchStartXRef.current = e.touches[0].clientX;
    touchCurrentXRef.current = e.touches[0].clientX;
  };

  const handleTouchMove = (e: React.TouchEvent) => {
    touchCurrentXRef.current = e.touches[0].clientX;
  };

  const handleTouchEnd = () => {
    if (touchStartXRef.current === null || touchCurrentXRef.current === null) return;
    const diff = touchStartXRef.current - touchCurrentXRef.current;
    const minDistance = 45;

    if (diff > minDistance) {
      nextSlide();
    } else if (diff < -minDistance) {
      prevSlide();
    }

    touchStartXRef.current = null;
    touchCurrentXRef.current = null;
  };

  // Step percentage per index
  const stepPercentage = 100 / visibleCount;

  return (
    <section
      aria-labelledby="stakeholder-carousel-heading"
      className="relative bg-white px-4 py-20 sm:px-6 lg:px-8 overflow-hidden"
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
      onFocus={() => setIsPaused(true)}
      onBlur={() => setIsPaused(false)}
    >
      <div className="mx-auto max-w-7xl">
        {/* Section Header with Navigation Controls */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between mb-12 gap-6">
          <div className="max-w-2xl">
            <h2
              id="stakeholder-carousel-heading"
              className="text-mono-black mb-3 text-3xl sm:text-4xl font-bold tracking-tight"
            >
              Stakeholder Perspectives & System Objectives
            </h2>
            <p className="text-mono-dark text-lg sm:text-xl">
              Addressing core security deposit compliance and regulatory scrutiny challenges for AICTE and institutions.
            </p>
          </div>

          {/* Desktop Arrow Controls */}
          <div className="hidden sm:flex items-center gap-3">
            <button
              type="button"
              onClick={prevSlide}
              aria-label="Previous Stakeholder Card"
              className="flex h-11 w-11 items-center justify-center rounded-full border border-slate-300 bg-white text-slate-800 shadow-sm hover:bg-slate-900 hover:text-white hover:border-slate-900 transition-colors focus:outline-none focus:ring-2 focus:ring-slate-900"
            >
              <ChevronLeft className="h-5 w-5" />
            </button>
            <button
              type="button"
              onClick={nextSlide}
              aria-label="Next Stakeholder Card"
              className="flex h-11 w-11 items-center justify-center rounded-full border border-slate-300 bg-white text-slate-800 shadow-sm hover:bg-slate-900 hover:text-white hover:border-slate-900 transition-colors focus:outline-none focus:ring-2 focus:ring-slate-900"
            >
              <ChevronRight className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Carousel Viewport & Sliding Track */}
        <div
          className="relative w-full overflow-hidden"
          onTouchStart={handleTouchStart}
          onTouchMove={handleTouchMove}
          onTouchEnd={handleTouchEnd}
        >
          <div
            className={`flex -mx-3.5 ${
              prefersReducedMotion
                ? ''
                : 'transition-transform duration-600 ease-[cubic-bezier(0.25,1,0.5,1)]'
            }`}
            style={{
              transform: `translateX(-${currentIndex * stepPercentage}%)`,
            }}
          >
            {testimonialsData.map((t, idx) => (
              <div
                key={t.author}
                className="w-full md:w-1/2 lg:w-1/3 flex-shrink-0 px-3.5"
                aria-hidden={idx < currentIndex || idx >= currentIndex + visibleCount}
              >
                <div className={`rounded-2xl border-l-4 p-8 shadow-sm h-full flex flex-col justify-between hover:shadow-md transition-shadow bg-slate-50/90 border border-slate-200/90 ${
                  idx % 4 === 0
                    ? 'border-l-blue-600'
                    : idx % 4 === 1
                    ? 'border-l-emerald-600'
                    : idx % 4 === 2
                    ? 'border-l-purple-600'
                    : 'border-l-amber-500'
                }`}>
                  <div>
                    {/* Star Rating */}
                    <div className="mb-4 flex gap-1">
                      {Array.from({ length: t.rating }).map((_, starIdx) => (
                        <Star
                          key={starIdx}
                          className="h-4 w-4 fill-amber-400 text-amber-400"
                        />
                      ))}
                    </div>

                    {/* Quote */}
                    <p className="text-slate-700 mb-6 leading-relaxed text-sm sm:text-base italic">
                      &ldquo;{t.quote}&rdquo;
                    </p>
                  </div>

                  {/* Stakeholder Identity */}
                  <div className="flex items-center pt-4 border-t border-slate-200/80 mt-auto">
                    <div className={`mr-4 flex h-12 w-12 shrink-0 items-center justify-center rounded-full font-bold text-white text-sm shadow-sm ${
                      idx % 4 === 0
                        ? 'bg-gradient-to-tr from-blue-600 to-indigo-600'
                        : idx % 4 === 1
                        ? 'bg-gradient-to-tr from-emerald-600 to-teal-600'
                        : idx % 4 === 2
                        ? 'bg-gradient-to-tr from-purple-600 to-indigo-600'
                        : 'bg-gradient-to-tr from-amber-500 to-orange-600'
                    }`}>
                      {t.initials}
                    </div>
                    <div>
                      <div className="text-slate-950 font-bold text-sm sm:text-base">
                        {t.author}
                      </div>
                      <div className="text-slate-500 text-xs sm:text-sm font-medium">{t.role}</div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Mobile Arrow Controls & Pagination Dots */}
        <div className="mt-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          {/* Pagination Indicators / Dots */}
          <div className="flex items-center gap-2 mx-auto sm:mx-0">
            {Array.from({ length: maxIndex + 1 }).map((_, idx) => {
              const isActive = idx === currentIndex;
              return (
                <button
                  key={idx}
                  type="button"
                  onClick={() => goToSlide(idx)}
                  aria-label={`Go to stakeholder group ${idx + 1}`}
                  className={`h-2.5 rounded-full transition-all duration-300 focus:outline-none focus:ring-2 focus:ring-slate-900 ${
                    isActive
                      ? 'w-8 bg-mono-black shadow-sm'
                      : 'w-2.5 bg-neutral-300 hover:bg-neutral-500'
                  }`}
                />
              );
            })}
          </div>

          {/* Mobile Arrows */}
          <div className="flex sm:hidden items-center gap-3">
            <button
              type="button"
              onClick={prevSlide}
              aria-label="Previous Stakeholder Card"
              className="flex h-10 w-10 items-center justify-center rounded-full border border-slate-300 bg-white text-slate-800 shadow-sm hover:bg-slate-900 hover:text-white transition-colors"
            >
              <ChevronLeft className="h-5 w-5" />
            </button>
            <button
              type="button"
              onClick={nextSlide}
              aria-label="Next Stakeholder Card"
              className="flex h-10 w-10 items-center justify-center rounded-full border border-slate-300 bg-white text-slate-800 shadow-sm hover:bg-slate-900 hover:text-white transition-colors"
            >
              <ChevronRight className="h-5 w-5" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
};

