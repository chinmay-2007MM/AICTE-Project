import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ShieldCheck, Lock, Mail, AlertCircle, ArrowRight, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/ui/Button';

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsLoading(true);

    try {
      await login(email, password);
      navigate('/dashboard');
    } catch (err: unknown) {
      const apiErr = err as { message?: string };
      setError(apiErr.message || 'Authentication failed. Please verify credentials.');
    } finally {
      setIsLoading(false);
    }
  };

  const setDemoCredentials = (demoEmail: string, demoPass: string) => {
    setEmail(demoEmail);
    setPassword(demoPass);
    setError(null);
  };

  const demoAccounts = [
    {
      role: 'System Admin',
      email: 'admin@aicte.gov.in',
      pass: 'Admin@123456',
      badge: 'Full Oversight',
    },
    {
      role: 'Verification Officer',
      email: 'verifier@aicte.gov.in',
      pass: 'Admin@123456',
      badge: 'Scrutiny Desk',
    },
    {
      role: 'Approval Officer',
      email: 'approver@aicte.gov.in',
      pass: 'Admin@123456',
      badge: 'Release Authority',
    },
    {
      role: 'Auditor',
      email: 'auditor@aicte.gov.in',
      pass: 'Admin@123456',
      badge: 'Audit & Hash Chain',
    },
    {
      role: 'COEP Staff',
      email: 'staff@coep.example.edu',
      pass: 'Staff@123456',
      badge: 'Institution 1 (Test)',
    },
    {
      role: 'VJTI Staff',
      email: 'staff@vjti.example.edu',
      pass: 'Staff@123456',
      badge: 'Institution 2 (Test)',
    },
  ];

  return (
    <div className="min-h-screen bg-white mono-mesh flex flex-col justify-between selection:bg-mono-black selection:text-white">
      {/* Top Header */}
      <header className="border-b border-mono-lighter bg-white/80 backdrop-blur-sm px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <Link
            to="/landing"
            className="flex items-center gap-3 group"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-mono-black text-white shadow-sm">
              <svg className="h-5 w-5 fill-current" viewBox="0 0 128 128">
                <path d="M50.4 78.5a75.1 75.1 0 0 0-28.5 6.9l24.2-65.7c.7-2 1.9-3.2 3.4-3.2h29c1.5 0 2.7 1.2 3.4 3.2l24.2 65.7s-11.6-7-28.5-7L67 45.5c-.4-1.7-1.6-2.8-2.9-2.8-1.3 0-2.5 1.1-2.9 2.7L50.4 78.5Zm-1.1 28.2Zm-4.2-20.2c-2 6.6-.6 15.8 4.2 20.2a17.5 17.5 0 0 1 .2-.7 5.5 5.5 0 0 1 5.7-4.5c2.8.1 4.3 1.5 4.7 4.7.2 1.1.2 2.3.2 3.5v.4c0 2.7.7 5.2 2.2 7.4a13 13 0 0 0 5.7 4.9v-.3l-.2-.3c-1.8-5.6-.5-9.5 4.4-12.8l1.5-1a73 73 0 0 0 3.2-2.2 16 16 0 0 0 6.8-11.4c.3-2 .1-4-.6-6l-.8.6-1.6 1a37 37 0 0 1-22.4 2.7c-5-.7-9.7-2-13.2-6.2Z" />
              </svg>
            </div>
            <div>
              <span className="text-base font-bold text-mono-black tracking-tight">FDRPravah</span>
              <span className="text-xs text-mono-gray ml-2 font-mono">SIH 26265</span>
            </div>
          </Link>
          <Link
            to="/landing"
            className="text-xs font-semibold text-mono-dark hover:text-mono-black transition-smooth"
          >
            &larr; Back to Landing Page
          </Link>
        </div>
      </header>

      {/* Main Login Area */}
      <main className="flex-1 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md">
          <div className="text-center mb-8">
            <div className="inline-flex items-center gap-2 rounded-full border border-mono-lighter bg-neutral-50 px-3 py-1 text-xs font-semibold text-mono-dark mb-3">
              <ShieldCheck className="h-3.5 w-3.5 text-mono-black" />
              <span>AICTE Security Deposit Portal</span>
            </div>
            <h1 className="text-3xl font-bold tracking-tight text-mono-black">
              Authorized Portal Access
            </h1>
            <p className="mt-2 text-xs text-mono-gray leading-relaxed">
              Sign in with your verified institutional or bureau credentials to manage security deposit instruments.
            </p>
          </div>

          {error && (
            <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900 flex items-start gap-3">
              <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p className="font-semibold">Authentication Error</p>
                <p className="text-rose-700">{error}</p>
              </div>
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-mono-dark mb-1.5">
                Official Email Address
              </label>
              <div className="relative">
                <Mail className="absolute left-3.5 top-3 h-4 w-4 text-neutral-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="officer@aicte.gov.in"
                  className="w-full rounded-lg border border-mono-lighter bg-white pl-10 pr-4 py-2.5 text-xs text-mono-black placeholder:text-neutral-400 focus:border-mono-black focus:outline-none focus:ring-1 focus:ring-mono-black transition-smooth"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-mono-dark mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="absolute left-3.5 top-3 h-4 w-4 text-neutral-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full rounded-lg border border-mono-lighter bg-white pl-10 pr-4 py-2.5 text-xs text-mono-black placeholder:text-neutral-400 focus:border-mono-black focus:outline-none focus:ring-1 focus:ring-mono-black transition-smooth"
                />
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              isLoading={isLoading}
              className="w-full mt-2"
              rightIcon={<ArrowRight className="h-4 w-4" />}
            >
              Sign In to FDRPravah
            </Button>
          </form>

          {/* Quick Demo Switcher */}
          <div className="mt-8 pt-6 border-t border-mono-lighter">
            <div className="flex items-center justify-between mb-3">
              <span className="text-[11px] font-semibold text-mono-gray uppercase tracking-wider">
                Quick-Select Stakeholder Role
              </span>
              <span className="text-[10px] text-mono-gray">Click to auto-fill</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {demoAccounts.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => setDemoCredentials(acc.email, acc.pass)}
                  className={`flex flex-col items-start p-2.5 rounded-lg border text-left transition-smooth text-xs ${
                    email === acc.email
                      ? 'border-mono-black bg-neutral-50 shadow-sm'
                      : 'border-mono-lighter bg-white hover:border-neutral-400 hover:bg-neutral-50/50'
                  }`}
                >
                  <div className="flex items-center justify-between w-full">
                    <span className="font-semibold text-mono-black text-[11px]">{acc.role}</span>
                    {email === acc.email && (
                      <CheckCircle2 className="h-3 w-3 text-mono-black" />
                    )}
                  </div>
                  <span className="text-[10px] text-mono-gray truncate w-full mt-0.5">
                    {acc.email}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-mono-lighter py-4 text-center text-[11px] text-mono-gray bg-white/60">
        AICTE Security Deposit & Fixed Deposit Receipt Management System &bull; SIH 26265
      </footer>
    </div>
  );
};
