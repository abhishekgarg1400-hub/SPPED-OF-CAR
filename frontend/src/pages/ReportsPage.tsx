import React, { useEffect, useState } from 'react';
import { FileDown, FileText } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch, downloadPdf } from '../lib/api';
import { HealthRadialGauge, NoticeBanner, PageHeader } from '../components/UI';

export const ReportsPage: React.FC = () => {
  const { selectedVehicleId, selectedVehicle } = useAuth();
  const [preview, setPreview] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    if (!selectedVehicleId) return;
    setError('');
    setSuccess('');
    apiFetch(`/api/reports/preview?vehicle_id=${selectedVehicleId}`)
      .then(setPreview)
      .catch((err: any) => setError(err.message || 'Could not load report preview'));
  }, [selectedVehicleId]);

  const handleDownload = async () => {
    if (!selectedVehicleId || !selectedVehicle) return;
    setBusy(true);
    setError('');
    setSuccess('');
    try {
      const fname = `AutoGuard_${selectedVehicle.license_plate}_Health_Report.pdf`;
      await downloadPdf(selectedVehicleId, fname);
      setSuccess(`Report downloaded: ${fname}`);
    } catch (err: any) {
      setError(err.message || 'Failed to download PDF report.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="PDF Vehicle Health Reports"
        subtitle="Generate a downloadable, presentation-ready PDF report containing telemetry, scores, CV scans, DTCs, alerts, and disclaimers."
        actions={
          <button disabled={busy || !selectedVehicleId} onClick={handleDownload} className="ag-btn-primary">
            <FileDown className="h-4 w-4" />
            {busy ? 'Generating PDF...' : 'Download PDF Report'}
          </button>
        }
      />

      {error && <NoticeBanner tone="danger" title="PDF Report Error">{error}</NoticeBanner>}
      {success && <NoticeBanner tone="success">{success}</NoticeBanner>}

      {preview && (
        <div className="ag-card space-y-6">
          <div className="flex flex-col md:flex-row items-center justify-between gap-6 border-b border-slate-800 pb-6">
            <div>
              <div className="inline-flex items-center gap-2 text-cyan-400 text-xs font-semibold uppercase mb-2">
                <FileText className="h-4 w-4" />
                Report Preview
              </div>
              <h2 className="text-2xl font-bold text-white">{preview.vehicle.name}</h2>
              <p className="text-sm text-slate-400">
                {preview.vehicle.make} {preview.vehicle.model} ({preview.vehicle.year}) · {preview.vehicle.license_plate} ·{' '}
                {preview.vehicle.odometer_km.toLocaleString()} km
              </p>
            </div>
            <HealthRadialGauge score={preview.health.overall_score} category={preview.health.category} size={156} />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {[
              ['Active DTCs', preview.counts.active_dtcs],
              ['Damage Scans', preview.counts.damage_inspections],
              ['Speed Sessions', preview.counts.speed_sessions],
              ['Alerts Logged', preview.counts.alerts],
              ['Service Logs', preview.counts.maintenance_records],
            ].map(([label, val]) => (
              <div key={String(label)} className="rounded-xl bg-slate-900/70 border border-slate-800 p-3.5 text-center">
                <p className="text-[11px] text-slate-400">{label}</p>
                <p className="font-mono text-2xl font-bold text-white mt-1">{val}</p>
              </div>
            ))}
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-semibold text-white">Included Recommendations</h3>
            {(preview.health.recommendations || []).map((r: string, idx: number) => (
              <p key={idx} className="text-xs text-slate-300 bg-slate-900/50 border border-slate-800 rounded-lg px-3.5 py-2">
                • {r}
              </p>
            ))}
          </div>

          <NoticeBanner tone="info" title="Included Provenance & Engineering Disclaimers">
            The exported PDF is generated locally with ReportLab (free, zero cloud cost) and clearly labels simulated
            telemetry vs. manual entries vs. 2D computer-vision estimates.
          </NoticeBanner>
        </div>
      )}
    </div>
  );
};
