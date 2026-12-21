import React, { useEffect, useState } from 'react';
import { Bell, CheckCheck, Search, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiFetch } from '../lib/api';
import { PageHeader, SeverityBadge, SourceBadge } from '../components/UI';

export const AlertsPage: React.FC = () => {
  const { refreshAlertsCount } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [severity, setSeverity] = useState('');
  const [component, setComponent] = useState('');
  const [search, setSearch] = useState('');
  const [unreadOnly, setUnreadOnly] = useState(false);

  const load = async () => {
    const params = new URLSearchParams();
    if (severity) params.set('severity', severity);
    if (component) params.set('component', component);
    if (search.trim()) params.set('search', search.trim());
    if (unreadOnly) params.set('unread_only', 'true');
    const res = await apiFetch(`/api/alerts?${params.toString()}`);
    setItems(res.items);
  };

  useEffect(() => {
    load();
  }, [severity, component, unreadOnly]);

  const toggleRead = async (id: number) => {
    await apiFetch(`/api/alerts/${id}/read`, { method: 'PATCH' });
    await Promise.all([load(), refreshAlertsCount()]);
  };

  const markAllRead = async () => {
    await apiFetch('/api/alerts/mark-all-read', { method: 'POST' });
    await Promise.all([load(), refreshAlertsCount()]);
  };

  const remove = async (id: number) => {
    await apiFetch(`/api/alerts/${id}`, { method: 'DELETE' });
    await Promise.all([load(), refreshAlertsCount()]);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Alerts & Notifications"
        subtitle="Centralized feed of overspeed, tyre pressure, engine oil, DTC fault, exterior damage, and maintenance alerts."
        actions={
          <button onClick={markAllRead} className="ag-btn-secondary text-xs">
            <CheckCheck className="h-4 w-4 text-emerald-400" />
            Mark All Read
          </button>
        }
      />

      <div className="ag-card flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="h-4 w-4 text-slate-500 absolute left-3 top-3" />
          <input
            className="ag-input pl-9"
            placeholder="Search alerts..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && load()}
          />
        </div>
        <select className="ag-input w-auto" value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All Severities</option>
          <option value="critical">Critical</option>
          <option value="warning">Warning</option>
          <option value="info">Info</option>
        </select>
        <select className="ag-input w-auto" value={component} onChange={(e) => setComponent(e.target.value)}>
          <option value="">All Components</option>
          <option value="speed">Speed</option>
          <option value="tyre">Tyre</option>
          <option value="oil">Oil</option>
          <option value="engine">Engine</option>
          <option value="exterior">Exterior</option>
          <option value="maintenance">Maintenance</option>
        </select>
        <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} />
          Unread only
        </label>
        <button onClick={load} className="ag-btn-secondary text-xs py-2">Filter</button>
      </div>

      <div className="space-y-3">
        {items.length === 0 ? (
          <div className="ag-card py-12 text-center text-xs text-slate-400">
            <Bell className="h-8 w-8 text-slate-600 mx-auto mb-2" />
            No matching alerts found.
          </div>
        ) : (
          items.map((a) => (
            <div
              key={a.id}
              className={`ag-card flex flex-col sm:flex-row sm:items-start justify-between gap-4 ${
                !a.is_read ? 'border-cyan-500/40 bg-[#0F172A]' : 'opacity-75'
              }`}
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-2 flex-wrap">
                  {!a.is_read && <span className="h-2 w-2 rounded-full bg-cyan-400" />}
                  <span className="text-sm font-bold text-white">{a.title}</span>
                  <SeverityBadge severity={a.severity} />
                  <SourceBadge source={a.source} />
                  <span className="text-[11px] uppercase text-slate-400 font-semibold">{a.component}</span>
                </div>
                <p className="text-xs text-slate-300">{a.message}</p>
                <p className="text-xs text-emerald-300/90">
                  <strong>Recommended action:</strong> {a.recommended_action}
                </p>
                <p className="text-[11px] text-slate-500 font-mono">
                  {a.vehicle_name} · {new Date(a.created_at).toLocaleString()}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button onClick={() => toggleRead(a.id)} className="ag-btn-secondary text-xs py-1.5 px-3">
                  {a.is_read ? 'Mark Unread' : 'Mark Read'}
                </button>
                <button onClick={() => remove(a.id)} className="rounded-lg p-2 text-slate-500 hover:text-rose-400 hover:bg-rose-500/10">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
