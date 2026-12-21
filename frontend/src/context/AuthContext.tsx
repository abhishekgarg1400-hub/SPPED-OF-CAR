import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch, getToken, setToken } from '../lib/api';

export interface UserProfile {
  id: number;
  full_name: string;
  email: string;
  role: string;
  operation_mode: string;
  alert_email_enabled: boolean;
  speed_alert_threshold_offset: number;
  weights: {
    engine: number;
    tyre: number;
    oil: number;
    exterior: number;
    maintenance: number;
  };
}

export interface VehicleSummary {
  id: number;
  name: string;
  make: string;
  model: string;
  year: number;
  license_plate: string;
  vin?: string | null;
  fuel_type: string;
  vehicle_type: string;
  odometer_km: number;
  color: string;
  recommended_psi_min: number;
  recommended_psi_max: number;
  speed_limit_kmh: number;
  oil_change_interval_km: number;
  latest_health_score: number | null;
  latest_health_category: string;
  data_completeness_pct: number;
}

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  vehicles: VehicleSummary[];
  selectedVehicleId: number | null;
  selectedVehicle: VehicleSummary | null;
  unreadAlerts: number;
  setSelectedVehicleId: (id: number) => void;
  refreshVehicles: () => Promise<VehicleSummary[]>;
  refreshAlertsCount: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [vehicles, setVehicles] = useState<VehicleSummary[]>([]);
  const [selectedVehicleId, setSelectedVehicleIdState] = useState<number | null>(() => {
    const saved = localStorage.getItem('autoguard_vehicle_id');
    return saved ? Number(saved) : null;
  });
  const [unreadAlerts, setUnreadAlerts] = useState(0);

  const setSelectedVehicleId = (id: number) => {
    setSelectedVehicleIdState(id);
    localStorage.setItem('autoguard_vehicle_id', String(id));
  };

  const refreshVehicles = useCallback(async (): Promise<VehicleSummary[]> => {
    try {
      const list = await apiFetch<VehicleSummary[]>('/api/vehicles');
      setVehicles(list);
      if (list.length > 0) {
        setSelectedVehicleIdState((prev) => {
          if (prev && list.some((v) => v.id === prev)) return prev;
          localStorage.setItem('autoguard_vehicle_id', String(list[0].id));
          return list[0].id;
        });
      }
      return list;
    } catch {
      return [];
    }
  }, []);

  const refreshAlertsCount = useCallback(async () => {
    try {
      const res = await apiFetch<{ unread_count: number }>('/api/alerts?unread_only=true');
      setUnreadAlerts(res.unread_count);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    const init = async () => {
      const token = getToken();
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const profile = await apiFetch<UserProfile>('/api/auth/me');
        setUser(profile);
        await Promise.all([refreshVehicles(), refreshAlertsCount()]);
      } catch {
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [refreshVehicles, refreshAlertsCount]);

  const login = async (email: string, password: string) => {
    const res = await apiFetch('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setToken(res.access_token);
    setUser(res.user);
    await Promise.all([refreshVehicles(), refreshAlertsCount()]);
  };

  const register = async (fullName: string, email: string, password: string) => {
    const res = await apiFetch('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
    setToken(res.access_token);
    setUser(res.user);
    await Promise.all([refreshVehicles(), refreshAlertsCount()]);
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    setVehicles([]);
    setUnreadAlerts(0);
    setSelectedVehicleIdState(null);
    localStorage.removeItem('autoguard_vehicle_id');
  };

  const selectedVehicle = vehicles.find((v) => v.id === selectedVehicleId) || vehicles[0] || null;

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        vehicles,
        selectedVehicleId: selectedVehicle?.id ?? null,
        selectedVehicle,
        unreadAlerts,
        setSelectedVehicleId,
        refreshVehicles,
        refreshAlertsCount,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
