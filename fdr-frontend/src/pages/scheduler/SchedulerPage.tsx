import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Play,
  RotateCw,
  Clock,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Calendar as CalendarIcon,
  Layers,
  ArrowRight,
  Filter,
  Zap,
  ChevronLeft,
  ChevronRight,
  Search,
  Plus,
  Mail,
  MessageSquare,
  Send,
  Building2,
  Bell,
  Sparkles,
} from 'lucide-react';
import { schedulerApi } from '../../api/scheduler';
import { notificationsApi } from '../../api/notifications';
import { useAuth } from '../../context/AuthContext';
import { StudioCard } from '../../components/ui/StudioCard';
import type {
  SchedulerStatus,
  SchedulerJob,
  JobExecutionRecord,
  MaturityOverviewResponse,
  MaturityItem,
  NotificationResponse,
} from '../../types';

const CARDS_PER_PAGE = 6;
const WEEKDAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
const MINI_WEEKDAYS = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];
const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

interface UnifiedScheduleCardItem {
  uid: string;
  kind: 'MATURITY' | 'NOTIFICATION';
  dateKey: string; // YYYY-MM-DD
  timeLabel: string;
  title: string;
  subtitle: string;
  fdrId: string;
  referenceNumber: string;
  fdrNumber: string;
  institutionName: string;
  institutionCode: string;
  bankName: string;
  principalAmount: number;
  daysToMaturity: number;
  category: string;
  status: string;
  officialEmail: string;
  officialPhone: string;
  emailStatus: string;
  smsStatus: string;
  notificationChannel?: 'EMAIL' | 'SMS';
  notificationSubject?: string;
  notificationBody?: string;
  pillColor: 'emerald' | 'blue' | 'rose' | 'indigo' | 'amber';
}

function toDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

export const SchedulerPage: React.FC = () => {
  const { user, isAdmin, isApprover } = useAuth();
  const canTrigger =
    isAdmin ||
    isApprover ||
    user?.role === 'VERIFICATION_OFFICER' ||
    user?.role === 'INSTITUTION_STAFF';

  // Top-level view mode: 'calendar' (default combined simulation + 5-card deck) | 'jobs' | 'history'
  const [activeTab, setActiveTab] = useState<'calendar' | 'jobs' | 'history'>('calendar');

  // Engine status and registered jobs
  const [status, setStatus] = useState<SchedulerStatus | null>(null);
  const [jobs, setJobs] = useState<SchedulerJob[]>([]);
  const [loadingJobs, setLoadingJobs] = useState(false);
  const [runningJobId, setRunningJobId] = useState<string | null>(null);
  const [jobActionResult, setJobActionResult] = useState<{
    type: 'success' | 'error';
    message: string;
  } | null>(null);

  // Execution History
  const [history, setHistory] = useState<JobExecutionRecord[]>([]);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyPage, setHistoryPage] = useState(1);
  const [historyFilterJob, setHistoryFilterJob] = useState('');
  const [historyFilterStatus, setHistoryFilterStatus] = useState('');
  const [loadingHistory, setLoadingHistory] = useState(false);

  // Maturity & Notification Data for Combined Calendar + Cards
  const [maturitiesData, setMaturitiesData] = useState<MaturityOverviewResponse | null>(null);
  const [notificationsList, setNotificationsList] = useState<NotificationResponse[]>([]);
  const [loadingCalendarData, setLoadingCalendarData] = useState(false);

  // Calendar Navigation State
  const todayStr = useMemo(() => toDateKey(new Date()), []);
  const [viewDate, setViewDate] = useState<Date>(() => new Date());
  const [selectedDateKey, setSelectedDateKey] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  // Sidebar Calendar Layer Toggles ("My calendars" / "Official Channels")
  const [layerMaturityDue, setLayerMaturityDue] = useState(true);
  const [layerUpcomingReminders, setLayerUpcomingReminders] = useState(true);
  const [layerOverdueEscalations, setLayerOverdueEscalations] = useState(true);
  const [layerEmailEvents, setLayerEmailEvents] = useState(true);
  const [layerSmsEvents, setLayerSmsEvents] = useState(true);

  // Card Deck Filter & Pagination (Strict 5 Cards Per Page)
  const [cardDeckType, setCardDeckType] = useState<'ALL' | 'MATURITY' | 'NOTIFICATION'>('ALL');
  const [maturityCategory, setMaturityCategory] = useState<string>('');
  const [cardPage, setCardPage] = useState(1);
  const [expandedCardUid, setExpandedCardUid] = useState<string | null>(null);

  // Official Email + SMS Triggering State
  const [triggeringFdrId, setTriggeringFdrId] = useState<string | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [modalFdrId, setModalFdrId] = useState<string>('');
  const [modalEventType, setModalEventType] = useState<string>('MATURITY_AND_EVENT_SCHEDULE');
  const [modalCustomNote, setModalCustomNote] = useState<string>('');

  // Load scheduler status & jobs
  const loadStatusAndJobs = useCallback(async () => {
    setLoadingJobs(true);
    try {
      const [statusRes, jobsRes] = await Promise.all([
        schedulerApi.getStatus(),
        schedulerApi.getJobs(),
      ]);
      setStatus(statusRes);
      setJobs(jobsRes);
    } catch (err: unknown) {
      console.error('Failed to load scheduler info:', err);
    } finally {
      setLoadingJobs(false);
    }
  }, []);

  // Load combined maturities & notifications
  const loadCalendarAndCardsData = useCallback(async () => {
    setLoadingCalendarData(true);
    try {
      const [matRes, notifRes] = await Promise.all([
        schedulerApi.getMaturities({
          category: maturityCategory || undefined,
          page: 1,
          pageSize: 200,
        }),
        notificationsApi.list({ limit: 100 }),
      ]);
      setMaturitiesData(matRes);
      setNotificationsList(notifRes || []);
      if (matRes.items.length > 0 && !modalFdrId) {
        setModalFdrId(matRes.items[0].id);
      }
    } catch (err: unknown) {
      console.error('Failed to load combined maturity & notification data:', err);
    } finally {
      setLoadingCalendarData(false);
    }
  }, [maturityCategory, modalFdrId]);

  // Load execution history
  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const res = await schedulerApi.getHistory({
        jobId: historyFilterJob || undefined,
        status: historyFilterStatus || undefined,
        page: historyPage,
        pageSize: 15,
      });
      setHistory(res.items);
      setHistoryTotal(res.total);
    } catch (err: unknown) {
      console.error('Failed to load execution history:', err);
    } finally {
      setLoadingHistory(false);
    }
  }, [historyFilterJob, historyFilterStatus, historyPage]);

  useEffect(() => {
    loadStatusAndJobs();
    loadCalendarAndCardsData();
  }, [loadStatusAndJobs, loadCalendarAndCardsData]);

  useEffect(() => {
    if (activeTab === 'history') {
      loadHistory();
    }
  }, [activeTab, loadHistory]);

  // Handle manual APScheduler job execution
  const handleRunJob = async (jobId: string) => {
    setRunningJobId(jobId);
    setJobActionResult(null);
    try {
      const res = await schedulerApi.runJob(jobId);
      setJobActionResult({
        type: res.status === 'FAILED' ? 'error' : 'success',
        message: `${res.job_name}: ${res.message} (Scanned: ${res.items_scanned}, Processed: ${res.items_processed})`,
      });
      await Promise.all([loadStatusAndJobs(), loadCalendarAndCardsData()]);
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : 'Job execution failed.';
      setJobActionResult({
        type: 'error',
        message: errorMsg,
      });
    } finally {
      setRunningJobId(null);
    }
  };

  // Trigger Official Email & SMS to Respective Institute
  const handleTriggerOfficialAlert = async (
    fdrId: string,
    eventType = 'MATURITY_AND_EVENT_ALERT',
    customNote?: string
  ) => {
    if (!fdrId) return;
    setTriggeringFdrId(fdrId);
    setJobActionResult(null);
    try {
      const res = await schedulerApi.notifyInstitute(fdrId, {
        event_type: eventType,
        custom_note: customNote,
      });
      const emailDelivery = res.email_notification?.status || 'SENT';
      const smsDelivery = res.sms_notification?.status || 'SENT';
      setJobActionResult({
        type: 'success',
        message: `${res.message} — Official Email (${res.official_email}: ${emailDelivery}) & Official SMS (${res.official_phone}: ${smsDelivery}) dispatched to ${res.institution_name}.`,
      });
      setShowCreateModal(false);
      setModalCustomNote('');
      await loadCalendarAndCardsData();
    } catch (err: unknown) {
      const errorMsg =
        err instanceof Error
          ? err.message
          : 'Failed to trigger official Email & SMS notification.';
      setJobActionResult({
        type: 'error',
        message: errorMsg,
      });
    } finally {
      setTriggeringFdrId(null);
    }
  };

  // Lookup map of FDR items by id
  const fdrById = useMemo(() => {
    const map = new Map<string, MaturityItem>();
    for (const item of maturitiesData?.items || []) {
      map.set(item.id, item);
    }
    return map;
  }, [maturitiesData]);

  // Build Unified Combined Schedule Items (Maturities + Event Notifications)
  const allCombinedItems: UnifiedScheduleCardItem[] = useMemo(() => {
    const items: UnifiedScheduleCardItem[] = [];

    // 1. Maturity & Reminder Schedule items
    for (const m of maturitiesData?.items || []) {
      const isOverdue = m.days_to_maturity < 0 || m.category === 'OVERDUE';
      const isDueSoon =
        m.days_to_maturity >= 0 &&
        (m.days_to_maturity <= 30 || m.category === 'DUE_TODAY' || m.category === 'UPCOMING_15');

      if (isOverdue && !layerOverdueEscalations) continue;
      if (!isOverdue && isDueSoon && !layerMaturityDue) continue;
      if (!isOverdue && !isDueSoon && !layerUpcomingReminders) continue;

      const pillColor: 'emerald' | 'blue' | 'rose' = isOverdue
        ? 'rose'
        : isDueSoon
        ? 'emerald'
        : 'blue';

      items.push({
        uid: `mat-${m.id}`,
        kind: 'MATURITY',
        dateKey: m.maturity_date,
        timeLabel: isOverdue ? 'Due: Overdue' : 'All-Day Maturity',
        title: `${m.reference_number} • ${m.institution_code || m.institution_name || 'AICTE Inst'}`,
        subtitle: `${m.bank_name} • FDR #${m.fdr_number}`,
        fdrId: m.id,
        referenceNumber: m.reference_number,
        fdrNumber: m.fdr_number,
        institutionName: m.institution_name || 'AICTE Approved Institution',
        institutionCode: m.institution_code || 'AICTE-INST',
        bankName: m.bank_name,
        principalAmount: m.principal_amount,
        daysToMaturity: m.days_to_maturity,
        category: m.category,
        status: m.status,
        officialEmail: m.official_email || 'registrar@institute.edu.example',
        officialPhone: m.official_phone || '+919820000000',
        emailStatus: m.email_status || 'READY',
        smsStatus: m.sms_status || 'READY',
        pillColor,
      });
    }

    // 2. Event Notification items (Email & SMS)
    for (const n of notificationsList) {
      const ch = (n.channel || 'EMAIL').toUpperCase() as 'EMAIL' | 'SMS';
      if (ch === 'EMAIL' && !layerEmailEvents) continue;
      if (ch === 'SMS' && !layerSmsEvents) continue;

      const ts = n.sent_at || n.created_at;
      const dObj = ts ? new Date(ts) : new Date();
      const dateKey = !isNaN(dObj.getTime()) ? toDateKey(dObj) : todayStr;
      const timeLabel = !isNaN(dObj.getTime())
        ? dObj.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }).toLowerCase()
        : '10:00am';

      const linkedFdr = n.fdr_id ? fdrById.get(n.fdr_id) : undefined;

      items.push({
        uid: `notif-${n.id}`,
        kind: 'NOTIFICATION',
        dateKey,
        timeLabel,
        title: `${ch}: ${linkedFdr?.reference_number || n.subject || 'Official Alert'}`,
        subtitle: n.recipient,
        fdrId: n.fdr_id || linkedFdr?.id || '',
        referenceNumber: linkedFdr?.reference_number || 'OFFICIAL-EVENT',
        fdrNumber: linkedFdr?.fdr_number || 'N/A',
        institutionName: linkedFdr?.institution_name || 'Educational Institution',
        institutionCode: linkedFdr?.institution_code || 'AICTE-INST',
        bankName: linkedFdr?.bank_name || 'Official Communication Gateway',
        principalAmount: linkedFdr?.principal_amount || 1500000,
        daysToMaturity: linkedFdr?.days_to_maturity ?? 0,
        category: ch === 'EMAIL' ? 'OFFICIAL_EMAIL' : 'OFFICIAL_SMS',
        status: n.status,
        officialEmail:
          ch === 'EMAIL'
            ? n.recipient
            : linkedFdr?.official_email || 'registrar@institute.edu.example',
        officialPhone:
          ch === 'SMS' ? n.recipient : linkedFdr?.official_phone || '+919820000000',
        emailStatus: ch === 'EMAIL' ? n.status : linkedFdr?.email_status || 'SENT',
        smsStatus: ch === 'SMS' ? n.status : linkedFdr?.sms_status || 'SENT',
        notificationChannel: ch,
        notificationSubject: n.subject || `${ch} Official Alert`,
        notificationBody: n.body,
        pillColor: ch === 'EMAIL' ? 'indigo' : 'amber',
      });
    }

    return items;
  }, [
    maturitiesData,
    notificationsList,
    fdrById,
    todayStr,
    layerMaturityDue,
    layerUpcomingReminders,
    layerOverdueEscalations,
    layerEmailEvents,
    layerSmsEvents,
  ]);

  // Filtered items for the Combined Card Deck
  const filteredCardItems = useMemo(() => {
    return allCombinedItems.filter((item) => {
      if (cardDeckType === 'MATURITY' && item.kind !== 'MATURITY') return false;
      if (cardDeckType === 'NOTIFICATION' && item.kind !== 'NOTIFICATION') return false;
      if (selectedDateKey && item.dateKey !== selectedDateKey) return false;

      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const match =
          item.referenceNumber.toLowerCase().includes(q) ||
          item.fdrNumber.toLowerCase().includes(q) ||
          item.institutionName.toLowerCase().includes(q) ||
          item.institutionCode.toLowerCase().includes(q) ||
          item.bankName.toLowerCase().includes(q) ||
          item.officialEmail.toLowerCase().includes(q) ||
          item.officialPhone.toLowerCase().includes(q) ||
          item.title.toLowerCase().includes(q);
        if (!match) return false;
      }
      return true;
    });
  }, [allCombinedItems, cardDeckType, selectedDateKey, searchQuery]);

  // Strict 5-Card Pagination Slice
  const totalCardPages = Math.max(1, Math.ceil(filteredCardItems.length / CARDS_PER_PAGE));
  const currentCardPage = Math.min(cardPage, totalCardPages);
  const paginatedCards = useMemo(() => {
    const start = (currentCardPage - 1) * CARDS_PER_PAGE;
    return filteredCardItems.slice(start, start + CARDS_PER_PAGE);
  }, [filteredCardItems, currentCardPage]);

  // Group events by dateKey for the Google Calendar 7x5 / 7x6 Month Grid
  const eventsByDateKey = useMemo(() => {
    const map = new Map<string, UnifiedScheduleCardItem[]>();
    for (const item of allCombinedItems) {
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const match =
          item.referenceNumber.toLowerCase().includes(q) ||
          item.institutionName.toLowerCase().includes(q) ||
          item.officialEmail.toLowerCase().includes(q) ||
          item.officialPhone.toLowerCase().includes(q);
        if (!match) continue;
      }
      const list = map.get(item.dateKey) || [];
      list.push(item);
      map.set(item.dateKey, list);
    }
    return map;
  }, [allCombinedItems, searchQuery]);

  // Generate 42 cells (6 weeks x 7 days) for the active month
  const calendarCells = useMemo(() => {
    const year = viewDate.getFullYear();
    const month = viewDate.getMonth();
    const firstDayOfMonth = new Date(year, month, 1);
    const startOffset = firstDayOfMonth.getDay(); // 0 (Sun) .. 6 (Sat)
    const startDate = new Date(year, month, 1 - startOffset);

    const cells: {
      date: Date;
      dateKey: string;
      dayNumber: number;
      isCurrentMonth: boolean;
      isToday: boolean;
      isFirstOfMonth: boolean;
    }[] = [];

    for (let i = 0; i < 35; i++) {
      const d = new Date(startDate.getFullYear(), startDate.getMonth(), startDate.getDate() + i);
      const key = toDateKey(d);
      cells.push({
        date: d,
        dateKey: key,
        dayNumber: d.getDate(),
        isCurrentMonth: d.getMonth() === month,
        isToday: key === todayStr,
        isFirstOfMonth: d.getDate() === 1,
      });
    }
    return cells;
  }, [viewDate, todayStr]);

  const navigateMonth = (delta: number) => {
    setViewDate((prev) => new Date(prev.getFullYear(), prev.getMonth() + delta, 1));
  };

  const jumpToToday = () => {
    setViewDate(new Date());
    setSelectedDateKey(null);
    setCardPage(1);
  };

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto px-4 sm:px-6 py-5">
      {/* Action Notification Toast */}
      {jobActionResult && (
        <div
          className={`p-3.5 rounded-xl border text-xs flex items-center justify-between shadow-sm ${
            jobActionResult.type === 'success'
              ? 'bg-emerald-50 text-emerald-900 border-emerald-300'
              : 'bg-rose-50 text-rose-900 border-rose-300'
          }`}
        >
          <div className="flex items-center gap-2.5">
            {jobActionResult.type === 'success' ? (
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
            ) : (
              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
            )}
            <span className="font-medium">{jobActionResult.message}</span>
          </div>
          <button
            type="button"
            onClick={() => setJobActionResult(null)}
            className="text-mono-gray hover:text-mono-black text-[11px] font-semibold underline ml-4"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* GOOGLE CALENDAR-STYLE TOP HEADER BAR */}
      <div className="rounded-2xl bg-[#131314] text-[#e3e3e3] border border-[#2d2e30] shadow-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-[#2d2e30] flex flex-wrap items-center justify-between gap-3">
          {/* Left: Calendar Logo + Today + Prev/Next + Month Year */}
          <div className="flex items-center gap-3 flex-wrap">
            <div className="flex items-center gap-2.5 pr-2">
              <div className="h-9 w-9 rounded-lg bg-[#1a73e8] flex flex-col items-center justify-center text-white shadow-inner">
                <span className="text-[8px] font-bold uppercase tracking-widest leading-none opacity-90">
                  {MONTH_NAMES[viewDate.getMonth()].slice(0, 3)}
                </span>
                <span className="text-sm font-extrabold leading-tight">
                  {new Date().getDate()}
                </span>
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-base font-semibold tracking-tight text-white">
                    Scheduler Calendar
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      status?.running
                        ? 'bg-emerald-950/90 text-emerald-300 border border-emerald-700/60'
                        : 'bg-zinc-800 text-zinc-400 border border-zinc-700'
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        status?.running ? 'bg-emerald-400 animate-pulse' : 'bg-zinc-500'
                      }`}
                    />
                    {status?.running ? 'APScheduler Live' : 'Ready'}
                  </span>
                </div>
                <p className="text-[10px] text-[#9aa0a6]">
                  Combined Maturity & Official Institute Email/SMS Notification Manager
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={jumpToToday}
              className="px-4 py-1.5 rounded-full border border-[#5f6368] bg-transparent hover:bg-[#28292a] text-xs font-medium text-[#e3e3e3] transition"
            >
              Today
            </button>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => navigateMonth(-1)}
                className="p-1.5 rounded-full hover:bg-[#28292a] text-[#e3e3e3] transition"
                title="Previous month"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => navigateMonth(1)}
                className="p-1.5 rounded-full hover:bg-[#28292a] text-[#e3e3e3] transition"
                title="Next month"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>

            <h2 className="text-lg font-normal text-[#e3e3e3] min-w-[150px]">
              {MONTH_NAMES[viewDate.getMonth()]} {viewDate.getFullYear()}
            </h2>
          </div>

          {/* Right: Search + View Mode Switcher + Trigger Scan */}
          <div className="flex items-center gap-2.5 flex-wrap">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-[#9aa0a6] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setCardPage(1);
                }}
                placeholder="Search institute, FDR, email, SMS..."
                className="pl-8 pr-3 py-1.5 rounded-full bg-[#28292a] border border-[#3c4043] text-xs text-[#e3e3e3] placeholder-[#9aa0a6] focus:outline-none focus:border-[#8ab4f8] w-56"
              />
            </div>

            {/* View Switcher Pill ( matching Google Calendar Month / Tasks switcher ) */}
            <div className="inline-flex rounded-full bg-[#28292a] p-0.5 border border-[#3c4043]">
              <button
                type="button"
                onClick={() => setActiveTab('calendar')}
                className={`px-3 py-1 rounded-full text-xs font-medium transition flex items-center gap-1.5 ${
                  activeTab === 'calendar'
                    ? 'bg-[#004a77] text-[#c2e7ff]'
                    : 'text-[#c4c7c5] hover:text-white'
                }`}
              >
                <CalendarIcon className="h-3.5 w-3.5" />
                <span>Month & Cards</span>
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('jobs')}
                className={`px-3 py-1 rounded-full text-xs font-medium transition flex items-center gap-1.5 ${
                  activeTab === 'jobs'
                    ? 'bg-[#004a77] text-[#c2e7ff]'
                    : 'text-[#c4c7c5] hover:text-white'
                }`}
              >
                <Zap className="h-3.5 w-3.5" />
                <span>Jobs ({jobs.length})</span>
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('history')}
                className={`px-3 py-1 rounded-full text-xs font-medium transition flex items-center gap-1.5 ${
                  activeTab === 'history'
                    ? 'bg-[#004a77] text-[#c2e7ff]'
                    : 'text-[#c4c7c5] hover:text-white'
                }`}
              >
                <Clock className="h-3.5 w-3.5" />
                <span>Audit Logs</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => {
                loadStatusAndJobs();
                loadCalendarAndCardsData();
                if (activeTab === 'history') loadHistory();
              }}
              disabled={loadingJobs || loadingCalendarData}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#28292a] hover:bg-[#35363a] border border-[#3c4043] text-xs font-medium text-[#e3e3e3] transition"
            >
              <RotateCw
                className={`h-3.5 w-3.5 ${
                  loadingJobs || loadingCalendarData ? 'animate-spin text-[#8ab4f8]' : ''
                }`}
              />
              <span>Sync</span>
            </button>
          </div>
        </div>

        {/* MAIN GOOGLE CALENDAR BODY (WHEN IN 'calendar' VIEW) */}
        {activeTab === 'calendar' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 min-h-[560px]">
            {/* LEFT SIDEBAR: + Create, Mini Calendar, Search for Institute, My Calendars / Channels */}
            <div className="lg:col-span-3 border-b lg:border-b-0 lg:border-r border-[#2d2e30] p-4 space-y-5 bg-[#131314]">
              {/* + Create / Trigger Official Email & SMS Button */}
              <button
                type="button"
                onClick={() => setShowCreateModal(true)}
                className="w-full sm:w-auto inline-flex items-center gap-3 px-5 py-3 rounded-2xl bg-[#1e1f20] hover:bg-[#28292a] border border-[#3c4043] text-sm font-medium text-[#e3e3e3] shadow-md transition"
              >
                <Plus className="h-5 w-5 text-[#8ab4f8]" />
                <span>Schedule / Send Alert</span>
              </button>

              {/* Mini Month Calendar */}
              <div className="space-y-2">
                <div className="flex items-center justify-between px-1">
                  <span className="text-xs font-medium text-[#e3e3e3]">
                    {MONTH_NAMES[viewDate.getMonth()]} {viewDate.getFullYear()}
                  </span>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => navigateMonth(-1)}
                      className="p-1 rounded-full hover:bg-[#28292a] text-[#9aa0a6]"
                    >
                      <ChevronLeft className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => navigateMonth(1)}
                      className="p-1 rounded-full hover:bg-[#28292a] text-[#9aa0a6]"
                    >
                      <ChevronRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-7 text-center text-[10px] font-medium text-[#9aa0a6] py-1">
                  {MINI_WEEKDAYS.map((d, i) => (
                    <span key={i}>{d}</span>
                  ))}
                </div>

                <div className="grid grid-cols-7 gap-y-1 text-center text-[11px]">
                  {calendarCells.map((cell) => {
                    const isSelected = selectedDateKey === cell.dateKey;
                    const hasEvents = (eventsByDateKey.get(cell.dateKey)?.length || 0) > 0;
                    return (
                      <button
                        key={cell.dateKey}
                        type="button"
                        onClick={() => {
                          setSelectedDateKey((prev) =>
                            prev === cell.dateKey ? null : cell.dateKey
                          );
                          setCardPage(1);
                        }}
                        className={`h-7 w-7 mx-auto rounded-full flex flex-col items-center justify-center relative transition ${
                          cell.isToday
                            ? 'bg-[#8ab4f8] text-[#131314] font-bold'
                            : isSelected
                            ? 'bg-[#004a77] text-[#c2e7ff] font-bold ring-1 ring-[#8ab4f8]'
                            : cell.isCurrentMonth
                            ? 'text-[#e3e3e3] hover:bg-[#28292a]'
                            : 'text-[#5f6368] hover:bg-[#1e1f20]'
                        }`}
                      >
                        <span>{cell.dayNumber}</span>
                        {hasEvents && !cell.isToday && (
                          <span className="h-1 w-1 rounded-full bg-emerald-400 absolute bottom-0.5" />
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Search for Institute / People Box (like Google Calendar "Search for people") */}
              <div className="relative">
                <Building2 className="h-3.5 w-3.5 text-[#9aa0a6] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    setCardPage(1);
                  }}
                  placeholder="Filter by institute or bank..."
                  className="w-full pl-9 pr-3 py-2 rounded-lg bg-[#1e1f20] border border-[#3c4043] text-xs text-[#e3e3e3] placeholder-[#9aa0a6] focus:outline-none focus:border-[#8ab4f8]"
                />
              </div>

              {/* My Calendars — Maturity & Notification Layers */}
              <div className="space-y-2.5 pt-1">
                <div className="flex items-center justify-between text-xs font-medium text-[#e3e3e3]">
                  <span>My calendars (Maturity & Alerts)</span>
                </div>

                <label className="flex items-center gap-2.5 text-xs text-[#c4c7c5] cursor-pointer hover:text-white">
                  <input
                    type="checkbox"
                    checked={layerMaturityDue}
                    onChange={(e) => {
                      setLayerMaturityDue(e.target.checked);
                      setCardPage(1);
                    }}
                    className="h-3.5 w-3.5 rounded accent-emerald-500"
                  />
                  <span className="h-2.5 w-2.5 rounded-sm bg-[#468c65]" />
                  <span>Maturity Schedules (≤30d)</span>
                </label>

                <label className="flex items-center gap-2.5 text-xs text-[#c4c7c5] cursor-pointer hover:text-white">
                  <input
                    type="checkbox"
                    checked={layerUpcomingReminders}
                    onChange={(e) => {
                      setLayerUpcomingReminders(e.target.checked);
                      setCardPage(1);
                    }}
                    className="h-3.5 w-3.5 rounded accent-blue-500"
                  />
                  <span className="h-2.5 w-2.5 rounded-sm bg-[#4285f4]" />
                  <span>Upcoming Reminders (60d–90d)</span>
                </label>

                <label className="flex items-center gap-2.5 text-xs text-[#c4c7c5] cursor-pointer hover:text-white">
                  <input
                    type="checkbox"
                    checked={layerOverdueEscalations}
                    onChange={(e) => {
                      setLayerOverdueEscalations(e.target.checked);
                      setCardPage(1);
                    }}
                    className="h-3.5 w-3.5 rounded accent-rose-500"
                  />
                  <span className="h-2.5 w-2.5 rounded-sm bg-[#8c2d2d]" />
                  <span>Due / Overdue Escalations</span>
                </label>
              </div>

              {/* Official Communication Channels */}
              <div className="space-y-2.5 pt-2 border-t border-[#2d2e30]">
                <div className="flex items-center justify-between text-xs font-medium text-[#e3e3e3]">
                  <span>Official Institute Channels</span>
                </div>

                <label className="flex items-center gap-2.5 text-xs text-[#c4c7c5] cursor-pointer hover:text-white">
                  <input
                    type="checkbox"
                    checked={layerEmailEvents}
                    onChange={(e) => {
                      setLayerEmailEvents(e.target.checked);
                      setCardPage(1);
                    }}
                    className="h-3.5 w-3.5 rounded accent-indigo-500"
                  />
                  <span className="h-2.5 w-2.5 rounded-full bg-[#8ab4f8]" />
                  <span>Official Email (SMTP)</span>
                </label>

                <label className="flex items-center gap-2.5 text-xs text-[#c4c7c5] cursor-pointer hover:text-white">
                  <input
                    type="checkbox"
                    checked={layerSmsEvents}
                    onChange={(e) => {
                      setLayerSmsEvents(e.target.checked);
                      setCardPage(1);
                    }}
                    className="h-3.5 w-3.5 rounded accent-amber-500"
                  />
                  <span className="h-2.5 w-2.5 rounded-full bg-[#fbbc04]" />
                  <span>Official SMS (E.164 Gateway)</span>
                </label>
              </div>

              {/* Quick Automation Triggers */}
              <div className="pt-3 border-t border-[#2d2e30] space-y-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-[#9aa0a6]">
                  Instant Engine Dispatch
                </p>
                <div className="grid grid-cols-1 gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleRunJob('maturity_reminder_scan')}
                    disabled={runningJobId !== null}
                    className="w-full px-3 py-1.5 rounded-lg bg-[#1e1f20] hover:bg-[#28292a] border border-[#3c4043] text-[11px] font-medium text-[#e3e3e3] flex items-center justify-between transition"
                  >
                    <span className="flex items-center gap-1.5">
                      <Bell className="h-3.5 w-3.5 text-emerald-400" />
                      <span>Run Maturity Email & SMS Scan</span>
                    </span>
                    <Play className="h-3 w-3 text-[#8ab4f8]" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRunJob('notification_outbox_dispatch')}
                    disabled={runningJobId !== null}
                    className="w-full px-3 py-1.5 rounded-lg bg-[#1e1f20] hover:bg-[#28292a] border border-[#3c4043] text-[11px] font-medium text-[#e3e3e3] flex items-center justify-between transition"
                  >
                    <span className="flex items-center gap-1.5">
                      <Send className="h-3.5 w-3.5 text-[#8ab4f8]" />
                      <span>Flush Official Outbox Queue</span>
                    </span>
                    <Play className="h-3 w-3 text-[#8ab4f8]" />
                  </button>
                </div>
              </div>
            </div>

            {/* RIGHT MAIN 7-COLUMN GOOGLE CALENDAR GRID */}
            <div className="lg:col-span-9 flex flex-col bg-[#131314]">
              {/* Weekday Header Row */}
              <div className="grid grid-cols-7 border-b border-[#2d2e30] text-center py-2">
                {WEEKDAYS.map((day) => (
                  <div
                    key={day}
                    className="text-[11px] font-medium text-[#9aa0a6] tracking-wider"
                  >
                    {day}
                  </div>
                ))}
              </div>

              {/* 5-Row x 7-Column Month Grid */}
              <div className="grid grid-cols-7 flex-1 divide-x divide-y divide-[#2d2e30]">
                {calendarCells.map((cell) => {
                  const cellEvents = eventsByDateKey.get(cell.dateKey) || [];
                  const isSelected = selectedDateKey === cell.dateKey;
                  const visibleEvents = cellEvents.slice(0, 3);
                  const hiddenCount = Math.max(0, cellEvents.length - visibleEvents.length);

                  return (
                    <div
                      key={cell.dateKey}
                      onClick={() => {
                        setSelectedDateKey((prev) =>
                          prev === cell.dateKey ? null : cell.dateKey
                        );
                        setCardPage(1);
                      }}
                      className={`min-h-[106px] p-1.5 flex flex-col cursor-pointer transition ${
                        isSelected
                          ? 'bg-[#1e2631]'
                          : cell.isCurrentMonth
                          ? 'bg-[#131314] hover:bg-[#1a1b1c]'
                          : 'bg-[#0e0e0f] hover:bg-[#161718]'
                      }`}
                    >
                      {/* Day Header Number (Centered like Google Calendar) */}
                      <div className="flex items-center justify-center mb-1">
                        <span
                          className={`text-xs px-2 py-0.5 rounded-full leading-tight ${
                            cell.isToday
                              ? 'bg-[#8ab4f8] text-[#131314] font-bold'
                              : isSelected
                              ? 'bg-[#004a77] text-[#c2e7ff] font-semibold'
                              : cell.isCurrentMonth
                              ? 'text-[#e3e3e3] font-medium'
                              : 'text-[#5f6368]'
                          }`}
                        >
                          {cell.isFirstOfMonth
                            ? `${MONTH_NAMES[cell.date.getMonth()].slice(0, 3)} ${cell.dayNumber}`
                            : cell.dayNumber}
                        </span>
                      </div>

                      {/* Event Bars & Timed Dot Entries (Matching Uploaded Reference Image) */}
                      <div className="space-y-1 flex-1 overflow-hidden">
                        {visibleEvents.map((ev) => {
                          if (ev.kind === 'MATURITY') {
                            // Full-width horizontal bar like "Mahatma Gandhi Jayanti" / "Due: coa module 1" / "gfg 1 hr"
                            const barStyle =
                              ev.pillColor === 'rose'
                                ? 'bg-[#7c2d2d] text-[#f9dedc]'
                                : ev.pillColor === 'emerald'
                                ? 'bg-[#468c65] text-[#072711] font-medium'
                                : 'bg-[#4f638c] text-[#e8f0fe]';
                            return (
                              <div
                                key={ev.uid}
                                title={`${ev.title} (${ev.subtitle})`}
                                className={`px-2 py-0.5 rounded text-[10px] truncate leading-snug ${barStyle}`}
                              >
                                {ev.pillColor === 'rose' ? `Due: ${ev.referenceNumber}` : ev.title}
                              </div>
                            );
                          }

                          // Dot-prefixed timed notification entry like "• 10pm ○ Medicines"
                          return (
                            <div
                              key={ev.uid}
                              title={`${ev.notificationChannel}: ${ev.subtitle}`}
                              className="flex items-center gap-1.5 px-1 py-0.5 rounded text-[10px] text-[#e3e3e3] hover:bg-[#28292a] truncate"
                            >
                              <span
                                className={`h-2 w-2 rounded-full shrink-0 ${
                                  ev.notificationChannel === 'SMS'
                                    ? 'bg-[#fbbc04]'
                                    : 'bg-[#4285f4]'
                                }`}
                              />
                              <span className="text-[#9aa0a6] shrink-0">{ev.timeLabel}</span>
                              <span className="truncate font-medium">
                                {ev.notificationChannel} • {ev.referenceNumber}
                              </span>
                            </div>
                          );
                        })}

                        {hiddenCount > 0 && (
                          <div className="text-[10px] font-medium text-[#8ab4f8] px-1">
                            +{hiddenCount} more scheduled
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* COMBINED MATURITY & EVENT NOTIFICATION CARDS SECTION (STRICT 5-CARD LIMIT PER PAGE) */}
      {activeTab === 'calendar' && (
        <div className="space-y-4">
          {/* Section Header + Tier Filter Pills + 5-Card Page Indicator */}
          <div className="rounded-2xl border border-mono-lighter bg-white p-5 shadow-sm space-y-4">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2.5">
                  <Sparkles className="h-4 w-4 text-mono-black" />
                  <h3 className="text-base font-bold text-mono-black">
                    Combined Maturity & Official Event Notification Cards
                  </h3>
                  <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-mono-black text-white">
                    6 Cards / Page
                  </span>
                  {selectedDateKey && (
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-800 border border-blue-200">
                      <span>Date: {selectedDateKey}</span>
                      <button
                        type="button"
                        onClick={() => {
                          setSelectedDateKey(null);
                          setCardPage(1);
                        }}
                        className="underline ml-1 text-[10px]"
                      >
                        Clear
                      </button>
                    </span>
                  )}
                </div>
                <p className="text-xs text-mono-gray mt-1">
                  Unified view of scheduled FDR maturities and official Email/SMS communications to
                  each respective educational institution.
                </p>
              </div>

              {/* Card Deck Type Filter */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setCardDeckType('ALL');
                    setCardPage(1);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                    cardDeckType === 'ALL'
                      ? 'bg-mono-black text-white border-mono-black'
                      : 'bg-white text-mono-dark border-mono-lighter hover:bg-neutral-50'
                  }`}
                >
                  All Combined ({allCombinedItems.length})
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setCardDeckType('MATURITY');
                    setCardPage(1);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                    cardDeckType === 'MATURITY'
                      ? 'bg-emerald-700 text-white border-emerald-700'
                      : 'bg-white text-mono-dark border-mono-lighter hover:bg-neutral-50'
                  }`}
                >
                  Maturity Schedules (
                  {allCombinedItems.filter((i) => i.kind === 'MATURITY').length})
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setCardDeckType('NOTIFICATION');
                    setCardPage(1);
                  }}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                    cardDeckType === 'NOTIFICATION'
                      ? 'bg-indigo-700 text-white border-indigo-700'
                      : 'bg-white text-mono-dark border-mono-lighter hover:bg-neutral-50'
                  }`}
                >
                  Email & SMS Events (
                  {allCombinedItems.filter((i) => i.kind === 'NOTIFICATION').length})
                </button>
              </div>
            </div>

            {/* Quick Maturity Tier Filter Bar */}
            {maturitiesData?.summary && (
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2.5 pt-2 border-t border-mono-lighter">
                {[
                  { key: '', label: 'All Tiers', count: maturitiesData.summary.total_active },
                  { key: 'UPCOMING_90', label: '90 Days', count: maturitiesData.summary.upcoming_90 },
                  { key: 'UPCOMING_60', label: '60 Days', count: maturitiesData.summary.upcoming_60 },
                  { key: 'UPCOMING_30', label: '30 Days', count: maturitiesData.summary.upcoming_30 },
                  { key: 'UPCOMING_15', label: '15 Days', count: maturitiesData.summary.upcoming_15 },
                  { key: 'DUE_TODAY', label: 'Due Today', count: maturitiesData.summary.due_today },
                  { key: 'OVERDUE', label: 'Overdue', count: maturitiesData.summary.overdue },
                ].map((tier) => (
                  <button
                    key={tier.key || 'ALL'}
                    type="button"
                    onClick={() => {
                      setMaturityCategory(tier.key);
                      setCardPage(1);
                    }}
                    className={`px-3 py-2 rounded-xl border text-left transition ${
                      maturityCategory === tier.key
                        ? 'border-mono-black bg-mono-black text-white'
                        : 'border-mono-lighter bg-neutral-50/70 text-mono-dark hover:bg-neutral-100'
                    }`}
                  >
                    <p className="text-[10px] font-semibold uppercase tracking-wider opacity-80">
                      {tier.label}
                    </p>
                    <p className="text-sm font-bold">{tier.count}</p>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* 5 CARDS PER PAGE LIST */}
          {loadingCalendarData ? (
            <div className="rounded-2xl border border-mono-lighter bg-white p-10 text-center text-xs text-mono-gray">
              Loading combined maturity schedules and official Email/SMS notification cards...
            </div>
          ) : paginatedCards.length === 0 ? (
            <div className="rounded-2xl border border-mono-lighter bg-white p-10 text-center space-y-2">
              <p className="text-sm font-semibold text-mono-black">
                No scheduled maturity or notification cards match the current filter.
              </p>
              {selectedDateKey && (
                <button
                  type="button"
                  onClick={() => setSelectedDateKey(null)}
                  className="text-xs font-semibold text-blue-700 underline"
                >
                  Show all dates
                </button>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {paginatedCards.map((card, idx) => {
                const cardNumber = (currentCardPage - 1) * CARDS_PER_PAGE + idx + 1;
                const isTriggering = triggeringFdrId === card.fdrId;
                const isCardExpanded = expandedCardUid === card.uid;

                return (
                  <StudioCard
                    key={card.uid}
                    visualMode={card.kind === 'NOTIFICATION' ? 'college' : 'bank'}
                    bankName={card.kind === 'MATURITY' ? card.bankName : undefined}
                    collegeName={`${card.institutionName} ${card.officialEmail} ${card.notificationSubject || ''}`}
                    collegeCode={card.institutionCode}
                    theme={
                      card.pillColor === 'rose'
                        ? 'rose'
                        : card.pillColor === 'emerald'
                        ? 'emerald'
                        : card.pillColor === 'amber'
                        ? 'amber'
                        : 'indigo'
                    }
                    badge={
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-white/15 text-white border border-white/20">
                        #{cardNumber} • {card.kind}
                      </span>
                    }
                    topRightBadge={
                      <span className="px-2 py-0.5 rounded-md font-mono text-[10px] font-bold bg-white/10 text-white border border-white/15">
                        {card.dateKey}
                      </span>
                    }
                    icon={
                      card.kind === 'MATURITY' ? (
                        <CalendarIcon className="h-5 w-5" />
                      ) : card.notificationChannel === 'SMS' ? (
                        <MessageSquare className="h-5 w-5" />
                      ) : (
                        <Mail className="h-5 w-5" />
                      )
                    }
                    heroMetric={`₹${card.principalAmount.toLocaleString('en-IN', {
                      maximumFractionDigits: 0,
                    })}`}
                    heroLabel={`${card.referenceNumber} • FDR #${card.fdrNumber}`}
                    title={card.institutionName}
                    subtitle={`${card.bankName} • ${
                      card.daysToMaturity < 0
                        ? `${Math.abs(card.daysToMaturity)}d Overdue`
                        : card.daysToMaturity === 0
                        ? 'Matures Today'
                        : `${card.daysToMaturity}d Remaining`
                    }`}
                    metrics={[
                      { label: 'Email', value: card.emailStatus, mono: true },
                      { label: 'SMS', value: card.smsStatus, mono: true },
                      { label: 'Code', value: card.institutionCode, mono: true },
                    ]}
                    isExpanded={isCardExpanded}
                    onToggleExpand={() =>
                      setExpandedCardUid(isCardExpanded ? null : card.uid)
                    }
                    footerActions={
                      card.fdrId ? (
                        <button
                          type="button"
                          onClick={() =>
                            handleTriggerOfficialAlert(
                              card.fdrId,
                              card.kind === 'MATURITY'
                                ? `MATURITY_${card.category}_ALERT`
                                : 'OFFICIAL_INSTITUTE_REMINDER'
                            )
                          }
                          disabled={isTriggering}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-indigo-600 text-white text-[11px] font-bold hover:bg-indigo-500 disabled:opacity-50 transition"
                        >
                          {isTriggering ? (
                            <RotateCw className="h-3 w-3 animate-spin" />
                          ) : (
                            <Send className="h-3 w-3" />
                          )}
                          <span>{isTriggering ? 'Sending...' : 'Notify Institute'}</span>
                        </button>
                      ) : undefined
                    }
                  >
                    <div className="space-y-2 text-xs">
                      <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                        <span className="text-[10px] font-bold uppercase text-indigo-700 block">
                          Official Email Channel ({card.emailStatus})
                        </span>
                        <span className="font-mono text-[11px] text-slate-900 break-all">
                          {card.officialEmail}
                        </span>
                      </div>
                      <div className="bg-white p-2.5 rounded-xl border border-slate-200/80">
                        <span className="text-[10px] font-bold uppercase text-amber-800 block">
                          Official SMS Channel ({card.smsStatus})
                        </span>
                        <span className="font-mono text-[11px] text-slate-900">
                          {card.officialPhone}
                        </span>
                      </div>
                      {card.fdrId && (
                        <div className="flex justify-end pt-1">
                          <Link
                            to={`/fdrs/${card.fdrId}`}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-slate-900 text-white text-xs font-bold hover:bg-indigo-600 transition"
                          >
                            <span>Inspect FDR Workbench</span>
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Link>
                        </div>
                      )}
                    </div>
                  </StudioCard>
                );
              })}
            </div>
          )}

          {/* 5-CARDS-PER-PAGE PAGINATION BAR */}
          <div className="rounded-2xl border border-mono-lighter bg-white px-5 py-3.5 flex flex-col sm:flex-row items-center justify-between gap-3 shadow-sm">
            <div className="text-xs text-mono-gray">
              Showing{' '}
              <span className="font-bold text-mono-black">
                {filteredCardItems.length === 0
                  ? 0
                  : (currentCardPage - 1) * CARDS_PER_PAGE + 1}
              </span>{' '}
              to{' '}
              <span className="font-bold text-mono-black">
                {Math.min(currentCardPage * CARDS_PER_PAGE, filteredCardItems.length)}
              </span>{' '}
              of <span className="font-bold text-mono-black">{filteredCardItems.length}</span>{' '}
              combined cards (Page {currentCardPage} of {totalCardPages} • Strict 6 Cards/Page Limit)
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setCardPage((p) => Math.max(1, p - 1))}
                disabled={currentCardPage <= 1}
                className="px-3 py-1.5 rounded-lg border border-mono-lighter bg-white text-xs font-semibold text-mono-black hover:bg-neutral-50 disabled:opacity-40"
              >
                Previous
              </button>

              {Array.from({ length: Math.min(7, totalCardPages) }, (_, idx) => {
                let pageNum = idx + 1;
                if (totalCardPages > 7 && currentCardPage > 4) {
                  pageNum = Math.min(
                    totalCardPages - 6 + idx,
                    Math.max(1, currentCardPage - 3 + idx)
                  );
                }
                return (
                  <button
                    key={pageNum}
                    type="button"
                    onClick={() => setCardPage(pageNum)}
                    className={`h-8 w-8 rounded-lg text-xs font-bold border transition ${
                      currentCardPage === pageNum
                        ? 'bg-mono-black text-white border-mono-black'
                        : 'bg-white text-mono-dark border-mono-lighter hover:bg-neutral-50'
                    }`}
                  >
                    {pageNum}
                  </button>
                );
              })}

              <button
                type="button"
                onClick={() => setCardPage((p) => Math.min(totalCardPages, p + 1))}
                disabled={currentCardPage >= totalCardPages}
                className="px-3 py-1.5 rounded-lg border border-mono-lighter bg-white text-xs font-semibold text-mono-black hover:bg-neutral-50 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: Registered Automation Jobs */}
      {activeTab === 'jobs' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-xl border border-mono-lighter bg-white p-4 shadow-sm">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-100">
                  <Activity className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-[11px] font-medium text-mono-gray uppercase tracking-wider">
                    Engine State
                  </p>
                  <p className="text-sm font-bold text-mono-black">
                    {status?.state || 'RUNNING'}
                  </p>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-mono-lighter bg-white p-4 shadow-sm">
              <div className="flex items-center gap-3">
                <div className="p-2 rounded-lg bg-blue-50 text-blue-700 border border-blue-100">
                  <Layers className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-[11px] font-medium text-mono-gray uppercase tracking-wider">
                    Registered Jobs
                  </p>
                  <p className="text-sm font-bold text-mono-black">
                    {jobs.length} Active Automation Tasks
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-mono-lighter bg-white overflow-hidden shadow-sm">
            <div className="px-6 py-4 border-b border-mono-lighter bg-neutral-50/50 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-mono-black">
                  Scheduled Automation Engine Registry
                </h3>
                <p className="text-xs text-mono-gray">
                  Jobs operate autonomously on background daemon threads and dispatch Email & SMS
                  to respective institutions.
                </p>
              </div>
            </div>

            <div className="divide-y divide-mono-lighter">
              {jobs.map((job) => {
                const isRunning = runningJobId === job.job_id;
                return (
                  <div
                    key={job.job_id}
                    className="p-6 hover:bg-neutral-50/40 transition-smooth flex flex-col md:flex-row md:items-center justify-between gap-4"
                  >
                    <div className="space-y-1 max-w-2xl">
                      <div className="flex items-center gap-2.5">
                        <span className="text-sm font-bold text-mono-black">{job.name}</span>
                        <code className="text-[10px] bg-neutral-100 text-mono-dark px-1.5 py-0.5 rounded font-mono border border-mono-lighter">
                          {job.job_id}
                        </code>
                        {job.last_status && (
                          <span
                            className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                              job.last_status === 'SUCCESS'
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : job.last_status === 'FAILED'
                                ? 'bg-rose-50 text-rose-700 border border-rose-200'
                                : 'bg-zinc-100 text-zinc-700 border border-zinc-200'
                            }`}
                          >
                            Last: {job.last_status}
                          </span>
                        )}
                      </div>

                      <p className="text-xs text-mono-gray">
                        Trigger schedule:{' '}
                        <span className="font-medium text-mono-dark">{job.trigger}</span>
                        {job.next_run_time && (
                          <>
                            {' '}
                            • Next run:{' '}
                            <span className="font-mono text-mono-dark">
                              {new Date(job.next_run_time).toLocaleString()}
                            </span>
                          </>
                        )}
                      </p>
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      {canTrigger && (
                        <button
                          type="button"
                          onClick={() => handleRunJob(job.job_id)}
                          disabled={isRunning}
                          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-mono-black text-white text-xs font-semibold hover:bg-neutral-800 disabled:opacity-50 transition-smooth shadow-sm"
                        >
                          {isRunning ? (
                            <RotateCw className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <Play className="h-3.5 w-3.5 fill-current" />
                          )}
                          <span>{isRunning ? 'Executing...' : 'Run Now'}</span>
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: Execution Audit Trail */}
      {activeTab === 'history' && (
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-mono-lighter shadow-sm">
            <div className="flex items-center gap-3 w-full sm:w-auto">
              <Filter className="h-4 w-4 text-mono-gray shrink-0" />
              <select
                value={historyFilterJob}
                onChange={(e) => {
                  setHistoryFilterJob(e.target.value);
                  setHistoryPage(1);
                }}
                className="text-xs rounded-lg border border-mono-lighter bg-neutral-50 px-2.5 py-1.5 text-mono-black"
              >
                <option value="">All Automation Jobs</option>
                {jobs.map((j) => (
                  <option key={j.job_id} value={j.job_id}>
                    {j.name}
                  </option>
                ))}
              </select>

              <select
                value={historyFilterStatus}
                onChange={(e) => {
                  setHistoryFilterStatus(e.target.value);
                  setHistoryPage(1);
                }}
                className="text-xs rounded-lg border border-mono-lighter bg-neutral-50 px-2.5 py-1.5 text-mono-black"
              >
                <option value="">All Statuses</option>
                <option value="SUCCESS">SUCCESS</option>
                <option value="FAILED">FAILED</option>
                <option value="SKIPPED">SKIPPED</option>
              </select>
            </div>

            <div className="text-xs text-mono-gray">
              Showing {history.length} of {historyTotal} execution logs
            </div>
          </div>

          <div className="rounded-2xl border border-mono-lighter bg-white overflow-hidden shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-neutral-50/70 border-b border-mono-lighter text-mono-gray uppercase tracking-wider text-[10px]">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Job Name & ID</th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                    <th className="px-4 py-3 font-semibold">Started At</th>
                    <th className="px-4 py-3 font-semibold">Duration</th>
                    <th className="px-4 py-3 font-semibold">Items Scanned</th>
                    <th className="px-4 py-3 font-semibold">Processed</th>
                    <th className="px-4 py-3 font-semibold">Triggered By</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-mono-lighter text-mono-dark">
                  {loadingHistory ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-mono-gray">
                        Loading audit trail...
                      </td>
                    </tr>
                  ) : history.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-mono-gray">
                        No execution records found.
                      </td>
                    </tr>
                  ) : (
                    history.map((record) => (
                      <tr key={record.id} className="hover:bg-neutral-50/40">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-mono-black">{record.job_name}</div>
                          <code className="text-[10px] text-mono-gray font-mono">
                            {record.job_id}
                          </code>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                              record.status === 'SUCCESS'
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : record.status === 'FAILED'
                                ? 'bg-rose-50 text-rose-700 border border-rose-200'
                                : 'bg-amber-50 text-amber-700 border border-amber-200'
                            }`}
                          >
                            {record.status === 'SUCCESS' && <CheckCircle2 className="h-3 w-3" />}
                            {record.status === 'FAILED' && <XCircle className="h-3 w-3" />}
                            <span>{record.status}</span>
                          </span>
                        </td>
                        <td className="px-4 py-3 font-mono text-[11px]">
                          {new Date(record.started_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-3 font-mono text-[11px]">
                          {record.duration_ms !== null && record.duration_ms !== undefined
                            ? `${record.duration_ms} ms`
                            : '-'}
                        </td>
                        <td className="px-4 py-3 font-semibold">{record.items_scanned}</td>
                        <td className="px-4 py-3 font-semibold text-emerald-700">
                          {record.items_processed}
                        </td>
                        <td className="px-4 py-3 text-mono-gray text-[11px]">
                          {record.triggered_by}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* MODAL: + Schedule / Trigger Official Email & SMS to Respective Institute */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-mono-lighter shadow-2xl max-w-lg w-full overflow-hidden">
            <div className="px-6 py-4 bg-[#131314] text-white flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <Send className="h-4 w-4 text-[#8ab4f8]" />
                <h3 className="text-sm font-bold">
                  Trigger Official Email & SMS to Respective Institute
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="text-xs text-zinc-400 hover:text-white"
              >
                Close
              </button>
            </div>

            <div className="p-6 space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-mono-black mb-1.5">
                  Select FDR Instrument & Respective Educational Institution
                </label>
                <select
                  value={modalFdrId}
                  onChange={(e) => setModalFdrId(e.target.value)}
                  className="w-full rounded-xl border border-mono-lighter bg-neutral-50 px-3 py-2 text-xs text-mono-black"
                >
                  {(maturitiesData?.items || []).map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.reference_number} — {item.institution_name} ({item.official_email} /{' '}
                      {item.official_phone})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-mono-black mb-1.5">
                  Official Notification Event Type
                </label>
                <select
                  value={modalEventType}
                  onChange={(e) => setModalEventType(e.target.value)}
                  className="w-full rounded-xl border border-mono-lighter bg-neutral-50 px-3 py-2 text-xs text-mono-black"
                >
                  <option value="MATURITY_AND_EVENT_SCHEDULE">
                    Maturity & Scheduled Event Notification (Email + SMS)
                  </option>
                  <option value="URGENT_RENEWAL_MANDATE">
                    Urgent AICTE FDR Renewal Mandate (Email + SMS)
                  </option>
                  <option value="OVERDUE_COMPLIANCE_ESCALATION">
                    Overdue Compliance Escalation Notice (Email + SMS)
                  </option>
                </select>
              </div>

              <div>
                <label className="block font-semibold text-mono-black mb-1.5">
                  Official Communication Remarks (Optional)
                </label>
                <textarea
                  rows={3}
                  value={modalCustomNote}
                  onChange={(e) => setModalCustomNote(e.target.value)}
                  placeholder="Enter official directive for the institution Registrar / Principal..."
                  className="w-full rounded-xl border border-mono-lighter bg-neutral-50 p-3 text-xs text-mono-black"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-xl border border-mono-lighter text-xs font-semibold text-mono-dark hover:bg-neutral-50"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={() =>
                    handleTriggerOfficialAlert(modalFdrId, modalEventType, modalCustomNote)
                  }
                  disabled={!modalFdrId || triggeringFdrId !== null}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-mono-black text-white text-xs font-semibold hover:bg-neutral-800 disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" />
                  <span>
                    {triggeringFdrId ? 'Dispatching...' : 'Dispatch Official Email & SMS'}
                  </span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
