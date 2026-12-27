import React, { useState, useEffect, useRef, useCallback } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

interface Slide {
  id: number;
  title: string;
  image: string;
  alt: string;
}

const slides: Slide[] = [
  {
    id: 1,
    title: 'One Portal. Complete FDR Visibility.',
    image: '/banners/slide1-fdr-visibility.jpg',
    alt: 'One Portal. Complete FDR Visibility. Centralized management of security deposits and FDRs for AICTE approved institutions.',
  },
  {
    id: 2,
    title: 'Intelligent Verification. Transparent Compliance.',
    image: '/banners/slide2-verification-compliance.jpg',
    alt: 'Intelligent Verification. Transparent Compliance. AI-powered OCR and simulated bank verification to ensure accurate and reliable FDR records.',
  },
  {
    id: 3,
    title: 'From Submission to Release. Every Step Tracked.',
    image: '/banners/slide3-submission-release.jpg',
    alt: 'From Submission to Release. Every Step Tracked. A transparent workflow for verification, approvals, renewal and release of FDRs.',
  },
  {
    id: 4,
    title: 'The Right Access. At Every Level.',
    image: '/banners/slide4-right-access.jpg',
    alt: 'The Right Access. At Every Level. A secure, role-based platform connecting institutions, verification officers, approval authorities and auditors.',
  },
];

export const HeroCarousel: React.FC = () => {
  const [currentIndex, setCurrentIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState(false);

  // Touch handling
  const touchStartXRef = useRef<number | null>(null);
  const touchCurrentXRef = useRef<number | null>(null);
  const autoPlayTimerRef = useRef<number | null>(null);

  // Check for reduced motion preference
  useEffect(() => {
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    setPrefersReducedMotion(mediaQuery.matches);
    const handleChange = (e: MediaQueryListEvent) => setPrefersReducedMotion(e.matches);
    mediaQuery.addEventListener('change', handleChange);
    return () => mediaQuery.removeEventListener('change', handleChange);
  }, []);

  const goToSlide = useCallback((index: number) => {
    setCurrentIndex((index + slides.length) % slides.length);
  }, []);

  const nextSlide = useCallback(() => {
    goToSlide(currentIndex + 1);
  }, [currentIndex, goToSlide]);

  const prevSlide = useCallback(() => {
    goToSlide(currentIndex - 1);
  }, [currentIndex, goToSlide]);

  // Autoplay effect (3 seconds interval as requested)
  useEffect(() => {
    if (isPaused || prefersReducedMotion) {
      if (autoPlayTimerRef.current) clearInterval(autoPlayTimerRef.current);
      return;
    }

    autoPlayTimerRef.current = window.setInterval(() => {
      nextSlide();
    }, 3000);

    return () => {
      if (autoPlayTimerRef.current) clearInterval(autoPlayTimerRef.current);
    };
  }, [currentIndex, isPaused, prefersReducedMotion, nextSlide]);

  // Touch Swipe Handlers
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
    const minSwipeDistance = 45;

    if (diff > minSwipeDistance) {
      nextSlide();
    } else if (diff < -minSwipeDistance) {
      prevSlide();
    }

    touchStartXRef.current = null;
    touchCurrentXRef.current = null;
  };

  return (
    <section
      aria-label="Portal Highlights Carousel"
      className="relative w-full pt-16 bg-neutral-100 overflow-hidden"
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
      onFocus={() => setIsPaused(true)}
      onBlur={() => setIsPaused(false)}
    >
      {/* Carousel Outer Container */}
      <div className="w-full max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 py-2 sm:py-4">
        <div
          className="relative w-full overflow-hidden sm:rounded-2xl shadow-sm border-y sm:border border-slate-200/90 bg-slate-900 group"
          onTouchStart={handleTouchStart}
          onTouchMove={handleTouchMove}
          onTouchEnd={handleTouchEnd}
        >
          {/* Panoramic Aspect Ratio Wrapper: 16:5 on Desktop, responsive height on smaller screens */}
          <div className="relative w-full aspect-[16/7] sm:aspect-[16/5.8] md:aspect-[16/5.4] lg:aspect-[16/5] min-h-[190px] sm:min-h-[260px] md:min-h-[320px] lg:min-h-[380px]">
            {/* Sliding Track */}
            <div
              className={`flex h-full w-full ${
                prefersReducedMotion
                  ? ''
                  : 'transition-transform duration-600 ease-[cubic-bezier(0.25,1,0.5,1)]'
              }`}
              style={{
                transform: `translateX(-${currentIndex * 100}%)`,
              }}
            >
              {slides.map((slide, idx) => (
                <div
                  key={slide.id}
                  className="w-full h-full flex-shrink-0 relative overflow-hidden bg-slate-100"
                  aria-hidden={idx !== currentIndex}
                >
                  <img
                    src={slide.image}
                    alt={slide.alt}
                    loading={idx === 0 ? 'eager' : 'lazy'}
                    // @ts-expect-error fetchpriority standard attribute in modern browsers
                    fetchpriority={idx === 0 ? 'high' : 'auto'}
                    className="w-full h-full object-cover object-center select-none"
                    draggable={false}
                  />
                </div>
              ))}
            </div>

            {/* Previous Navigation Button */}
            <button
              type="button"
              onClick={prevSlide}
              aria-label="Previous Slide"
              className="absolute left-3 sm:left-5 top-1/2 -translate-y-1/2 z-20 flex h-9 w-9 sm:h-11 sm:w-11 items-center justify-center rounded-full bg-white/85 text-slate-800 backdrop-blur-md shadow-md hover:bg-white hover:text-black hover:scale-105 active:scale-95 transition-all focus:outline-none focus:ring-2 focus:ring-slate-900"
            >
              <ChevronLeft className="h-5 w-5 sm:h-6 sm:w-6" />
            </button>

            {/* Next Navigation Button */}
            <button
              type="button"
              onClick={nextSlide}
              aria-label="Next Slide"
              className="absolute right-3 sm:right-5 top-1/2 -translate-y-1/2 z-20 flex h-9 w-9 sm:h-11 sm:w-11 items-center justify-center rounded-full bg-white/85 text-slate-800 backdrop-blur-md shadow-md hover:bg-white hover:text-black hover:scale-105 active:scale-95 transition-all focus:outline-none focus:ring-2 focus:ring-slate-900"
            >
              <ChevronRight className="h-5 w-5 sm:h-6 sm:w-6" />
            </button>

            {/* Bottom Overlay Pagination Indicators */}
            <div className="absolute bottom-2.5 sm:bottom-4 left-0 right-0 z-20 flex justify-center items-center gap-2 px-4 pointer-events-auto">
              <div className="flex items-center gap-2 bg-slate-950/40 backdrop-blur-md px-3 py-1.5 rounded-full border border-white/20 shadow-sm">
                {slides.map((slide, idx) => {
                  const isActive = idx === currentIndex;
                  return (
                    <button
                      key={slide.id}
                      type="button"
                      onClick={() => goToSlide(idx)}
                      aria-label={`Go to slide ${idx + 1}: ${slide.title}`}
                      className={`h-2 rounded-full transition-all duration-300 focus:outline-none focus:ring-2 focus:ring-white ${
                        isActive
                          ? 'w-7 sm:w-9 bg-white shadow-sm'
                          : 'w-2 sm:w-2.5 bg-white/50 hover:bg-white/80'
                      }`}
                    />
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};

