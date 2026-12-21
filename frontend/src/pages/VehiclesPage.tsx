import React, { useState } from 'react';
import { Car, Plus, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { PageHeader, SeverityBadge } from '../components/UI';

const initialForm = {
  name: '',
  make: '',
  model: '',
  year: 2024,
  license_plate: '',
  fuel_type: 'Petrol',
  vehicle_type: 'Sedan',
  odometer_km: 12000,
  color: 'Metallic Gray',
  recommended_psi_min: 30,
  recommended_psi_max: 35,
  speed_limit_kmh: 80,
  oil_change_interval_km: 10000,
};

export const VehiclesPage: React.FC = () => {
  const { vehicles, refreshVehicles, setSelectedVehicleId, selectedVehicleId } = useAuth();
  const [form, setForm] = useState(initialForm);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    const payload = {
      ...form,
      name: form.name.trim(),
      make: form.make.trim(),
      model: form.model.trim(),
      license_plate: form.license_plate.trim().toUpperCase(),
      year: Number(form.year),
      odometer_km: Number(form.odometer_km),
      recommended_psi_min: Number(form.recommended_psi_min),
      recommended_psi_max: Number(form.recommended_psi_max),
      speed_limit_kmh: Number(form.speed_limit_kmh),
      oil_change_interval_km: Number(form.oil_change_interval_km),
    };

    if (!payload.name || !payload.make || !payload.model || !payload.license_plate) {
      setError('Please fill in Nickname, Make, Model, and License Plate.');
      return;
    }
    if (payload.recommended_psi_min >= payload.recommended_psi_max) {
      setError('Min Tyre PSI must be less than Max Tyre PSI.');
      return;
    }

    setSaving(true);
    try {
      const created = await apiFetch('/api/vehicles', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      await refreshVehicles();
      setSelectedVehicleId(created.id);
      setForm(initialForm);
      setShowForm(false);
      setSuccess(`Vehicle "${created.name}" (${created.license_plate}) registered and selected!`);
    } catch (err: any) {
      setError(err.message || 'Failed to register vehicle. Ensure the backend server is running.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this vehicle and all its telemetry history?')) return;
    try {
      await apiFetch(`/api/vehicles/${id}`, { method: 'DELETE' });
      await refreshVehicles();
    } catch (err: any) {
      setError(err.message || 'Failed to delete vehicle.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vehicle Management"
        subtitle="Register multiple vehicles and configure individual tyre PSI ranges, speed limits, and oil change intervals."
        actions={
          <button onClick={() => { setShowForm((s) => !s); setError(''); }} className="ag-btn-primary">
            <Plus className="h-4 w-4" />
            {showForm ? 'Close Form' : 'Register Vehicle'}
          </button>
        }
      />

      {success && (
        <div className="rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-200">
          {success}
        </div>
      )}
      {!showForm && error && (
        <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      {showForm && (
        <form onSubmit={handleSubmit} className="ag-card space-y-4 border-cyan-500/30">
          <h2 className="text-sm font-semibold text-white">Add New Vehicle Profile</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="ag-label">Nickname</label>
              <input className="ag-input" required placeholder="Daily Commuter" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <label className="ag-label">Make</label>
              <input className="ag-input" required placeholder="Toyota" value={form.make} onChange={(e) => setForm({ ...form, make: e.target.value })} />
            </div>
            <div>
              <label className="ag-label">Model</label>
              <input className="ag-input" required placeholder="Corolla Altis" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} />
            </div>
            <div>
              <label className="ag-label">License Plate</label>
              <input className="ag-input" required placeholder="MH-14-AB-1234" value={form.license_plate} onChange={(e) => setForm({ ...form, license_plate: e.target.value })} />
            </div>
            <div>
              <label className="ag-label">Year</label>
              <input className="ag-input" type="number" min={1980} max={2030} value={form.year} onChange={(e) => setForm({ ...form, year: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Fuel Type</label>
              <select className="ag-input" value={form.fuel_type} onChange={(e) => setForm({ ...form, fuel_type: e.target.value })}>
                <option>Petrol</option>
                <option>Diesel</option>
                <option>Hybrid</option>
                <option>EV</option>
                <option>CNG</option>
              </select>
            </div>
            <div>
              <label className="ag-label">Body Type</label>
              <select className="ag-input" value={form.vehicle_type} onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })}>
                <option>Sedan</option>
                <option>SUV</option>
                <option>Hatchback</option>
                <option>Truck</option>
                <option>Motorcycle</option>
              </select>
            </div>
            <div>
              <label className="ag-label">Odometer (km)</label>
              <input className="ag-input" type="number" min={0} value={form.odometer_km} onChange={(e) => setForm({ ...form, odometer_km: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Min Tyre PSI</label>
              <input className="ag-input" type="number" step="0.5" value={form.recommended_psi_min} onChange={(e) => setForm({ ...form, recommended_psi_min: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Max Tyre PSI</label>
              <input className="ag-input" type="number" step="0.5" value={form.recommended_psi_max} onChange={(e) => setForm({ ...form, recommended_psi_max: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Speed Limit (km/h)</label>
              <input className="ag-input" type="number" min={20} max={200} value={form.speed_limit_kmh} onChange={(e) => setForm({ ...form, speed_limit_kmh: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Oil Change Interval (km)</label>
              <input className="ag-input" type="number" min={1000} value={form.oil_change_interval_km} onChange={(e) => setForm({ ...form, oil_change_interval_km: Number(e.target.value) })} />
            </div>
          </div>
          {error && <p className="text-xs text-rose-400">{error}</p>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="ag-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="ag-btn-primary">
              {saving ? 'Saving...' : 'Save Vehicle'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {vehicles.map((v) => {
          const active = v.id === selectedVehicleId;
          return (
            <div
              key={v.id}
              className={`ag-card transition-all ${active ? 'border-cyan-500/60 ring-1 ring-cyan-500/20' : ''}`}
            >
              <div className="flex items-start justify-between gap-2 mb-3">
                <div className="flex items-center gap-3">
                  <div className="rounded-xl bg-cyan-500/15 p-2.5 text-cyan-400">
                    <Car className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-white">{v.name}</h3>
                    <p className="text-xs text-slate-400">
                      {v.make} {v.model} ({v.year})
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => handleDelete(v.id)}
                  title="Delete vehicle"
                  className="rounded-lg p-1.5 text-slate-500 hover:text-rose-400 hover:bg-rose-500/10"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2.5 text-xs my-4">
                <div className="rounded-lg bg-slate-900/80 border border-slate-800 px-3 py-2">
                  <span className="text-slate-500 block text-[10px]">PLATE</span>
                  <span className="font-mono font-semibold text-slate-200">{v.license_plate}</span>
                </div>
                <div className="rounded-lg bg-slate-900/80 border border-slate-800 px-3 py-2">
                  <span className="text-slate-500 block text-[10px]">ODOMETER</span>
                  <span className="font-mono font-semibold text-slate-200">{v.odometer_km.toLocaleString()} km</span>
                </div>
                <div className="rounded-lg bg-slate-900/80 border border-slate-800 px-3 py-2">
                  <span className="text-slate-500 block text-[10px]">TYRE RANGE</span>
                  <span className="font-mono font-semibold text-slate-200">
                    {v.recommended_psi_min}–{v.recommended_psi_max} PSI
                  </span>
                </div>
                <div className="rounded-lg bg-slate-900/80 border border-slate-800 px-3 py-2">
                  <span className="text-slate-500 block text-[10px]">SPEED LIMIT</span>
                  <span className="font-mono font-semibold text-slate-200">{v.speed_limit_kmh} km/h</span>
                </div>
              </div>

              <div className="flex items-center justify-between pt-3 border-t border-slate-800">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-bold text-white">
                    {v.latest_health_score !== null ? `${v.latest_health_score.toFixed(1)}/100` : '—'}
                  </span>
                  <SeverityBadge severity={v.latest_health_category === 'Excellent' ? 'optimal' : v.latest_health_category === 'Critical' ? 'critical' : v.latest_health_category === 'Needs Attention' ? 'warning' : 'info'} />
                </div>
                <button
                  onClick={() => setSelectedVehicleId(v.id)}
                  className={`text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors ${
                    active ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white bg-slate-800/70'
                  }`}
                >
                  {active ? 'Active' : 'Select'}
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
