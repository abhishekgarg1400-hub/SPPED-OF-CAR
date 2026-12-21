import React, { useEffect, useState } from 'react';
import { CheckCircle2, Cpu, Plus, Search, Zap } from 'lucide-react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { NoticeBanner, PageHeader, SeverityBadge, SourceBadge } from '../components/UI';

export const DiagnosticsPage: React.FC = () => {
  const { selectedVehicleId, refreshAlertsCount, refreshVehicles } = useAuth();
  const [data, setData] = useState<any>(null);
  const [dtcInput, setDtcInput] = useState('P0300');
  const [lookupResult, setLookupResult] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!selectedVehicleId) return;
    const res = await apiFetch(`/api/engine?vehicle_id=${selectedVehicleId}`);
    setData(res);
  };

  useEffect(() => {
    load();
  }, [selectedVehicleId]);

  const handleSimulate = async (scenario: string) => {
    if (!selectedVehicleId) return;
    setBusy(true);
    try {
      await apiFetch(`/api/engine/simulate?vehicle_id=${selectedVehicleId}&scenario=${scenario}`, { method: 'POST' });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const handleLookup = async () => {
    if (!dtcInput.trim()) return;
    const res = await apiFetch(`/api/engine/dtc/lookup/${encodeURIComponent(dtcInput.trim())}`);
    setLookupResult(res);
  };

  const handleAddDtc = async () => {
    if (!selectedVehicleId || !dtcInput.trim()) return;
    setBusy(true);
    try {
      await apiFetch('/api/engine/dtc', {
        method: 'POST',
        body: JSON.stringify({ vehicle_id: selectedVehicleId, code: dtcInput.trim(), source: 'manual' }),
      });
      await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const handleResolve = async (id: number) => {
    await apiFetch(`/api/engine/dtc/${id}/resolve`, { method: 'PATCH' });
    await Promise.all([load(), refreshVehicles()]);
  };

  const latest = data?.latest;
  const chartData = (data?.history || []).map((r: any) => ({
    time: new Date(r.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    coolant: r.coolant_temp_c,
    load: r.engine_load_pct,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Engine Health & Diagnostics"
        subtitle="ML anomaly detection (scikit-learn IsolationForest) paired with an OBD-II DTC fault decoder."
        badge={<SourceBadge source={latest?.source || 'simulated'} />}
        actions={
          <>
            <button disabled={busy} onClick={() => handleSimulate('normal')} className="ag-btn-secondary text-xs py-2">
              <Zap className="h-3.5 w-3.5 text-emerald-400" /> Normal
            </button>
            <button disabled={busy} onClick={() => handleSimulate('overheat')} className="ag-btn-secondary text-xs py-2 border-rose-500/30">
              Simulate Overheat
            </button>
            <button disabled={busy} onClick={() => handleSimulate('engine_fault')} className="ag-btn-secondary text-xs py-2 border-amber-500/30">
              Inject P0300 Fault
            </button>
          </>
        }
      />

      <NoticeBanner tone="warning" title="Diagnostic Disclaimer">
        All AI anomaly flags and DTC interpretations are <strong>educational guidance only</strong>, never a confirmed
        mechanical diagnosis. Readings labeled <em>Simulated</em> do not come from a physical vehicle ECU.
      </NoticeBanner>

      {/* Live Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        {[
          ['RPM', latest ? latest.rpm.toFixed(0) : '—', 'rev/min'],
          ['Coolant Temp', latest ? latest.coolant_temp_c.toFixed(1) : '—', '°C'],
          ['Vehicle Speed', latest ? latest.vehicle_speed_kmh.toFixed(1) : '—', 'km/h'],
          ['Engine Load', latest ? (latest.engine_load_pct ?? 0).toFixed(0) : '—', '%'],
          ['Battery', latest ? (latest.battery_voltage ?? 0).toFixed(2) : '—', 'V'],
          ['ML Anomaly Risk', latest ? (latest.anomaly_score ?? 0).toFixed(0) : '—', '/100'],
        ].map(([label, val, unit]) => (
          <div key={String(label)} className="ag-card p-4">
            <p className="text-[11px] text-slate-400">{label}</p>
            <p className="font-mono text-2xl font-bold text-white mt-1">{val}</p>
            <p className="text-[10px] text-slate-500">{unit}</p>
          </div>
        ))}
      </div>

      {latest?.anomaly_flag && (
        <NoticeBanner tone="danger" title="IsolationForest Anomaly Flagged">
          {latest.anomaly_reason}
        </NoticeBanner>
      )}

      {/* Chart + DTC Decoder */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="ag-card lg:col-span-7">
          <h2 className="text-sm font-semibold text-white mb-4">Coolant Temp (°C) &amp; Engine Load (%)</h2>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="time" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0D1321', borderColor: '#334155', borderRadius: '12px', fontSize: '12px' }} />
                <Line type="monotone" dataKey="coolant" name="Coolant (°C)" stroke="#EF4444" strokeWidth={2} />
                <Line type="monotone" dataKey="load" name="Engine Load (%)" stroke="#00D4FF" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="ag-card lg:col-span-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="h-4 w-4 text-cyan-400" />
            Manual DTC Lookup &amp; Logger
          </h2>
          <div className="flex gap-2">
            <input
              className="ag-input font-mono uppercase"
              placeholder="e.g. P0300, P0171, P0217"
              value={dtcInput}
              onChange={(e) => setDtcInput(e.target.value.toUpperCase())}
            />
            <button onClick={handleLookup} className="ag-btn-secondary shrink-0">
              <Search className="h-4 w-4" /> Decode
            </button>
          </div>
          {lookupResult && (
            <div className="rounded-xl border border-slate-700 bg-slate-900/70 p-3.5 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono font-bold text-cyan-300">{lookupResult.code}</span>
                <SeverityBadge severity={lookupResult.severity} />
              </div>
              <p className="font-semibold text-white">{lookupResult.description}</p>
              <p className="text-slate-400">
                <strong>Possible causes:</strong> {lookupResult.possible_causes.join('; ')}
              </p>
              <p className="text-emerald-300/90">
                <strong>Recommended:</strong> {lookupResult.recommended_action}
              </p>
            </div>
          )}
          <button disabled={busy} onClick={handleAddDtc} className="ag-btn-primary w-full text-xs">
            <Plus className="h-4 w-4" /> Log Code {dtcInput || 'DTC'} to Selected Vehicle
          </button>
        </div>
      </div>

      {/* DTC History Table */}
      <div className="ag-card">
        <h2 className="text-sm font-semibold text-white mb-4">Vehicle Diagnostic Trouble Codes</h2>
        {!data?.dtcs?.length ? (
          <p className="text-xs text-slate-400 py-6 text-center">No DTCs recorded for this vehicle.</p>
        ) : (
          <div className="space-y-3">
            {data.dtcs.map((d: any) => (
              <div
                key={d.id}
                className={`rounded-xl border p-4 ${d.is_active ? 'border-amber-500/35 bg-slate-900/70' : 'border-slate-800 bg-slate-900/30 opacity-65'}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2.5">
                    <span className="font-mono text-sm font-bold text-cyan-300">{d.code}</span>
                    <SeverityBadge severity={d.severity} />
                    <SourceBadge source={d.source} />
                  </div>
                  {d.is_active ? (
                    <button onClick={() => handleResolve(d.id)} className="ag-btn-secondary text-[11px] py-1 px-2.5">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" /> Mark Resolved
                    </button>
                  ) : (
                    <span className="text-[11px] text-emerald-400 font-semibold">Resolved</span>
                  )}
                </div>
                <p className="text-sm font-semibold text-white">{d.description}</p>
                <p className="text-xs text-slate-400 mt-1">
                  <strong>Possible reasons:</strong> {(d.possible_causes || []).join(' · ')}
                </p>
                <p className="text-xs text-slate-300 mt-1">
                  <strong>Recommended action:</strong> {d.recommended_action}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
