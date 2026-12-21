import React, { useEffect, useState } from 'react';
import { Droplets, Save, Zap } from 'lucide-react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { NoticeBanner, PageHeader, SeverityBadge, SourceBadge } from '../components/UI';

export const OilPage: React.FC = () => {
  const { selectedVehicleId, refreshAlertsCount, refreshVehicles } = useAuth();
  const [data, setData] = useState<any>(null);
  const [form, setForm] = useState({ oil_level_pct: 78, oil_temp_c: 92, oil_pressure_psi: 42, notes: '' });
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!selectedVehicleId) return;
    const res = await apiFetch(`/api/oil?vehicle_id=${selectedVehicleId}`);
    setData(res);
  };

  useEffect(() => {
    load();
  }, [selectedVehicleId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedVehicleId) return;
    setBusy(true);
    try {
      await apiFetch('/api/oil', {
        method: 'POST',
        body: JSON.stringify({
          vehicle_id: selectedVehicleId,
          oil_level_pct: Number(form.oil_level_pct),
          oil_temp_c: Number(form.oil_temp_c),
          oil_pressure_psi: Number(form.oil_pressure_psi),
          source: 'manual',
          notes: form.notes || 'Manual dipstick entry',
        }),
      });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const handleSimulate = async (scenario: 'normal' | 'low') => {
    if (!selectedVehicleId) return;
    setBusy(true);
    try {
      await apiFetch(`/api/oil/simulate?vehicle_id=${selectedVehicleId}&scenario=${scenario}`, { method: 'POST' });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const latest = data?.latest;
  const lvl = latest?.oil_level_pct ?? 0;
  const barColor = lvl < 25 ? 'bg-rose-500' : lvl < 45 ? 'bg-amber-500' : 'bg-emerald-500';
  const chartData = (data?.history || []).map((r: any) => ({
    time: new Date(r.recorded_at).toLocaleDateString(),
    level: r.oil_level_pct,
    temp: r.oil_temp_c,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Engine Oil Monitoring Simulator"
        subtitle="Track simulated or manually entered engine oil level, temperature, and maintenance recommendations."
        badge={<SourceBadge source={latest?.source || 'simulated'} />}
        actions={
          <>
            <button disabled={busy} onClick={() => handleSimulate('normal')} className="ag-btn-secondary text-xs py-2">
              <Zap className="h-3.5 w-3.5 text-emerald-400" /> Normal Oil
            </button>
            <button disabled={busy} onClick={() => handleSimulate('low')} className="ag-btn-secondary text-xs py-2 border-rose-500/30">
              Simulate Low Oil
            </button>
          </>
        }
      />

      <NoticeBanner tone="warning" title="Hardware Limitation Transparency">
        Ordinary consumer OBD-II adapters do <strong>not</strong> expose engine oil level or oil chemical quality on
        most vehicles. All values here are clearly marked as <strong>Simulated</strong> or{' '}
        <strong>Manual Dipstick Entry</strong>.
      </NoticeBanner>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="ag-card lg:col-span-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Droplets className="h-4 w-4 text-amber-400" />
              Current Oil Status
            </h2>
            {latest && <SeverityBadge severity={latest.status} />}
          </div>
          {latest ? (
            <div className="flex items-center gap-6 py-4">
              {/* Visual Vertical Level Gauge */}
              <div className="relative h-44 w-16 rounded-2xl border-2 border-slate-700 bg-slate-950 overflow-hidden flex items-end p-1">
                <div
                  className={`w-full rounded-xl transition-all duration-500 ${barColor}`}
                  style={{ height: `${Math.max(4, Math.min(100, lvl))}%` }}
                />
                <span className="absolute inset-x-0 top-1/2 -translate-y-1/2 text-center font-mono text-xs font-bold text-white drop-shadow">
                  {lvl.toFixed(0)}%
                </span>
              </div>
              <div className="space-y-3 flex-1">
                <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3">
                  <p className="text-[11px] text-slate-400">Oil Temperature</p>
                  <p className="font-mono text-xl font-bold text-white">{latest.oil_temp_c ?? '—'} °C</p>
                </div>
                <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3">
                  <p className="text-[11px] text-slate-400">Estimated Pressure</p>
                  <p className="font-mono text-xl font-bold text-white">{latest.oil_pressure_psi ?? '—'} PSI</p>
                </div>
                <p className="text-[11px] text-slate-400">
                  {latest.is_estimated ? 'Estimated/simulated reading' : 'User-entered manual observation'}
                </p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400 py-12 text-center">No oil readings yet.</p>
          )}
        </div>

        <form onSubmit={handleSave} className="ag-card lg:col-span-7 space-y-4">
          <h2 className="text-sm font-semibold text-white">Manual Oil Check Entry</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="ag-label">Oil Level (%)</label>
              <input type="number" min={0} max={100} className="ag-input font-mono" value={form.oil_level_pct} onChange={(e) => setForm({ ...form, oil_level_pct: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Oil Temp (°C)</label>
              <input type="number" className="ag-input font-mono" value={form.oil_temp_c} onChange={(e) => setForm({ ...form, oil_temp_c: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Oil Pressure (PSI)</label>
              <input type="number" className="ag-input font-mono" value={form.oil_pressure_psi} onChange={(e) => setForm({ ...form, oil_pressure_psi: Number(e.target.value) })} />
            </div>
          </div>
          <div>
            <label className="ag-label">Inspection Notes</label>
            <input className="ag-input" placeholder="Oil color amber, dipstick between Min/Max" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <button type="submit" disabled={busy} className="ag-btn-primary w-full">
            <Save className="h-4 w-4" />
            Save Manual Oil Reading
          </button>
        </form>
      </div>

      <div className="ag-card">
        <h2 className="text-sm font-semibold text-white mb-4">Oil Level History (%)</h2>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="time" tick={{ fill: '#94A3B8', fontSize: 11 }} />
              <YAxis domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: '#0D1321', borderColor: '#334155', borderRadius: '12px', fontSize: '12px' }} />
              <Area type="monotone" dataKey="level" name="Oil Level (%)" stroke="#F59E0B" fill="#F59E0B" fillOpacity={0.18} strokeWidth={2.5} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
