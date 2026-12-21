import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { HealthRadialGauge, NoticeBanner, PageHeader } from '../components/UI';

export const HealthPage: React.FC = () => {
  const { selectedVehicleId, refreshVehicles } = useAuth();
  const [data, setData] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    if (!selectedVehicleId) return;
    const res = await apiFetch(`/api/health?vehicle_id=${selectedVehicleId}`);
    setData(res);
  };

  useEffect(() => {
    load();
  }, [selectedVehicleId]);

  const recalc = async () => {
    if (!selectedVehicleId) return;
    setBusy(true);
    try {
      await apiFetch(`/api/health/recalculate?vehicle_id=${selectedVehicleId}`, { method: 'POST' });
      await Promise.all([load(), refreshVehicles()]);
    } finally {
      setBusy(false);
    }
  };

  const latest = data?.latest;
  const breakdown = latest?.scoring_breakdown || {};
  const modules = [
    { key: 'engine', label: 'Engine Health', score: latest?.engine_score },
    { key: 'tyre', label: 'Tyre Health', score: latest?.tyre_score },
    { key: 'oil', label: 'Engine Oil Condition', score: latest?.oil_score },
    { key: 'exterior', label: 'Exterior Condition', score: latest?.exterior_score },
    { key: 'maintenance', label: 'Maintenance Status', score: latest?.maintenance_score },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Vehicle Health Assessment"
        subtitle="Transparent, configurable weighted health score. Missing modules are reported honestly as Insufficient Data."
        actions={
          <button disabled={busy} onClick={recalc} className="ag-btn-primary">
            <RefreshCw className={`h-4 w-4 ${busy ? 'animate-spin' : ''}`} />
            Recalculate Score
          </button>
        }
      />

      {latest && (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="ag-card lg:col-span-4 flex flex-col items-center justify-center py-8">
              <HealthRadialGauge score={latest.overall_score} category={latest.category} size={200} />
              <p className="text-xs text-slate-400 mt-4">
                Data completeness:{' '}
                <span className="font-mono font-bold text-white">{latest.data_completeness_pct.toFixed(0)}%</span>
              </p>
              <div className="mt-4 text-[11px] text-slate-400 space-y-1 text-center">
                <p>90–100: Excellent · 75–89: Good</p>
                <p>50–74: Needs Attention · &lt;50: Critical</p>
              </div>
            </div>

            <div className="ag-card lg:col-span-8 space-y-4">
              <h2 className="text-sm font-semibold text-white">Component Breakdown &amp; Effective Weights</h2>
              {modules.map((m) => {
                const effW = breakdown.effective_weights?.[m.key] ?? 0;
                const notes: string[] = breakdown.modules?.[m.key]?.notes || [];
                const missing = m.score === null || m.score === undefined;
                const barColor = missing
                  ? 'bg-slate-700'
                  : m.score >= 90
                  ? 'bg-emerald-500'
                  : m.score >= 75
                  ? 'bg-cyan-500'
                  : m.score >= 50
                  ? 'bg-amber-500'
                  : 'bg-rose-500';
                return (
                  <div key={m.key} className="rounded-xl bg-slate-900/60 border border-slate-800 p-3.5">
                    <div className="flex items-center justify-between text-xs mb-1.5">
                      <span className="font-semibold text-white">{m.label}</span>
                      <span className="font-mono text-slate-300">
                        {missing ? 'Insufficient Data' : `${m.score.toFixed(1)} / 100`}
                        <span className="text-slate-500 ml-2">
                          (eff. weight {effW.toFixed(1)}%)
                        </span>
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${barColor} transition-all duration-500`}
                        style={{ width: missing ? '0%' : `${Math.max(2, m.score)}%` }}
                      />
                    </div>
                    {notes.length > 0 && (
                      <p className="text-[11px] text-slate-400 mt-1.5">{notes.join(' · ')}</p>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          <NoticeBanner tone="info" title="Scoring Transparency">
            {breakdown.transparency_note}
          </NoticeBanner>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="ag-card">
              <h2 className="text-sm font-semibold text-white mb-3">Identified Issues</h2>
              {breakdown.issues?.length ? (
                <ul className="space-y-2 text-xs text-amber-200">
                  {breakdown.issues.map((i: string, idx: number) => (
                    <li key={idx} className="rounded-lg bg-amber-500/10 border border-amber-500/25 px-3 py-2">
                      • {i}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-emerald-300">No active deductions detected across scored modules.</p>
              )}
            </div>

            <div className="ag-card">
              <h2 className="text-sm font-semibold text-white mb-3">Recommended Maintenance Actions</h2>
              <ul className="space-y-2 text-xs text-slate-200">
                {(breakdown.recommendations || []).map((r: string, idx: number) => (
                  <li key={idx} className="rounded-lg bg-slate-900/70 border border-slate-800 px-3 py-2">
                    • {r}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
