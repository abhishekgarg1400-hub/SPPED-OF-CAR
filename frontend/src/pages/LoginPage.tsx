import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, ShieldCheck, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const LoginPage: React.FC = () => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('demo@autoguard.ai');
  const [password, setPassword] = useState('AutoGuard123!');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { login, register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register(fullName, email, password);
      }
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Authentication failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoLogin = async () => {
    setError('');
    setEmail('demo@autoguard.ai');
    setPassword('AutoGuard123!');
    setSubmitting(true);
    try {
      await login('demo@autoguard.ai', 'AutoGuard123!');
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Demo login failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[#070B14] relative overflow-hidden">
      <div className="absolute -top-40 -left-40 h-[520px] w-[520px] rounded-full bg-cyan-500/10 blur-[120px]" />
      <div className="absolute -bottom-40 -right-40 h-[520px] w-[520px] rounded-full bg-emerald-500/10 blur-[120px]" />

      <div className="relative w-full max-w-5xl grid md:grid-cols-2 gap-8 items-center">
        {/* Left Hero */}
        <div className="space-y-6 p-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3.5 py-1.5 text-xs font-semibold text-cyan-300">
            <ShieldCheck className="h-4 w-4" />
            Zero-Cost AI Vehicle Intelligence Platform
          </div>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white leading-[1.1]">
            AutoGuard <span className="text-cyan-400">AI</span>
          </h1>
          <p className="text-slate-300 text-sm sm:text-base leading-relaxed">
            Smart vehicle health, computer vision speed estimation, exterior damage detection,
            tyre &amp; oil monitoring simulation, ML anomaly diagnostics, and downloadable PDF health reports.
          </p>
          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              ['CV Speed Detection', 'Calibrated px-to-meter tracking'],
              ['Damage Inspection', 'OpenCV surface anomaly boxes'],
              ['ML Diagnostics', 'IsolationForest + DTC decoder'],
              ['100% Free Stack', 'FastAPI + SQLite + React'],
            ].map(([title, desc]) => (
              <div key={title} className="rounded-xl border border-slate-800/80 bg-[#0D1321]/80 p-3.5">
                <p className="text-xs font-semibold text-white">{title}</p>
                <p className="text-[11px] text-slate-400 mt-0.5">{desc}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Right Auth Card */}
        <div className="ag-card p-6 sm:p-8 border-slate-700/70">
          <div className="flex rounded-xl bg-slate-900/90 p-1 mb-6 border border-slate-800">
            {(['login', 'register'] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => {
                  setMode(m);
                  setError('');
                }}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold uppercase tracking-wide transition-all ${
                  mode === m
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/30'
                    : 'text-slate-400 hover:text-slate-200 border border-transparent'
                }`}
              >
                {m === 'login' ? 'Sign In' : 'Create Account'}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="ag-label">Full Name</label>
                <input
                  type="text"
                  required
                  className="ag-input"
                  placeholder="Arjun Mehta"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
            )}
            <div>
              <label className="ag-label">Email Address</label>
              <input
                type="email"
                required
                className="ag-input"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div>
              <label className="ag-label">Password</label>
              <input
                type="password"
                required
                minLength={6}
                className="ag-input"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>

            {error && (
              <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
                {error}
              </div>
            )}

            <button type="submit" disabled={submitting} className="ag-btn-primary w-full py-3">
              {submitting ? 'Authenticating...' : mode === 'login' ? 'Sign In to AutoGuard AI' : 'Create Free Account'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-5 pt-5 border-t border-slate-800">
            <button
              type="button"
              onClick={handleDemoLogin}
              disabled={submitting}
              className="ag-btn-secondary w-full border-purple-500/30 bg-purple-500/10 text-purple-200 hover:bg-purple-500/20"
            >
              <Sparkles className="h-4 w-4" />
              Instant Demo Account (3 Sample Vehicles)
            </button>
            <p className="text-[11px] text-slate-500 text-center mt-2">
              Demo login: <code className="text-slate-400">demo@autoguard.ai</code> /{' '}
              <code className="text-slate-400">AutoGuard123!</code>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
