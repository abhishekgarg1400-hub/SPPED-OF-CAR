import React, { useEffect, useState } from 'react';
import { ScanEye, Trash2, Upload } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { NoticeBanner, PageHeader, SeverityBadge, SourceBadge } from '../components/UI';

const PARTS = [
  'Front Bumper',
  'Rear Bumper',
  'Hood / Bonnet',
  'Left Door',
  'Right Door',
  'Windshield',
  'Roof',
  'Trunk / Tailgate',
  'Full Exterior',
];

export const DamageDetectionPage: React.FC = () => {
  const { selectedVehicleId, refreshAlertsCount, refreshVehicles } = useAuth();
  const [partName, setPartName] = useState(PARTS[0]);
  const [file, setFile] = useState<File | null>(null);
  const [previewLocal, setPreviewLocal] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [latestResult, setLatestResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [error, setError] = useState('');

  const loadHistory = async () => {
    try {
      const q = selectedVehicleId ? `?vehicle_id=${selectedVehicleId}` : '';
      const res = await apiFetch(`/api/damage/history${q}`);
      setHistory(res);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadHistory();
  }, [selectedVehicleId]);

  const handleFile = (f: File) => {
    setFile(f);
    setPreviewLocal(URL.createObjectURL(f));
    setError('');
  };

  const handleInspect = async () => {
    if (!file || !selectedVehicleId) return;
    setBusy(true);
    setError('');
    try {
      const fd = new FormData();
      fd.append('vehicle_id', String(selectedVehicleId));
      fd.append('part_name', partName);
      fd.append('file', file);
      const res = await apiFetch('/api/damage/inspect', { method: 'POST', body: fd });
      setLatestResult(res);
      await Promise.all([loadHistory(), refreshAlertsCount(), refreshVehicles()]);
    } catch (err: any) {
      setError(err.message || 'Inspection failed');
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/api/damage/${id}`, { method: 'DELETE' });
    await loadHistory();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Exterior Damage Detection"
        subtitle="Upload exterior vehicle photos to highlight visible scratches, scuffs, cracks, and surface anomalies with bounding boxes."
        badge={<SourceBadge source="vision_cv" />}
      />

      <NoticeBanner tone="warning" title="Honest Computer Vision Limitations">
        Surface-image analysis detects <strong>visible exterior anomalies only</strong> (edges, cracks, scratches, LAB
        color/shading discontinuities). Reflections, shadows, or dirt can cause false positives. Hidden structural,
        frame, or mechanical damage <strong>cannot</strong> be confirmed from a 2D photo.
      </NoticeBanner>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="ag-card lg:col-span-5 space-y-4">
          <h2 className="text-sm font-semibold text-white">Upload Inspection Image</h2>
          <div>
            <label className="ag-label">Vehicle Body Part</label>
            <select className="ag-input" value={partName} onChange={(e) => setPartName(e.target.value)}>
              {PARTS.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>

          <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-900/40 p-8 cursor-pointer hover:border-cyan-500/50 transition-colors">
            {previewLocal ? (
              <img src={previewLocal} alt="Selected upload" className="max-h-48 rounded-lg object-contain" />
            ) : (
              <>
                <Upload className="h-8 w-8 text-slate-500 mb-2" />
                <p className="text-xs font-medium text-slate-200">Click to select JPG, PNG, or WEBP</p>
                <p className="text-[11px] text-slate-500 mt-1">Clear daylight photos give best results</p>
              </>
            )}
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])}
            />
          </label>

          {error && <p className="text-xs text-rose-400">{error}</p>}
          <button
            disabled={busy || !file || !selectedVehicleId}
            onClick={handleInspect}
            className="ag-btn-primary w-full"
          >
            <ScanEye className="h-4 w-4" />
            {busy ? 'Analyzing Surface Features...' : 'Run Exterior CV Inspection'}
          </button>
        </div>

        <div className="ag-card lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Inspection Output</h2>
            {latestResult && <SeverityBadge severity={latestResult.severity} />}
          </div>
          {latestResult ? (
            <div className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <p className="text-[11px] text-slate-400 mb-1">Original Upload</p>
                  <img src={latestResult.image_url} alt="Original" className="w-full rounded-xl border border-slate-800" />
                </div>
                <div>
                  <p className="text-[11px] text-slate-400 mb-1">Annotated CV Detections</p>
                  <img src={latestResult.annotated_image_url} alt="Annotated" className="w-full rounded-xl border border-cyan-500/40" />
                </div>
              </div>
              <p className="text-xs text-slate-200">{latestResult.summary}</p>
              <p className="text-[11px] text-slate-400">
                Engine: <code className="text-cyan-300">{latestResult.model_used}</code>
              </p>

              {latestResult.detections?.length > 0 && (
                <div className="space-y-2">
                  {latestResult.detections.map((d: any, idx: number) => (
                    <div key={idx} className="flex items-start justify-between gap-3 rounded-xl bg-slate-900/70 border border-slate-800 p-3 text-xs">
                      <div>
                        <p className="font-semibold text-white capitalize">
                          #{idx + 1} {d.type.replace('_', ' ')} — {d.zone}
                        </p>
                        <p className="text-[11px] text-slate-400 mt-0.5">{d.rationale} · Area: {d.area_pct}%</p>
                      </div>
                      <SeverityBadge severity={d.severity} />
                    </div>
                  ))}
                </div>
              )}
              <NoticeBanner tone="info">{latestResult.limitations_note}</NoticeBanner>
            </div>
          ) : (
            <div className="py-16 text-center text-xs text-slate-500">
              Upload a vehicle image and click Run Exterior CV Inspection to view bounding boxes and zone findings.
            </div>
          )}
        </div>
      </div>

      {/* History */}
      <div className="ag-card">
        <h2 className="text-sm font-semibold text-white mb-4">Previous Inspections</h2>
        {history.length === 0 ? (
          <p className="text-xs text-slate-400 py-6 text-center">No exterior inspections saved yet.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {history.map((item) => (
              <div key={item.id} className="rounded-xl border border-slate-800 bg-slate-900/50 overflow-hidden">
                <img src={item.annotated_image_url} alt={item.part_name} className="w-full h-40 object-cover border-b border-slate-800" />
                <div className="p-3.5 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white">{item.part_name}</span>
                    <SeverityBadge severity={item.severity} />
                  </div>
                  <p className="text-[11px] text-slate-400 line-clamp-2">{item.summary}</p>
                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[10px] font-mono text-slate-500">
                      {new Date(item.created_at).toLocaleDateString()}
                    </span>
                    <button onClick={() => handleDelete(item.id)} className="text-slate-500 hover:text-rose-400">
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
