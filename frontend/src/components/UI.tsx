import React from 'react';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';

export const SourceBadge: React.FC<{ source?: string | null; className?: string }> = ({
  source = 'simulated',
  className = '',
}) => {
  const s = (source || 'simulated').toLowerCase();
  const styles =
    s === 'manual'
      ? 'bg-sky-500/15 text-sky-300 border-sky-500/30'
      : s === 'vision_cv' || s === 'video_calibrated'
      ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
      : s === 'video_uncalibrated'
      ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
      : 'bg-purple-500/15 text-purple-300 border-purple-500/30';

  const label =
    s === 'video_calibrated'
      ? 'CV Calibrated'
      : s === 'video_uncalibrated'
      ? 'CV Uncalibrated'
      : s === 'vision_cv'
      ? 'CV Analyzed'
      : s === 'manual'
      ? 'Manual Entry'
      : 'Simulated';

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide ${styles} ${className}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {label}
    </span>
  );
};

export const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => {
  const s = severity.toLowerCase();
  const map: Record<string, string> = {
    critical: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    severe: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    high: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    warning: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    moderate: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    medium: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    low: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
    minor: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
    info: 'bg-slate-500/15 text-slate-300 border-slate-500/40',
    optimal: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    none: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    overdue: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    scheduled: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40',
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${
        map[s] || map.info
      }`}
    >
      {severity}
    </span>
  );
};

export const HealthRadialGauge: React.FC<{
  score: number | null | undefined;
  category?: string;
  size?: number;
}> = ({ score, category = 'Insufficient Data', size = 164 }) => {
  const stroke = 12;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const pct = score !== null && score !== undefined ? Math.max(0, Math.min(100, score)) : 0;
  const dashOffset = circumference - (pct / 100) * circumference;

  const color =
    score === null || score === undefined
      ? '#475569'
      : score >= 90
      ? '#10B981'
      : score >= 75
      ? '#00D4FF'
      : score >= 50
      ? '#F59E0B'
      : '#EF4444';

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#1E293B"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          style={{ transition: 'stroke-dashoffset 0.7s ease, stroke 0.4s ease' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center px-2">
        <span className="font-mono text-3xl font-bold tracking-tight" style={{ color }}>
          {score !== null && score !== undefined ? Math.round(score) : '—'}
        </span>
        <span className="text-[11px] text-slate-400 font-medium">/ 100</span>
        <span className="mt-1 text-[11px] font-semibold uppercase tracking-wide text-slate-200">
          {category}
        </span>
      </div>
    </div>
  );
};

export const NoticeBanner: React.FC<{
  tone?: 'info' | 'warning' | 'danger' | 'success';
  title?: string;
  children: React.ReactNode;
}> = ({ tone = 'info', title, children }) => {
  const styles = {
    info: 'border-cyan-500/30 bg-cyan-500/10 text-cyan-100',
    warning: 'border-amber-500/30 bg-amber-500/10 text-amber-100',
    danger: 'border-rose-500/30 bg-rose-500/10 text-rose-100',
    success: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-100',
  }[tone];

  const Icon =
    tone === 'warning'
      ? AlertTriangle
      : tone === 'danger'
      ? ShieldAlert
      : tone === 'success'
      ? CheckCircle2
      : Info;

  return (
    <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-xs leading-relaxed ${styles}`}>
      <Icon className="h-4 w-4 shrink-0 mt-0.5 opacity-90" />
      <div>
        {title && <p className="font-semibold mb-0.5">{title}</p>}
        <div className="opacity-90">{children}</div>
      </div>
    </div>
  );
};

export const PageHeader: React.FC<{
  title: string;
  subtitle: string;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
}> = ({ title, subtitle, badge, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-6">
    <div>
      <div className="flex items-center gap-2.5 flex-wrap">
        <h1 className="text-2xl font-bold tracking-tight text-white">{title}</h1>
        {badge}
      </div>
      <p className="text-sm text-slate-400 mt-1">{subtitle}</p>
    </div>
    {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-700/80 bg-slate-900/30 px-6 py-12 text-center">
    <p className="text-base font-semibold text-slate-200">{title}</p>
    <p className="mt-1.5 max-w-md text-xs text-slate-400 leading-relaxed">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);
