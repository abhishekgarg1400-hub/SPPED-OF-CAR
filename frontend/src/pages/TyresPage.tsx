import React, { useEffect, useState } from 'react';
import { CircleDot, Save, Zap } from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { NoticeBanner, PageHeader, SeverityBadge, SourceBadge } from '../components/UI';

export const TyresPage: React.FC = () => {
  const { selectedVehicleId, refreshAlertsCount, refreshVehicles } = useAuth();
  const [data, setData] = useState<any>(null);
  const [form, setForm] = useState({ fl: 33, fr: 33, rl: 33, rr: 33, notes: '' });
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!selectedVehicleId) return;
    const res = await apiFetch(`/api/tyres?vehicle_id=${selectedVehicleId}`);
    setData(res);
    if (res.latest) {
      setForm({
        fl: res.latest.front_left_psi,
        fr: res.latest.front_right_psi,
        rl: res.latest.rear_left_psi,
        rr: res.latest.rear_right_psi,
        notes: '',
      });
    }
  };

  useEffect(() => {
    load();
  }, [selectedVehicleId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedVehicleId) return;
    setBusy(true);
    try {
      await apiFetch('/api/tyres', {
        method: 'POST',
        body: JSON.stringify({
          vehicle_id: selectedVehicleId,
          front_left_psi: Number(form.fl),
          front_right_psi: Number(form.fr),
          rear_left_psi: Number(form.rl),
          rear_right_psi: Number(form.rr),
          source: 'manual',
          notes: form.notes || 'Manual entry',
        }),
      });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const handleSimulate = async (scenario: 'normal' | 'low' | 'high') => {
    if (!selectedVehicleId) return;
    setBusy(true);
    try {
      await apiFetch(`/api/tyres/simulate?vehicle_id=${selectedVehicleId}&scenario=${scenario}`, {
        method: 'POST',
      });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const latest = data?.latest;
  const pmin = data?.recommended_psi_min ?? 30;
  const pmax = data?.recommended_psi_max ?? 35;

  const badgeTone = (status?: string) =>
    status === 'critical'
      ? { ring: '#EF4444', bg: 'bg-rose-500/15 border-rose-500/50 text-rose-300' }
      : status === 'warning'
      ? { ring: '#F59E0B', bg: 'bg-amber-500/15 border-amber-500/50 text-amber-300' }
      : { ring: '#10B981', bg: 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300' };

  const chartData = (data?.history || []).map((r: any) => ({
    time: new Date(r.recorded_at).toLocaleDateString(),
    FL: r.front_left_psi,
    FR: r.front_right_psi,
    RL: r.rear_left_psi,
    RR: r.rear_right_psi,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Smart Tyre Pressure Simulator"
        subtitle={`Individual four-wheel PSI monitoring with recommended range ${pmin}–${pmax} PSI.`}
        badge={<SourceBadge source={latest?.source || 'simulated'} />}
        actions={
          <>
            <button disabled={busy} onClick={() => handleSimulate('normal')} className="ag-btn-secondary text-xs py-2">
              <Zap className="h-3.5 w-3.5 text-emerald-400" /> Normal
            </button>
            <button disabled={busy} onClick={() => handleSimulate('low')} className="ag-btn-secondary text-xs py-2 border-rose-500/30">
              Simulate Low FL
            </button>
            <button disabled={busy} onClick={() => handleSimulate('high')} className="ag-btn-secondary text-xs py-2 border-amber-500/30">
              Simulate High Rear
            </button>
          </>
        }
      />

      <NoticeBanner tone="info" title="Simulated / Manual Data Provenance">
        No physical TPMS hardware is required. Pressure values are either software-simulated for alert testing or
        entered manually using a standard tyre gauge.
      </NoticeBanner>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Top-down SVG Chassis View */}
        <div className="ag-card lg:col-span-6 flex flex-col items-center justify-center py-8">
          <h2 className="text-sm font-semibold text-white mb-6 self-start flex items-center gap-2">
            <CircleDot className="h-4 w-4 text-cyan-400" />
            Live Four-Wheel Schematic
          </h2>
          {latest ? (
            <div className="relative w-full max-w-[360px] h-[280px] flex items-center justify-center">
              {/* SVG Car Body */}
              <svg viewBox="0 0 180 300" className="h-full drop-shadow-[0_0_24px_rgba(0,212,255,0.12)]">
                <rect x="38" y="18" width="104" height="264" rx="34" fill="#111827" stroke="#334155" strokeWidth="3" />
                <path d="M52 72 Q90 52 128 72 L120 120 L60 120 Z" fill="#0F172A" stroke="#1E293B" strokeWidth="2" />
                <path d="M56 218 L124 218 L120 250 Q90 264 60 250 Z" fill="#0F172A" stroke="#1E293B" strokeWidth="2" />
                <rect x="52" y="128" width="76" height="82" rx="10" fill="#0D1321" stroke="#1E293B" strokeWidth="1.5" />
                {/* Four Wheels */}
                <rect x="18" y="54" width="18" height="48" rx="6" fill={badgeTone(latest.statuses.front_left).ring} />
                <rect x="144" y="54" width="18" height="48" rx="6" fill={badgeTone(latest.statuses.front_right).ring} />
                <rect x="18" y="198" width="18" height="48" rx="6" fill={badgeTone(latest.statuses.rear_left).ring} />
                <rect x="144" y="198" width="18" height="48" rx="6" fill={badgeTone(latest.statuses.rear_right).ring} />
              </svg>

              {/* Corner Readouts */}
              {[
                { pos: 'top-8 left-0', label: 'FL', val: latest.front_left_psi, st: latest.statuses.front_left },
                { pos: 'top-8 right-0', label: 'FR', val: latest.front_right_psi, st: latest.statuses.front_right },
                { pos: 'bottom-8 left-0', label: 'RL', val: latest.rear_left_psi, st: latest.statuses.rear_left },
                { pos: 'bottom-8 right-0', label: 'RR', val: latest.rear_right_psi, st: latest.statuses.rear_right },
              ].map((t) => (
                <div key={t.label} className={`absolute ${t.pos} w-24 rounded-xl border p-2.5 text-center ${badgeTone(t.st).bg}`}>
                  <p className="text-[10px] font-bold uppercase tracking-wider opacity-80">{t.label}</p>
                  <p className="font-mono text-lg font-bold">{t.val.toFixed(1)}</p>
                  <p className="text-[10px] opacity-75">PSI · {t.st}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400 py-14">No readings recorded yet. Enter manually or run simulation.</p>
          )}
        </div>

        {/* Manual Entry Form */}
        <form onSubmit={handleSave} className="ag-card lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Manual Gauge Entry</h2>
            {latest && <SeverityBadge severity={latest.overall_status} />}
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="ag-label">Front-Left (PSI)</label>
              <input type="number" step="0.1" className="ag-input font-mono" value={form.fl} onChange={(e) => setForm({ ...form, fl: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Front-Right (PSI)</label>
              <input type="number" step="0.1" className="ag-input font-mono" value={form.fr} onChange={(e) => setForm({ ...form, fr: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Rear-Left (PSI)</label>
              <input type="number" step="0.1" className="ag-input font-mono" value={form.rl} onChange={(e) => setForm({ ...form, rl: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Rear-Right (PSI)</label>
              <input type="number" step="0.1" className="ag-input font-mono" value={form.rr} onChange={(e) => setForm({ ...form, rr: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="ag-label">Notes (Optional)</label>
            <input className="ag-input" placeholder="Checked cold at fuel station" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <button type="submit" disabled={busy} className="ag-btn-primary w-full">
            <Save className="h-4 w-4" />
            Save Manual Reading &amp; Check Alerts
          </button>
        </form>
      </div>

      {/* Historical Chart */}
      <div className="ag-card">
        <h2 className="text-sm font-semibold text-white mb-4">Historical Tyre Pressure (PSI)</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="time" tick={{ fill: '#94A3B8', fontSize: 11 }} />
              <YAxis domain={['auto', 'auto']} tick={{ fill: '#94A3B8', fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1321', borderColor: '#334155', borderRadius: '12px', fontSize: '12px' }} />
              <Legend />
              <Line type="monotone" dataKey="FL" stroke="#00D4FF" strokeWidth={2} />
              <Line type="monotone" dataKey="FR" stroke="#10B981" strokeWidth={2} />
              <Line type="monotone" dataKey="RL" stroke="#F59E0B" strokeWidth={2} />
              <Line type="monotone" dataKey="RR" stroke="#A855F7" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
