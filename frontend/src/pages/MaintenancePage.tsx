import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Wrench } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { PageHeader, SeverityBadge } from '../components/UI';

export const MaintenancePage: React.FC = () => {
  const { selectedVehicleId, selectedVehicle, refreshAlertsCount, refreshVehicles } = useAuth();
  const [data, setData] = useState<any>(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    service_type: 'Engine Oil & Filter Change',
    description: '',
    service_provider: '',
    cost: 3500,
    odometer_km: 25000,
    next_due_km: 35000,
    status: 'completed',
  });

  const load = async () => {
    if (!selectedVehicleId) return;
    const res = await apiFetch(`/api/maintenance?vehicle_id=${selectedVehicleId}`);
    setData(res);
  };

  useEffect(() => {
    load();
    if (selectedVehicle) {
      setForm((f) => ({
        ...f,
        odometer_km: selectedVehicle.odometer_km,
        next_due_km: selectedVehicle.odometer_km + selectedVehicle.oil_change_interval_km,
      }));
    }
  }, [selectedVehicleId]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedVehicleId) return;
    await apiFetch('/api/maintenance', {
      method: 'POST',
      body: JSON.stringify({ vehicle_id: selectedVehicleId, ...form }),
    });
    setShowForm(false);
    await Promise.all([load(), refreshAlertsCount(), refreshVehicles()]);
  };

  const handleStatus = async (id: number, status: string) => {
    await apiFetch(`/api/maintenance/${id}/status?status=${status}`, { method: 'PATCH' });
    await Promise.all([load(), refreshVehicles()]);
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/api/maintenance/${id}`, { method: 'DELETE' });
    await Promise.all([load(), refreshVehicles()]);
  };

  const items = data?.items || [];
  const chartData = items.slice(0, 8).map((m: any) => ({
    name: m.service_type.slice(0, 14),
    cost: m.cost,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Maintenance History"
        subtitle="Log completed servicing, track upcoming intervals, monitor overdue items, and inspect service spending."
        actions={
          <button onClick={() => setShowForm((s) => !s)} className="ag-btn-primary">
            <Plus className="h-4 w-4" />
            {showForm ? 'Close Form' : 'Log Service Record'}
          </button>
        }
      />

      {showForm && (
        <form onSubmit={handleCreate} className="ag-card space-y-4 border-cyan-500/30">
          <h2 className="text-sm font-semibold text-white">New Service Record</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div>
              <label className="ag-label">Service Type</label>
              <input className="ag-input" required value={form.service_type} onChange={(e) => setForm({ ...form, service_type: e.target.value })} />
            </div>
            <div>
              <label className="ag-label">Service Provider</label>
              <input className="ag-input" placeholder="Authorized Service Center" value={form.service_provider} onChange={(e) => setForm({ ...form, service_provider: e.target.value })} />
            </div>
            <div>
              <label className="ag-label">Odometer (km)</label>
              <input type="number" className="ag-input font-mono" value={form.odometer_km} onChange={(e) => setForm({ ...form, odometer_km: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Next Due (km)</label>
              <input type="number" className="ag-input font-mono" value={form.next_due_km} onChange={(e) => setForm({ ...form, next_due_km: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Cost (₹ / local currency)</label>
              <input type="number" min={0} className="ag-input font-mono" value={form.cost} onChange={(e) => setForm({ ...form, cost: Number(e.target.value) })} />
            </div>
            <div>
              <label className="ag-label">Status</label>
              <select className="ag-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="completed">Completed</option>
                <option value="scheduled">Scheduled</option>
                <option value="overdue">Overdue</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="ag-label">Description</label>
              <input className="ag-input" placeholder="Parts replaced, inspection notes..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="ag-btn-secondary">Cancel</button>
            <button type="submit" className="ag-btn-primary">Save Record</button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="ag-card">
          <p className="text-xs text-slate-400">Total Service Records</p>
          <p className="font-mono text-2xl font-bold text-white mt-1">{items.length}</p>
        </div>
        <div className="ag-card">
          <p className="text-xs text-slate-400">Overdue Services</p>
          <p className={`font-mono text-2xl font-bold mt-1 ${(data?.overdue_count ?? 0) > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
            {data?.overdue_count ?? 0}
          </p>
        </div>
        <div className="ag-card">
          <p className="text-xs text-slate-400">Total Logged Spend</p>
          <p className="font-mono text-2xl font-bold text-cyan-400 mt-1">
            ₹{(data?.total_cost ?? 0).toLocaleString()}
          </p>
        </div>
      </div>

      {chartData.length > 0 && (
        <div className="ag-card">
          <h2 className="text-sm font-semibold text-white mb-4">Service Cost Breakdown</h2>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0D1321', borderColor: '#334155', borderRadius: '12px', fontSize: '12px' }} />
                <Bar dataKey="cost" fill="#00D4FF" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <div className="ag-card">
        <h2 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
          <Wrench className="h-4 w-4 text-slate-400" />
          Service Logs
        </h2>
        {items.length === 0 ? (
          <p className="text-xs text-slate-400 py-8 text-center">No maintenance records logged yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Service</th>
                  <th className="py-2 pr-4">Odometer</th>
                  <th className="py-2 pr-4">Next Due</th>
                  <th className="py-2 pr-4">Cost</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {items.map((m: any) => (
                  <tr key={m.id} className="text-slate-200">
                    <td className="py-3 pr-4">
                      <p className="font-semibold text-white">{m.service_type}</p>
                      <p className="text-[11px] text-slate-400">{m.description || m.service_provider || '—'}</p>
                    </td>
                    <td className="py-3 pr-4 font-mono">{m.odometer_km.toLocaleString()} km</td>
                    <td className="py-3 pr-4 font-mono text-slate-400">
                      {m.next_due_km ? `${m.next_due_km.toLocaleString()} km` : '—'}
                    </td>
                    <td className="py-3 pr-4 font-mono">₹{m.cost.toLocaleString()}</td>
                    <td className="py-3 pr-4"><SeverityBadge severity={m.status} /></td>
                    <td className="py-3 text-right whitespace-nowrap space-x-2">
                      {m.status !== 'completed' && (
                        <button
                          onClick={() => handleStatus(m.id, 'completed')}
                          className="text-[11px] text-emerald-400 hover:underline"
                        >
                          Mark Done
                        </button>
                      )}
                      <button onClick={() => handleDelete(m.id)} className="text-slate-500 hover:text-rose-400 align-middle">
                        <Trash2 className="h-3.5 w-3.5 inline" />
                      </button>
                    </td>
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
