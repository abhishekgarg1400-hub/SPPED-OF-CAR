import React, { useEffect, useState } from 'react';
import { Cpu, Save } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { useAuth } from '../context/AuthContext';
import { NoticeBanner, PageHeader } from '../components/UI';

export const SettingsPage: React.FC = () => {
  const { refreshVehicles } = useAuth();
  const [settingsData, setSettingsData] = useState<any>(null);
  const [weights, setWeights] = useState({ engine: 28, tyre: 22, oil: 18, exterior: 17, maintenance: 15 });
  const [fullName, setFullName] = useState('');
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    apiFetch('/api/settings').then((res) => {
      setSettingsData(res);
      setFullName(res.full_name || '');
      if (res.weights) setWeights(res.weights);
    });
  }, []);

  const weightSum = Object.values(weights).reduce((a, b) => a + Number(b), 0);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg('');
    await apiFetch('/api/settings', {
      method: 'PUT',
      body: JSON.stringify({
        full_name: fullName,
        weight_engine: Number(weights.engine),
        weight_tyre: Number(weights.tyre),
        weight_oil: Number(weights.oil),
        weight_exterior: Number(weights.exterior),
        weight_maintenance: Number(weights.maintenance),
      }),
    });
    await refreshVehicles();
    setSavedMsg('Settings saved and vehicle health scores recalculated with new weights.');
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings & AI Engine Status"
        subtitle="Configure transparent health scoring weights and inspect the active zero-cost local AI pipelines."
      />

      <NoticeBanner tone="success" title="100% Zero-Cost Local Software Mode">
        Running strictly on your laptop with free open-source libraries: FastAPI, SQLite, SQLAlchemy, OpenCV,
        scikit-learn, ReportLab, and React. No hardware, cloud subscriptions, or paid APIs required.
      </NoticeBanner>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <form onSubmit={handleSave} className="ag-card lg:col-span-7 space-y-5">
          <h2 className="text-sm font-semibold text-white">Profile &amp; Health Score Weights</h2>
          <div>
            <label className="ag-label">Display Name</label>
            <input className="ag-input" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-200">Subsystem Weights (re-normalized dynamically)</span>
              <span className="font-mono text-cyan-400">Sum: {weightSum}</span>
            </div>
            {(
              [
                ['engine', 'Engine Health & DTCs'],
                ['tyre', 'Tyre Pressure'],
                ['oil', 'Engine Oil Condition'],
                ['exterior', 'Exterior Damage CV'],
                ['maintenance', 'Maintenance History'],
              ] as const
            ).map(([key, label]) => (
              <div key={key} className="flex items-center justify-between gap-4">
                <label className="text-xs text-slate-300 w-44">{label}</label>
                <input
                  type="range"
                  min={0}
                  max={50}
                  value={weights[key]}
                  onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) })}
                  className="flex-1 accent-cyan-400"
                />
                <span className="font-mono text-xs text-white w-10 text-right">{weights[key]}%</span>
              </div>
            ))}
          </div>

          {savedMsg && <p className="text-xs text-emerald-400">{savedMsg}</p>}
          <button type="submit" className="ag-btn-primary">
            <Save className="h-4 w-4" />
            Save Settings &amp; Recalculate Scores
          </button>
        </form>

        <div className="ag-card lg:col-span-5 space-y-4">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="h-4 w-4 text-cyan-400" />
            Active Local AI Engines
          </h2>
          {settingsData?.ai_engines ? (
            <div className="space-y-3 text-xs">
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
                <p className="font-semibold text-cyan-300">Speed Detection Engine</p>
                <p className="text-slate-300 mt-1">{settingsData.ai_engines.speed_detection.model_used}</p>
                <p className="text-[11px] text-slate-500 mt-1">
                  YOLOv8 neural weights: {settingsData.ai_engines.speed_detection.yolo_active ? 'Active' : 'Fallback active (optional install: backend/requirements-yolo.txt)'}
                </p>
              </div>
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
                <p className="font-semibold text-amber-300">Exterior Damage Inspection</p>
                <p className="text-slate-300 mt-1">{settingsData.ai_engines.damage_detection.model_used}</p>
              </div>
              <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5">
                <p className="font-semibold text-emerald-300">Engine Anomaly Detection</p>
                <p className="text-slate-300 mt-1">{settingsData.ai_engines.anomaly_detection.model_used}</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Loading engine status...</p>
          )}
        </div>
      </div>
    </div>
  );
};
