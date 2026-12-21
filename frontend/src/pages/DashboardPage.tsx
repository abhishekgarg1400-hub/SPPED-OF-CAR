import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BatteryCharging,
  CircleDot,
  Cpu,
  Droplets,
  Flame,
  Gauge,
  Minus,
  Plus,
  RefreshCw,
  ScanEye,
  Sparkles,
  Wrench,
  Zap,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiFetch, downloadPdf } from '../lib/api';
import { EmptyState, SeverityBadge, SourceBadge } from '../components/UI';

/* Fine radial tick-mark gauge matching the sleek "VOLTAGE" card in the reference */
const TickArcGauge: React.FC<{ value: number; max: number; unit: string; display: string }> = ({
  value,
  max,
  unit,
  display,
}) => {
  const ticks = 21;
  const activeCount = Math.round((Math.max(0, Math.min(max, value)) / max) * ticks);
  return (
    <div className="flex flex-col items-center justify-between h-full">
      <div className="flex items-center justify-center h-7 w-7 rounded-full bg-[#5C8DFF]/15 text-[#6B97FF]">
        <Zap className="h-3.5 w-3.5" />
      </div>
      <svg viewBox="0 0 120 68" className="w-full max-w-[130px] mt-1">
        {Array.from({ length: ticks }).map((_, i) => {
          const angle = Math.PI + (i / (ticks - 1)) * Math.PI;
          const x1 = 60 + Math.cos(angle) * 40;
          const y1 = 60 + Math.sin(angle) * 40;
          const x2 = 60 + Math.cos(angle) * 51;
          const y2 = 60 + Math.sin(angle) * 51;
          const active = i < activeCount;
          return (
            <line
              key={i}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              stroke={active ? '#6B97FF' : 'rgba(148,163,184,0.2)'}
              strokeWidth={active ? 2.4 : 1.6}
              strokeLinecap="round"
            />
          );
        })}
      </svg>
      <div className="text-center -mt-3">
        <p className="font-mono text-2xl font-bold text-white leading-none">{display}</p>
        <p className="text-[11px] text-slate-400 mt-1">{unit}</p>
      </div>
    </div>
  );
};

/* Vertical glowing capsule bar matching the "CAR ELECTRONICS" widget in the reference */
const SubsystemCapsule: React.FC<{
  to: string;
  label: string;
  score: number | null | undefined;
}> = ({ to, label, score }) => {
  const hasData = score !== null && score !== undefined;
  const isIssue = hasData && score < 75;
  const heightPct = hasData ? Math.max(22, Math.min(100, score)) : 32;

  return (
    <Link
      to={to}
      className="group flex flex-col items-center gap-2 z-10 hover:-translate-y-1 transition-transform"
      title={`${label}: ${hasData ? `${score.toFixed(0)}/100` : 'Insufficient Data'}`}
    >
      <div className="relative h-24 w-4 rounded-full bg-[#121623] border border-white/[0.06] flex items-end p-0.5 overflow-hidden">
        <div
          className={`w-full rounded-full transition-all duration-700 ${
            !hasData
              ? 'bg-slate-600/50'
              : isIssue
              ? 'bg-gradient-to-t from-[#E65A1A] to-[#FF9B5A] shadow-[0_0_16px_rgba(255,122,48,0.7)]'
              : 'bg-gradient-to-t from-[#3E6EF5] to-[#8CB4FF] shadow-[0_0_14px_rgba(92,141,255,0.6)]'
          }`}
          style={{ height: `${heightPct}%` }}
        />
      </div>
      <div className="h-5 flex items-center justify-center">
        {isIssue ? (
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white text-[#E65A1A] shadow-md">
            <AlertTriangle className="h-3 w-3" />
          </span>
        ) : (
          <span className="text-[10px] font-mono text-slate-400">
            {hasData ? `${Math.round(score)}` : 'N/A'}
          </span>
        )}
      </div>
      <span className="text-[10px] font-medium uppercase tracking-wider text-slate-400 group-hover:text-white">
        {label}
      </span>
    </Link>
  );
};

export const DashboardPage: React.FC = () => {
  const { selectedVehicleId, refreshAlertsCount, refreshVehicles } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [zoom, setZoom] = useState(1.04);
  const [actionError, setActionError] = useState('');

  const load = async () => {
    setLoading(true);
    try {
      const q = selectedVehicleId ? `?vehicle_id=${selectedVehicleId}` : '';
      const res = await apiFetch(`/api/dashboard${q}`);
      setData(res);
    } catch (err: any) {
      setActionError(err.message || 'Unable to load dashboard data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedVehicleId]);

  const handleAnalyze = async (scenario = 'normal') => {
    if (!selectedVehicleId) return;
    setAnalyzing(true);
    setActionError('');
    try {
      await apiFetch(`/api/engine/simulate?vehicle_id=${selectedVehicleId}&scenario=${scenario}`, {
        method: 'POST',
      });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } catch (err: any) {
      setActionError(err.message || 'Simulation request failed.');
    } finally {
      setTimeout(() => setAnalyzing(false), 350);
    }
  };

  const handlePdf = async () => {
    if (!selectedVehicleId || !data?.selected_vehicle) return;
    setActionError('');
    try {
      await downloadPdf(
        selectedVehicleId,
        `AutoGuard_${data.selected_vehicle.license_plate}_Health_Report.pdf`
      );
    } catch (err: any) {
      setActionError(err.message || 'Failed to download PDF report.');
    }
  };

  if (loading && !data) {
    return (
      <div className="flex items-center justify-center h-72 text-slate-400 text-sm">
        Loading diagnostic cockpit...
      </div>
    );
  }

  if (!data || !data.selected_vehicle) {
    return (
      <EmptyState
        title="No Vehicles Registered Yet"
        description="Register your first vehicle to launch the AutoGuard AI diagnostic stage, analyze telemetry, and generate PDF health reports."
        action={
          <Link to="/vehicles" className="ag-btn-primary">
            Register First Vehicle
          </Link>
        }
      />
    );
  }

  const h = data.latest_health;
  const tyre = data.latest_tyre;
  const oil = data.latest_oil;
  const eng = data.latest_engine;
  const v = data.selected_vehicle;

  const hasTyreIssue = tyre && tyre.overall_status !== 'optimal';
  const hasEngineIssue = (eng && eng.anomaly_flag) || data.active_dtcs.length > 0;
  const oilPct = oil?.oil_level_pct ?? 0;

  return (
    <div className="space-y-5">
      {actionError && (
        <div className="rounded-2xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          {actionError}
        </div>
      )}
      {/* ================= HERO DIAGNOSTIC STAGE (Exact Behance Composition) ================= */}
      <div className="ag-card-hud">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          {/* LEFT: Clean DIAGNOSTIC headline + status list + AI Analyzes button */}
          <div className="lg:col-span-5 space-y-6 z-10">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <SourceBadge source={eng?.source || 'simulated'} />
                <span className="text-[11px] font-mono text-slate-400">
                  {v.license_plate} · {v.odometer_km.toLocaleString()} km
                </span>
              </div>
              <h1 className="text-4xl sm:text-5xl font-light tracking-[0.06em] text-white uppercase leading-none">
                Diagnostic
              </h1>
            </div>

            {/* Clean Diagnostic Checklist Rows */}
            <div className="space-y-3 max-w-md">
              {/* Row 1: Engine Status */}
              <Link
                to="/diagnostics"
                className="flex items-center gap-4 px-2 py-1.5 rounded-xl hover:bg-white/[0.04] transition-colors"
              >
                <span className="font-mono text-xs text-slate-400 w-10">
                  {h?.engine_score !== null && h?.engine_score !== undefined
                    ? `${Math.round(h.engine_score)}%`
                    : '—'}
                </span>
                <span className="text-xs font-medium tracking-[0.14em] uppercase text-slate-200">
                  {hasEngineIssue ? 'Engine Check Needed' : 'Engine Healthy'}
                </span>
              </Link>

              {/* Row 2: Highlighted Issue Pill + inline "✦ AI Report" button */}
              <div className="flex items-center justify-between gap-3 rounded-full bg-[#262B3D]/95 border border-white/[0.08] px-4 py-2.5 shadow-inner">
                <div className="flex items-center gap-2.5 min-w-0">
                  <AlertTriangle
                    className={`h-4 w-4 shrink-0 ${
                      hasTyreIssue || hasEngineIssue ? 'text-[#FF7A30]' : 'text-emerald-400'
                    }`}
                  />
                  <span className="text-xs font-semibold tracking-[0.1em] uppercase text-slate-100 truncate">
                    {hasTyreIssue
                      ? 'Tyre Pressure Issue'
                      : hasEngineIssue
                      ? `DTC ${data.active_dtcs[0]?.code || 'Alert'}`
                      : oil?.status === 'low' || oil?.status === 'critical'
                      ? 'Oil Level Low'
                      : 'All Systems Nominal'}
                  </span>
                </div>
                <button
                  onClick={handlePdf}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#7AA6FF] hover:text-white transition-colors whitespace-nowrap"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  AI Report
                </button>
              </div>

              {/* Row 3: Oil & Battery Status */}
              <Link
                to="/oil"
                className="flex items-center gap-4 px-2 py-1.5 rounded-xl hover:bg-white/[0.04] transition-colors"
              >
                <span className="font-mono text-xs text-slate-400 w-10">
                  {oil ? `${Math.round(oil.oil_level_pct)}%` : 'DONE'}
                </span>
                <span className="text-xs font-medium tracking-[0.14em] uppercase text-slate-300">
                  Oil &amp; Battery Status
                </span>
              </Link>
            </div>

            {/* Signature Blue Gradient "AI Analyzes" Button + Quick Demo Trigger Pills */}
            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                onClick={() => handleAnalyze('normal')}
                disabled={analyzing}
                className="ag-btn-primary min-w-[190px] justify-between px-6 py-3"
              >
                <span>{analyzing ? 'Analyzing...' : 'AI Analyzes'}</span>
                <RefreshCw className={`h-4 w-4 ${analyzing ? 'animate-spin' : ''}`} />
              </button>
              <button
                onClick={() => handleAnalyze('low_tyre')}
                disabled={analyzing}
                className="ag-btn-secondary"
              >
                Low Tyre Demo
              </button>
              <button
                onClick={() => handleAnalyze('overheat')}
                disabled={analyzing}
                className="ag-btn-secondary"
              >
                Overheat Demo
              </button>
            </div>
          </div>

          {/* RIGHT: Floating 3D Vehicle with Dotted Floor + Soft Blue Hood Glow + Circular Icon Pins */}
          <div className="lg:col-span-7 relative min-h-[290px] sm:min-h-[340px] flex items-center justify-center">
            {/* Subtle concentric dot-grid floor */}
            <div className="pointer-events-none absolute inset-0 diagnostic-dot-floor" />

            {/* Vehicle Image */}
            <div
              className="relative w-full max-w-[660px] transition-transform duration-300"
              style={{ transform: `scale(${zoom})` }}
            >
              <img
                src="/hero-car.jpg"
                alt="AutoGuard AI Diagnostic Vehicle"
                className="w-full h-auto block select-none rounded-2xl mix-blend-lighten opacity-95"
                style={{
                  maskImage:
                    'radial-gradient(ellipse 84% 78% at 52% 52%, black 58%, transparent 100%)',
                  WebkitMaskImage:
                    'radial-gradient(ellipse 84% 78% at 52% 52%, black 58%, transparent 100%)',
                }}
              />

              {/* Soft Electric-Blue X-Ray Glow Over Engine / Hood (signature focal point!) */}
              <div
                className="pointer-events-none absolute left-[24%] top-[44%] h-[22%] w-[24%] rounded-full blur-2xl animate-scan-beam"
                style={{
                  background:
                    'radial-gradient(circle, rgba(92,141,255,0.62) 0%, rgba(92,141,255,0.08) 70%, transparent 100%)',
                }}
              />

              {/* Pin 1: Glowing Blue Engine Circle (matching reference!) */}
              <Link
                to="/diagnostics"
                title={`Engine Diagnostics — ${eng ? `${eng.coolant_temp_c.toFixed(1)} °C` : 'Open'}`}
                className="group absolute left-[34%] top-[42%] -translate-x-1/2 -translate-y-1/2 flex h-11 w-11 items-center justify-center rounded-full bg-[#5C8DFF] text-white shadow-[0_0_28px_rgba(92,141,255,0.75)] ring-4 ring-[#5C8DFF]/25 hover:scale-110 transition-transform"
              >
                <Cpu className="h-5 w-5" />
                <span className="pointer-events-none opacity-0 group-hover:opacity-100 absolute -top-9 whitespace-nowrap rounded-lg bg-[#111522] border border-white/10 px-2.5 py-1 text-[11px] font-mono text-white transition-opacity">
                  Engine {eng ? `${eng.coolant_temp_c.toFixed(0)}°C` : 'N/A'}
                </span>
              </Link>

              {/* Pin 2: Crisp White Battery / Oil Circle */}
              <Link
                to="/oil"
                title={`Engine Oil & Battery — ${oil ? `${Math.round(oil.oil_level_pct)}%` : 'Open'}`}
                className="group absolute left-[57%] top-[73%] -translate-x-1/2 -translate-y-1/2 flex h-10 w-10 items-center justify-center rounded-full bg-white text-[#151926] shadow-[0_8px_24px_rgba(0,0,0,0.45)] hover:scale-110 transition-transform"
              >
                <BatteryCharging className="h-4 w-4" />
                <span className="pointer-events-none opacity-0 group-hover:opacity-100 absolute -bottom-8 whitespace-nowrap rounded-lg bg-[#111522] border border-white/10 px-2.5 py-1 text-[11px] font-mono text-white transition-opacity">
                  Oil {oil ? `${Math.round(oil.oil_level_pct)}%` : 'N/A'}
                </span>
              </Link>

              {/* Pin 3: Crisp White Rear Tyre Circle + Small Orange Warning Triangle! */}
              <Link
                to="/tyres"
                title={`Tyre Pressure — FL ${tyre?.front_left_psi ?? '—'} PSI`}
                className="group absolute left-[82%] top-[47%] -translate-x-1/2 -translate-y-1/2 flex h-11 w-11 items-center justify-center rounded-full bg-white text-[#151926] shadow-[0_8px_24px_rgba(0,0,0,0.45)] hover:scale-110 transition-transform"
              >
                <CircleDot className="h-5 w-5" />
                {hasTyreIssue && (
                  <span className="absolute -top-1 -right-1 flex h-5 w-5 items-center justify-center rounded-full bg-[#FF7A30] text-white ring-2 ring-[#151926]">
                    <AlertTriangle className="h-3 w-3" />
                  </span>
                )}
                <span className="pointer-events-none opacity-0 group-hover:opacity-100 absolute -top-9 whitespace-nowrap rounded-lg bg-[#111522] border border-white/10 px-2.5 py-1 text-[11px] font-mono text-white transition-opacity">
                  Tyres {tyre ? `${tyre.front_left_psi.toFixed(1)} PSI` : 'N/A'}
                </span>
              </Link>
            </div>

            {/* + / - Zoom Controls on Far Right (matching reference!) */}
            <div className="hidden sm:flex flex-col gap-2 absolute right-0 bottom-3 z-10">
              <button
                onClick={() => setZoom((z) => Math.min(1.22, +(z + 0.08).toFixed(2)))}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-[#24293B]/90 border border-white/10 text-slate-300 hover:text-white hover:border-[#5C8DFF]/50"
                title="Zoom in"
              >
                <Plus className="h-4 w-4" />
              </button>
              <button
                onClick={() => setZoom((z) => Math.max(0.92, +(z - 0.08).toFixed(2)))}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-[#24293B]/90 border border-white/10 text-slate-300 hover:text-white hover:border-[#5C8DFF]/50"
                title="Zoom out"
              >
                <Minus className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* ================= BOTTOM 4-WIDGET BENTO ROW (Exact Behance Match!) ================= */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-5">
        {/* 1. CAR SUBSYSTEMS (5 Glowing Vertical Capsules connected by faint wave) */}
        <div className="ag-card md:col-span-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-300">
              Car Electronics &amp; Health
            </h2>
            <Link to="/health" className="text-[11px] text-[#6B97FF] hover:underline">
              Score Audit →
            </Link>
          </div>
          <div className="relative flex items-end justify-around px-2 pt-2 pb-1">
            {/* Subtle dashed connecting arc line */}
            <svg
              className="pointer-events-none absolute inset-x-4 top-8 h-12 w-[calc(100%-2rem)]"
              viewBox="0 0 360 48"
              preserveAspectRatio="none"
            >
              <path
                d="M0 30 Q60 12 120 26 T240 22 T360 30"
                fill="none"
                stroke="rgba(148,163,184,0.18)"
                strokeWidth="1.5"
                strokeDasharray="4 5"
              />
            </svg>
            <SubsystemCapsule to="/diagnostics" label="Engine" score={h?.engine_score} />
            <SubsystemCapsule to="/tyres" label="Tyres" score={h?.tyre_score} />
            <SubsystemCapsule to="/oil" label="Oil" score={h?.oil_score} />
            <SubsystemCapsule to="/damage" label="Exterior" score={h?.exterior_score} />
            <SubsystemCapsule to="/maintenance" label="Service" score={h?.maintenance_score} />
          </div>
        </div>

        {/* 2. OVERALL HEALTH / OIL (Huge crisp percentage readout!) */}
        <div className="ag-card md:col-span-3 flex flex-col justify-between overflow-hidden">
          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-300">
                Health Score
              </h2>
              <p className="text-[11px] text-slate-500 mt-1">
                {h?.category || 'Insufficient Data'}
              </p>
            </div>
            <p className="font-mono text-4xl sm:text-5xl font-light text-white tracking-tight leading-none">
              {h?.overall_score !== null && h?.overall_score !== undefined
                ? `${Math.round(h.overall_score)}%`
                : '—'}
            </p>
          </div>
          <div className="mt-5 space-y-2">
            <div className="flex items-center justify-between text-[11px] text-slate-400">
              <span className="flex items-center gap-1.5">
                <Droplets className="h-3.5 w-3.5 text-[#6B97FF]" />
                Oil Level (sim)
              </span>
              <span className="font-mono text-slate-200">{oil ? `${Math.round(oilPct)}%` : '—'}</span>
            </div>
            <div className="h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#5C8DFF] to-[#87B1FF] transition-all duration-700"
                style={{ width: `${Math.max(4, Math.min(100, oilPct))}%` }}
              />
            </div>
            <p className="text-[10px] font-mono text-slate-500">
              {h ? `${Math.round(h.data_completeness_pct)}% data completeness` : 'Run AI Analyzes'}
            </p>
          </div>
        </div>

        {/* 3. VOLTAGE (Fine tick-mark arc gauge matching reference!) */}
        <div className="ag-card md:col-span-2 flex flex-col">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-300 text-center mb-2">
            Voltage
          </h2>
          <TickArcGauge
            value={eng?.battery_voltage ?? 13.8}
            max={16}
            unit="Volts (sim)"
            display={eng?.battery_voltage ? eng.battery_voltage.toFixed(1) : '—'}
          />
        </div>

        {/* 4. MOTOR / RPM (Minimal glowing blue sine wave matching reference!) */}
        <div className="ag-card md:col-span-2 flex flex-col justify-between items-center text-center">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-300">
            Motor
          </h2>
          <div className="my-2">
            <p className="text-[11px] text-slate-400">Rpm</p>
            <p className="font-mono text-3xl font-bold text-white leading-tight">
              {eng ? Math.round(eng.rpm) : '—'}
            </p>
            <p className="text-[10px] font-mono text-[#6B97FF] mt-0.5">
              {eng ? `${eng.vehicle_speed_kmh.toFixed(0)} km/h` : '0 km/h'}
            </p>
          </div>
          <svg viewBox="0 0 110 34" className="w-full h-8">
            <path
              d="M4 18 Q20 2 38 18 T72 18 T106 16"
              fill="none"
              stroke="#6B97FF"
              strokeWidth="2.2"
              strokeLinecap="round"
              style={{ filter: 'drop-shadow(0 0 6px rgba(107,151,255,0.65))' }}
            />
            <circle cx="94" cy="18" r="2.8" fill="#8CB4FF" />
          </svg>
        </div>
      </div>

      {/* ================= QUICK AI LAUNCH + TELEMETRY ANALYTICS ================= */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="ag-card lg:col-span-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300 flex items-center gap-2">
              <Activity className="h-4 w-4 text-[#6B97FF]" />
              Health Score Trajectory
            </h2>
            <span className="text-[11px] font-mono text-slate-500">0–100</span>
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.health_history}>
                <defs>
                  <linearGradient id="bhHealthGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#5C8DFF" stopOpacity={0.38} />
                    <stop offset="100%" stopColor="#5C8DFF" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="date" tick={{ fill: '#64748B', fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fill: '#64748B', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#151926',
                    borderColor: 'rgba(92,141,255,0.4)',
                    borderRadius: '14px',
                    fontSize: '12px',
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="overall"
                  name="Overall Score"
                  stroke="#6B97FF"
                  strokeWidth={2.4}
                  fill="url(#bhHealthGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="ag-card lg:col-span-4">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
              Speed &amp; Thermal Trend
            </h2>
            <SourceBadge source="simulated" />
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.telemetry_history}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="time" tick={{ fill: '#64748B', fontSize: 10 }} />
                <YAxis tick={{ fill: '#64748B', fontSize: 10 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#151926',
                    borderColor: 'rgba(255,255,255,0.1)',
                    borderRadius: '14px',
                    fontSize: '12px',
                  }}
                />
                <Line type="monotone" dataKey="speed" name="Speed (km/h)" stroke="#6B97FF" strokeWidth={2.2} dot={false} />
                <Line type="monotone" dataKey="coolant" name="Coolant (°C)" stroke="#FF7A30" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Quick CV Modules Launcher */}
        <div className="ag-card lg:col-span-3 flex flex-col justify-between gap-3">
          <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
            AI Vision Modules
          </h2>
          <Link
            to="/speed"
            className="flex items-center gap-3 rounded-2xl bg-[#222638]/80 border border-white/[0.06] p-3.5 hover:border-[#5C8DFF]/50 transition-colors"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#5C8DFF]/20 text-[#6B97FF]">
              <Gauge className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-semibold text-white">CV Speed Detection</p>
              <p className="text-[10px] text-slate-400 truncate">
                {data.latest_speed_session
                  ? `${data.latest_speed_session.vehicles_detected} tracked · ${data.latest_speed_session.overspeed_count} overspeed`
                  : 'Open video calibration'}
              </p>
            </div>
          </Link>

          <Link
            to="/damage"
            className="flex items-center gap-3 rounded-2xl bg-[#222638]/80 border border-white/[0.06] p-3.5 hover:border-[#FF7A30]/50 transition-colors"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#FF7A30]/20 text-[#FF9B5A]">
              <ScanEye className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-semibold text-white">Exterior Damage AI</p>
              <p className="text-[10px] text-slate-400 truncate">
                {data.latest_damage
                  ? `${data.latest_damage.part_name} · ${data.latest_damage.damage_count} found`
                  : 'Upload car image'}
              </p>
            </div>
          </Link>

          <button
            onClick={() => handleAnalyze('overspeed')}
            disabled={analyzing}
            className="ag-btn-secondary w-full justify-center py-2.5"
          >
            <Flame className="h-3.5 w-3.5 text-[#FF7A30]" />
            Simulate Overspeed Alert
          </button>
        </div>
      </div>

      {/* ================= ALERTS & MAINTENANCE ================= */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="ag-card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
              Recent Alerts
            </h2>
            <Link to="/alerts" className="text-[11px] text-[#6B97FF] hover:underline">
              View all →
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.recent_alerts.length === 0 ? (
              <p className="text-xs text-slate-400 py-6 text-center">No active alerts.</p>
            ) : (
              data.recent_alerts.slice(0, 4).map((a: any) => (
                <div
                  key={a.id}
                  className="flex items-start justify-between gap-3 rounded-2xl bg-[#151926] border border-white/[0.05] p-3"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-white truncate">{a.title}</p>
                    <p className="text-[11px] text-slate-400 mt-0.5 line-clamp-1">{a.message}</p>
                  </div>
                  <SeverityBadge severity={a.severity} />
                </div>
              ))
            )}
          </div>
        </div>

        <div className="ag-card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300 flex items-center gap-2">
              <Wrench className="h-3.5 w-3.5 text-[#6B97FF]" />
              Maintenance Schedule
            </h2>
            <Link to="/maintenance" className="text-[11px] text-[#6B97FF] hover:underline">
              Manage →
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.maintenance_reminders.length === 0 ? (
              <p className="text-xs text-slate-400 py-6 text-center">No maintenance logs yet.</p>
            ) : (
              data.maintenance_reminders.slice(0, 4).map((m: any) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between rounded-2xl bg-[#151926] border border-white/[0.05] p-3"
                >
                  <div>
                    <p className="text-xs font-semibold text-white">{m.service_type}</p>
                    <p className="text-[11px] font-mono text-slate-400 mt-0.5">
                      {m.odometer_km.toLocaleString()} km
                      {m.next_due_km ? ` · Due ${m.next_due_km.toLocaleString()} km` : ''}
                    </p>
                  </div>
                  <SeverityBadge severity={m.status} />
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
