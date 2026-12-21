import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Crosshair, Play, Sparkles, Upload, Video } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { NoticeBanner, PageHeader, SeverityBadge, SourceBadge } from '../components/UI';

interface Point {
  x: number;
  y: number;
}

export const SpeedDetectionPage: React.FC = () => {
  const { selectedVehicleId, selectedVehicle, refreshAlertsCount } = useAuth();
  const [engineStatus, setEngineStatus] = useState<any>(null);
  const [videoToken, setVideoToken] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewMeta, setPreviewMeta] = useState<{ width: number; height: number; fps: number } | null>(null);
  const [points, setPoints] = useState<Point[]>([]);
  const [refDistanceM, setRefDistanceM] = useState<string>('10');
  const [speedLimit, setSpeedLimit] = useState<string>('60');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [sessions, setSessions] = useState<any[]>([]);
  const [error, setError] = useState('');
  const imgRef = useRef<HTMLImageElement | null>(null);

  const loadSessions = async () => {
    try {
      const q = selectedVehicleId ? `?vehicle_id=${selectedVehicleId}` : '';
      const list = await apiFetch(`/api/speed/sessions${q}`);
      setSessions(list);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    apiFetch('/api/speed/engine-status').then(setEngineStatus).catch(() => {});
  }, []);

  useEffect(() => {
    loadSessions();
    if (selectedVehicle) {
      setSpeedLimit(String(selectedVehicle.speed_limit_kmh));
    }
  }, [selectedVehicleId]);

  const handleUpload = async (file: File) => {
    setError('');
    setResult(null);
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const data = await apiFetch('/api/speed/preview', { method: 'POST', body: fd });
      setVideoToken(data.video_token);
      setPreviewUrl(data.preview_url);
      setPreviewMeta({ width: data.width, height: data.height, fps: data.fps });
      setPoints([]);
    } catch (err: any) {
      setError(err.message || 'Video upload failed');
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateDemo = async () => {
    setError('');
    setResult(null);
    setBusy(true);
    try {
      const data = await apiFetch('/api/speed/demo-video', { method: 'POST' });
      setVideoToken(data.video_token);
      setPreviewUrl(data.preview_url);
      setPreviewMeta({ width: data.width, height: data.height, fps: data.fps });
      if (data.suggested_calibration) {
        const c = data.suggested_calibration;
        setPoints([
          { x: c.x1, y: c.y1 },
          { x: c.x2, y: c.y2 },
        ]);
        setRefDistanceM(String(c.reference_distance_m));
      }
    } catch (err: any) {
      setError(err.message || 'Failed to generate synthetic traffic video');
    } finally {
      setBusy(false);
    }
  };

  const handleImageClick = (e: React.MouseEvent<HTMLImageElement>) => {
    if (!imgRef.current || !previewMeta) return;
    const rect = imgRef.current.getBoundingClientRect();
    const scaleX = previewMeta.width / rect.width;
    const scaleY = previewMeta.height / rect.height;
    const x = Math.round((e.clientX - rect.left) * scaleX);
    const y = Math.round((e.clientY - rect.top) * scaleY);
    setPoints((prev) => (prev.length >= 2 ? [{ x, y }] : [...prev, { x, y }]));
  };

  const handleAnalyze = async (calibrated: boolean) => {
    if (!videoToken || !selectedVehicleId) return;
    setError('');
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append('vehicle_id', String(selectedVehicleId));
      fd.append('video_token', videoToken);
      fd.append('speed_limit_kmh', speedLimit || '80');
      if (calibrated && points.length === 2 && Number(refDistanceM) > 0) {
        fd.append('reference_distance_m', refDistanceM);
        fd.append('cal_x1', String(points[0].x));
        fd.append('cal_y1', String(points[0].y));
        fd.append('cal_x2', String(points[1].x));
        fd.append('cal_y2', String(points[1].y));
      }
      const res = await apiFetch('/api/speed/analyze', { method: 'POST', body: fd });
      setResult(res);
      await Promise.all([loadSessions(), refreshAlertsCount()]);
    } catch (err: any) {
      setError(err.message || 'Analysis failed');
    } finally {
      setBusy(false);
    }
  };

  const pixelDist =
    points.length === 2
      ? Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y)
      : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Vehicle Speed Detection"
        subtitle="Upload traffic footage, track vehicles with unique IDs, calibrate real-world distance, and flag overspeeding."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-0.5 text-[11px] font-medium text-cyan-300">
            <Video className="h-3 w-3" />
            {engineStatus?.yolo_active ? 'YOLOv8 Active' : 'OpenCV MOG2 Tracker'}
          </span>
        }
        actions={
          <button onClick={handleGenerateDemo} disabled={busy} className="ag-btn-secondary border-purple-500/30 text-purple-200">
            <Sparkles className="h-4 w-4" />
            Generate Demo Traffic Clip
          </button>
        }
      />

      <NoticeBanner tone="warning" title="Camera Calibration & Accuracy Transparency">
        Video-based speed estimation depends on known real-world reference distances and perspective angle. Click two
        reference points on the preview frame and enter their real-world distance in meters. Without calibration, the
        system strictly reports <strong>px/s displacement rates</strong> instead of fabricated km/h speeds. Active
        detector: <code className="text-amber-200">{engineStatus?.model_used || 'loading...'}</code>
      </NoticeBanner>

      {/* Upload + Calibration Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="ag-card lg:col-span-8 space-y-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Crosshair className="h-4 w-4 text-cyan-400" />
              Step 1: Upload Video &amp; Click 2 Calibration Points
            </h2>
            <label className="ag-btn-secondary text-xs py-1.5 px-3 cursor-pointer">
              <Upload className="h-3.5 w-3.5" />
              Upload MP4 / AVI / MOV
              <input
                type="file"
                accept="video/*"
                className="hidden"
                onChange={(e) => e.target.files?.[0] && handleUpload(e.target.files[0])}
              />
            </label>
          </div>

          {previewUrl && previewMeta ? (
            <div className="relative overflow-hidden rounded-xl border border-slate-700 bg-black">
              <img
                ref={imgRef}
                src={previewUrl}
                alt="Video preview frame"
                onClick={handleImageClick}
                className="w-full h-auto block cursor-crosshair select-none"
              />
              <svg
                className="absolute inset-0 w-full h-full pointer-events-none"
                viewBox={`0 0 ${previewMeta.width} ${previewMeta.height}`}
                preserveAspectRatio="none"
              >
                {points.length === 2 && (
                  <line
                    x1={points[0].x}
                    y1={points[0].y}
                    x2={points[1].x}
                    y2={points[1].y}
                    stroke="#FACC15"
                    strokeWidth={Math.max(3, previewMeta.width * 0.004)}
                  />
                )}
                {points.map((p, idx) => (
                  <circle
                    key={idx}
                    cx={p.x}
                    cy={p.y}
                    r={Math.max(7, previewMeta.width * 0.009)}
                    fill="#FACC15"
                    stroke="#070B14"
                    strokeWidth={2}
                  />
                ))}
              </svg>
              <div className="absolute bottom-2 left-2 rounded-lg bg-black/75 px-3 py-1 text-[11px] text-slate-200">
                {points.length === 0
                  ? 'Click point 1 on road reference marker'
                  : points.length === 1
                  ? 'Click point 2 to complete reference line'
                  : `Reference line set: ${pixelDist.toFixed(1)} px (${previewMeta.width}×${previewMeta.height} @ ${previewMeta.fps} fps)`}
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-900/40 py-16 text-center px-6">
              <Video className="h-10 w-10 text-slate-500 mb-3" />
              <p className="text-sm font-semibold text-slate-200">No traffic video loaded yet</p>
              <p className="text-xs text-slate-400 mt-1 max-w-md">
                Upload a local road clip OR click <strong>Generate Demo Traffic Clip</strong> above to test calibrated
                tracking immediately on your laptop.
              </p>
            </div>
          )}
        </div>

        {/* Calibration Controls */}
        <div className="ag-card lg:col-span-4 space-y-4">
          <h2 className="text-sm font-semibold text-white">Step 2: Configure Calibration &amp; Limit</h2>
          <div>
            <label className="ag-label">Reference Distance (meters)</label>
            <input
              type="number"
              min="0.5"
              step="0.5"
              className="ag-input"
              value={refDistanceM}
              onChange={(e) => setRefDistanceM(e.target.value)}
            />
            <p className="text-[11px] text-slate-500 mt-1">
              Scale: {points.length === 2 && Number(refDistanceM) > 0
                ? `${(pixelDist / Number(refDistanceM)).toFixed(2)} px / meter`
                : 'Select 2 points on frame'}
            </p>
          </div>
          <div>
            <label className="ag-label">Overspeed Alert Limit (km/h)</label>
            <input
              type="number"
              min="10"
              max="200"
              className="ag-input"
              value={speedLimit}
              onChange={(e) => setSpeedLimit(e.target.value)}
            />
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="space-y-2.5 pt-2">
            <button
              disabled={busy || !videoToken || points.length < 2}
              onClick={() => handleAnalyze(true)}
              className="ag-btn-primary w-full"
            >
              <Play className="h-4 w-4" />
              {busy ? 'Processing Video Frames...' : 'Analyze (Calibrated km/h)'}
            </button>
            <button
              disabled={busy || !videoToken}
              onClick={() => handleAnalyze(false)}
              className="ag-btn-secondary w-full text-xs"
            >
              Run Uncalibrated (px/s only)
            </button>
          </div>

          <div className="rounded-xl bg-slate-900/70 border border-slate-800 p-3 text-[11px] text-slate-400 leading-relaxed">
            <p className="font-semibold text-slate-200 mb-1">Tip for B.Tech Demo:</p>
            Click <strong>Generate Demo Traffic Clip</strong> — it creates a synthetic multi-lane road video with
            marked 10-meter calibration ticks (20 px = 1 m) and pre-populates the calibration points so you can show
            calibrated tracking &amp; overspeed alerts in one click.
          </div>
        </div>
      </div>

      {/* Analysis Result */}
      {result && (
        <div className="ag-card space-y-5 border-cyan-500/40">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-2.5">
              <h2 className="text-base font-bold text-white">Latest Analysis Results</h2>
              <SourceBadge source={result.source_type} />
            </div>
            <span className="text-xs text-slate-400 font-mono">
              {result.frames_processed} frames processed · {result.fps} fps
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3">
              <p className="text-[11px] text-slate-400">Vehicles Tracked</p>
              <p className="font-mono text-2xl font-bold text-white mt-0.5">{result.vehicles_detected}</p>
            </div>
            <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3">
              <p className="text-[11px] text-slate-400">Overspeed Count</p>
              <p className={`font-mono text-2xl font-bold mt-0.5 ${result.overspeed_count > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
                {result.overspeed_count}
              </p>
            </div>
            <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3">
              <p className="text-[11px] text-slate-400">Max Est. Speed</p>
              <p className="font-mono text-2xl font-bold text-cyan-400 mt-0.5">
                {result.max_speed_kmh !== null ? `${result.max_speed_kmh} km/h` : 'UNCAL'}
              </p>
            </div>
            <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-3">
              <p className="text-[11px] text-slate-400">Avg Est. Speed</p>
              <p className="font-mono text-2xl font-bold text-white mt-0.5">
                {result.avg_speed_kmh !== null ? `${result.avg_speed_kmh} km/h` : 'UNCAL'}
              </p>
            </div>
          </div>

          {result.preview_image_url && (
            <div>
              <p className="text-xs font-medium text-slate-300 mb-2">
                Best Annotated Frame (Bounding Boxes, Unique Track IDs &amp; Speed Labels)
              </p>
              <img
                src={result.preview_image_url}
                alt="Annotated detection result"
                className="w-full rounded-xl border border-slate-700"
              />
            </div>
          )}

          <p className="text-xs text-amber-200/90 flex items-start gap-2 bg-amber-500/10 border border-amber-500/25 rounded-xl px-3.5 py-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            {result.accuracy_note}
          </p>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="py-2.5 pr-4">Track ID</th>
                  <th className="py-2.5 pr-4">Class</th>
                  <th className="py-2.5 pr-4">Frames</th>
                  <th className="py-2.5 pr-4">Avg Speed</th>
                  <th className="py-2.5 pr-4">Max Speed</th>
                  <th className="py-2.5 pr-4">Pixel Rate</th>
                  <th className="py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {result.detections.map((d: any) => (
                  <tr key={d.track_id} className="text-slate-200">
                    <td className="py-2.5 pr-4 font-mono font-semibold text-cyan-400">#{d.track_id}</td>
                    <td className="py-2.5 pr-4 uppercase">{d.vehicle_class}</td>
                    <td className="py-2.5 pr-4 font-mono">{d.frames_tracked}</td>
                    <td className="py-2.5 pr-4 font-mono">
                      {d.estimated_avg_speed_kmh !== null ? `${d.estimated_avg_speed_kmh} km/h` : '—'}
                    </td>
                    <td className="py-2.5 pr-4 font-mono">
                      {d.estimated_max_speed_kmh !== null ? `${d.estimated_max_speed_kmh} km/h` : '—'}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-slate-400">
                      {d.avg_pixel_rate_px_s !== null ? `${d.avg_pixel_rate_px_s} px/s` : '—'}
                    </td>
                    <td className="py-2.5">
                      <SeverityBadge severity={d.overspeed ? 'critical' : d.is_calibrated ? 'optimal' : 'info'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Session History */}
      <div className="ag-card">
        <h2 className="text-sm font-semibold text-white mb-4">Detection Session History</h2>
        {sessions.length === 0 ? (
          <p className="text-xs text-slate-400 py-6 text-center">No speed detection sessions recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Date</th>
                  <th className="py-2 pr-4">Mode</th>
                  <th className="py-2 pr-4">Vehicles</th>
                  <th className="py-2 pr-4">Overspeed</th>
                  <th className="py-2 pr-4">Max Speed</th>
                  <th className="py-2">Limit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {sessions.map((s) => (
                  <tr key={s.id} className="text-slate-200">
                    <td className="py-2.5 pr-4 font-mono text-slate-400">
                      {new Date(s.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-4"><SourceBadge source={s.source_type} /></td>
                    <td className="py-2.5 pr-4 font-mono">{s.vehicles_detected}</td>
                    <td className="py-2.5 pr-4 font-mono">{s.overspeed_count}</td>
                    <td className="py-2.5 pr-4 font-mono">
                      {s.max_speed_kmh !== null ? `${s.max_speed_kmh} km/h` : 'Uncalibrated'}
                    </td>
                    <td className="py-2.5 font-mono">{s.speed_limit_kmh} km/h</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
