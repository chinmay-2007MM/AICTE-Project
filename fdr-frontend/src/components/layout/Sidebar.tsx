import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  FileText,
  PlusCircle,
  ShieldCheck,
  AlertOctagon,
  ArrowRightLeft,
  RotateCcw,
  Bell,
  MailCheck,
  BarChart3,
  History,
  Building2,
  Scale,
  Cpu,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export const Sidebar: React.FC = () => {
  const { user, isStaff, isVerifier, isApprover, isAdmin, isAuditor } = useAuth();

  const navigationItems = [
    {
      label: 'Main',
      items: [
        { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
        { to: '/fdrs', label: 'FDR Repository', icon: FileText },
        ...((isStaff || isAdmin)
          ? [{ to: '/fdrs/new', label: 'Create Deposit Draft', icon: PlusCircle }]
          : []),
      ],
    },
    {
      label: 'Verification & Scrutiny',
      items: [
        ...((isVerifier || isApprover || isAdmin || isAuditor)
          ? [{ to: '/verifications', label: 'Bank Verification', icon: ShieldCheck }]
          : []),
        { to: '/discrepancies', label: 'Discrepancy Desk', icon: AlertOctagon },
        { to: '/releases', label: 'Release & Refunds', icon: ArrowRightLeft },
        { to: '/renewals', label: 'Renewals & Lineage', icon: RotateCcw },
      ],
    },
    {
      label: 'Governance & Rules',
      items: [
        ...((isVerifier || isApprover || isAdmin || isAuditor)
          ? [{ to: '/policies', label: 'Policy Governance (OPA)', icon: Scale }]
          : []),
        ...((isAdmin || isAuditor)
          ? [{ to: '/audit', label: 'Tamper-Proof Audit', icon: History }]
          : []),
      ],
    },
    {
      label: 'Monitoring & Logs',
      items: [
        { to: '/scheduler', label: 'Automation & Scheduler', icon: Cpu },
        { to: '/alerts', label: 'Maturity Alerts', icon: Bell },
        { to: '/notifications', label: 'Event Notifications', icon: MailCheck },
        { to: '/reports', label: 'Reports & Analytics', icon: BarChart3 },
        ...(isAdmin
          ? [{ to: '/institutions', label: 'Institutions Registry', icon: Building2 }]
          : []),
      ],
    },
  ];

  return (
    <aside className="w-64 border-r border-mono-lighter bg-white min-h-[calc(100vh-4rem)] flex flex-col justify-between p-4 shrink-0">
      <div className="space-y-6">
        {navigationItems.map((group, groupIdx) => {
          if (group.items.length === 0) return null;
          return (
            <div key={groupIdx}>
              <h4 className="px-3 text-[10px] font-semibold tracking-wider text-mono-gray uppercase mb-2">
                {group.label}
              </h4>
              <nav className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      className={({ isActive }) =>
                        `flex items-center gap-3 rounded-lg px-3 py-2 text-xs font-medium transition-smooth ${
                          isActive
                            ? 'bg-mono-black text-white shadow-sm'
                            : 'text-mono-dark hover:bg-neutral-100 hover:text-mono-black'
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </nav>
            </div>
          );
        })}
      </div>

      {/* Role & Tenant Footer */}
      <div className="rounded-xl border border-mono-lighter bg-neutral-50/70 p-3 mt-6">
        <div className="flex items-center justify-between text-[11px]">
          <span className="font-semibold text-mono-black">Security Context</span>
          <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
        </div>
        <p className="mt-1 text-[11px] text-mono-gray truncate">
          {user?.email || 'Unauthorized'}
        </p>
        <div className="mt-2 text-[10px] text-neutral-500">
          Tenant: <span className="font-medium text-mono-black">{user?.institution_id ? 'Institutional' : 'System Wide'}</span>
        </div>
      </div>
    </aside>
  );
};
