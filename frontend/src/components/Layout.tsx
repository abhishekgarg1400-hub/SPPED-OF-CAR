import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  Car,
  ChevronDown,
  CircleDot,
  Cpu,
  Droplets,
  FileDown,
  Home,
  LogOut,
  Menu,
  ScanEye,
  Search,
  Settings,
  Sparkles,
  Video,
  Wrench,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const NAV_ITEMS = [
  { to: '/', label: 'Diagnostic Dashboard', icon: Home },
  { to: '/vehicles', label: 'Vehicles', icon: Car },
  { to: '/speed', label: 'Speed Detection', icon: Video },
  { to: '/damage', label: 'Damage Detection', icon: ScanEye },
  { to: '/tyres', label: 'Tyre Monitoring', icon: CircleDot },
  { to: '/oil', label: 'Engine Oil', icon: Droplets },
  { to: '/diagnostics', label: 'Engine Diagnostics', icon: Cpu },
  { to: '/health', label: 'Health Score', icon: Activity },
  { to: '/maintenance', label: 'Maintenance', icon: Wrench },
  { to: '/reports', label: 'PDF Reports', icon: FileDown },
  { to: '/alerts', label: 'Alerts', icon: Bell, badge: true },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC = () => {
  const { user, vehicles, selectedVehicleId, setSelectedVehicleId, unreadAlerts, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim().toLowerCase();
    if (!q) return;
    const match = NAV_ITEMS.find((i) => i.label.toLowerCase().includes(q));
    if (match) {
      navigate(match.to);
      setSearchQuery('');
    } else {
      navigate('/alerts');
    }
  };

  const initials = (user?.full_name || 'AG')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen flex bg-[#131622] text-slate-100">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sleek Icon-Rail Sidebar (matches Behance reference!) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex flex-col w-64 lg:w-[76px] border-r border-white/[0.06] bg-[#161926]/95 backdrop-blur-xl transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Logo Mark */}
        <div className="flex items-center justify-between lg:justify-center h-[72px] px-5 lg:px-0">
          <NavLink to="/" className="flex items-center gap-3 group" title="AutoGuard AI">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#5C8DFF] to-[#87B1FF] shadow-[0_4px_20px_rgba(92,141,255,0.4)]">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <span className="lg:hidden text-sm font-extrabold tracking-wide text-white">
              AUTOGUARD <span className="text-[#6B97FF]">AI</span>
            </span>
          </NavLink>
          <button
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Navigation Icons (Active = crisp white circular pill!) */}
        <nav className="flex-1 overflow-y-auto px-3 lg:px-0 py-3 flex flex-col lg:items-center gap-1.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon, badge }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              title={label}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `relative flex items-center gap-3 rounded-full lg:h-11 lg:w-11 px-4 lg:px-0 lg:justify-center text-sm font-medium transition-all duration-200 ${
                  isActive
                    ? 'bg-white text-[#131622] shadow-[0_6px_22px_rgba(255,255,255,0.22)]'
                    : 'text-slate-400 hover:text-white hover:bg-white/[0.07]'
                }`
              }
            >
              <Icon className="h-[18px] w-[18px] shrink-0" />
              <span className="lg:hidden truncate">{label}</span>
              {badge && unreadAlerts > 0 && (
                <span className="lg:absolute lg:top-1.5 lg:right-1.5 flex h-2.5 w-2.5 rounded-full bg-[#FF7A30] ring-2 ring-[#161926]" />
              )}
            </NavLink>
          ))}
        </nav>

        {/* Logout */}
        <div className="py-4 px-3 lg:px-0 flex lg:justify-center border-t border-white/[0.06]">
          <button
            onClick={handleLogout}
            title="Sign out"
            className="flex items-center gap-3 lg:justify-center lg:h-10 lg:w-10 px-4 lg:px-0 py-2 rounded-full text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 transition-colors text-sm"
          >
            <LogOut className="h-[18px] w-[18px]" />
            <span className="lg:hidden">Sign out</span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Clean Minimal Top Bar */}
        <header className="sticky top-0 z-20 flex items-center justify-between h-[72px] px-4 sm:px-7 bg-[#131622]/80 backdrop-blur-xl border-b border-white/[0.05]">
          <div className="flex items-center gap-4 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden rounded-full p-2 text-slate-400 hover:text-white hover:bg-white/10"
            >
              <Menu className="h-5 w-5" />
            </button>

            {vehicles.length > 0 && (
              <div className="relative flex items-center">
                <select
                  value={selectedVehicleId ?? ''}
                  onChange={(e) => setSelectedVehicleId(Number(e.target.value))}
                  className="appearance-none bg-transparent pr-7 pl-1 py-1.5 text-sm font-semibold text-white focus:outline-none cursor-pointer max-w-[210px] truncate"
                >
                  {vehicles.map((v) => (
                    <option key={v.id} value={v.id} className="bg-[#1B1F2E] text-white">
                      {v.name}
                    </option>
                  ))}
                </select>
                <ChevronDown className="h-4 w-4 text-slate-400 pointer-events-none -ml-5" />
              </div>
            )}

            <span className="hidden md:inline-flex items-center gap-2 text-xs text-slate-400 border-l border-white/10 pl-4">
              <span className="h-1.5 w-1.5 rounded-full bg-[#5C8DFF]" />
              Zero-Cost Local AI Mode
            </span>
          </div>

          <div className="flex items-center gap-3">
            <form onSubmit={handleSearchSubmit} className="relative hidden sm:block">
              <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search modules..."
                className="w-48 md:w-64 rounded-full bg-[#222638]/90 border border-white/[0.06] pl-10 pr-4 py-2 text-xs text-slate-100 placeholder-slate-400 focus:outline-none focus:border-[#5C8DFF]/60"
              />
            </form>

            <NavLink
              to="/alerts"
              className="relative flex h-9 w-9 items-center justify-center rounded-full bg-[#222638]/90 border border-white/[0.06] text-slate-300 hover:text-white transition-colors"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadAlerts > 0 && (
                <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[#FF7A30]" />
              )}
            </NavLink>

            <NavLink
              to="/settings"
              title={user?.full_name || 'Profile'}
              className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-[#5C8DFF] to-[#3B63D6] text-xs font-bold text-white ring-2 ring-white/10"
            >
              {initials}
            </NavLink>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-7 max-w-[1480px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
