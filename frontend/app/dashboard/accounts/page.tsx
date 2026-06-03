"use client";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, getErrorMessage } from "@/lib/api";
import {
  Plus, Users, Trash2, RefreshCw, CheckCircle, AlertCircle,
  Clock, Shield, Eye, EyeOff, X, Loader2,
} from "lucide-react";

interface Account {
  id: string;
  label: string;
  proxy_host: string | null;
  proxy_port: number | null;
  proxy_username: string | null;
  profile_name: string | null;
  profile_url: string | null;
  profile_picture_url: string | null;
  status: string;
  error_message: string | null;
  daily_connection_limit: number;
  daily_message_limit: number;
  connections_sent_today: number;
  messages_sent_today: number;
  is_active: boolean;
  created_at: string;
}

export default function AccountsPage() {
  const [showForm, setShowForm] = useState(false);
  const qc = useQueryClient();

  const { data: accounts = [], isLoading } = useQuery<Account[]>({
    queryKey: ["accounts"],
    queryFn: () => api.get("/accounts/").then(r => r.data),
    refetchInterval: 8000,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/accounts/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["accounts"] }),
  });

  const testMutation = useMutation({
    mutationFn: (id: string) => api.post(`/accounts/${id}/test`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["accounts"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">LinkedIn Accounts</h1>
          <p className="text-gray-400 text-sm mt-1">Connect via session cookie — one proxy per account for safety</p>
        </div>
        <button onClick={() => setShowForm(true)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" /> Add Account
        </button>
      </div>

      {isLoading ? (
        <div className="card text-center py-12 text-gray-400">Loading...</div>
      ) : accounts.length === 0 ? (
        <EmptyState onAdd={() => setShowForm(true)} />
      ) : (
        <div className="space-y-4">
          {accounts.map(account => (
            <AccountCard
              key={account.id}
              account={account}
              onDelete={() => deleteMutation.mutate(account.id)}
              onTest={() => testMutation.mutate(account.id)}
            />
          ))}
        </div>
      )}

      {showForm && <AddAccountForm onClose={() => setShowForm(false)} />}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  if (status === "connected") return (
    <span className="badge-green flex items-center gap-1"><CheckCircle className="w-3 h-3" /> Connected</span>
  );
  if (status === "error") return (
    <span className="badge-red flex items-center gap-1"><AlertCircle className="w-3 h-3" /> Error</span>
  );
  return <span className="badge-yellow flex items-center gap-1"><Clock className="w-3 h-3" /> Verifying...</span>;
}

function AccountCard({ account, onDelete, onTest }: {
  account: Account; onDelete: () => void; onTest: () => void;
}) {
  return (
    <div className="card">
      <div className="flex items-start justify-between">
        <div className="flex items-start gap-4">
          {account.profile_picture_url ? (
            <img src={account.profile_picture_url} alt="" className="w-11 h-11 rounded-full object-cover bg-gray-700 flex-shrink-0" />
          ) : (
            <div className="w-11 h-11 rounded-full bg-gray-700 flex items-center justify-center flex-shrink-0">
              <Users className="w-5 h-5 text-gray-400" />
            </div>
          )}
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="font-semibold text-white">{account.label}</h3>
              <StatusBadge status={account.status} />
            </div>
            {account.profile_name && (
              <p className="text-sm text-gray-400 mt-0.5">
                {account.profile_url
                  ? <a href={account.profile_url} target="_blank" rel="noopener noreferrer" className="hover:text-brand-400 transition-colors">{account.profile_name}</a>
                  : account.profile_name}
              </p>
            )}
            {account.proxy_host && (
              <p className="text-xs text-gray-500 mt-1 flex items-center gap-1">
                <Shield className="w-3 h-3" /> {account.proxy_host}:{account.proxy_port}
                {account.proxy_username && ` (${account.proxy_username})`}
              </p>
            )}
            {account.error_message && (
              <p className="text-xs text-red-400 mt-1 max-w-sm">{account.error_message}</p>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={onTest}
            disabled={account.status === "pending"}
            className="btn-secondary text-sm py-1.5 px-3 flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${account.status === "pending" ? "animate-spin" : ""}`} />
            Re-test
          </button>
          <button onClick={onDelete} className="p-2 text-gray-500 hover:text-red-400 transition-colors rounded">
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="mt-4 pt-4 border-t border-gray-800 grid grid-cols-2 gap-6">
        <div>
          <div className="flex justify-between text-xs text-gray-500 mb-1">
            <span>Connections today</span>
            <span>{account.connections_sent_today}/{account.daily_connection_limit}</span>
          </div>
          <div className="bg-gray-800 rounded-full h-1.5">
            <div className="bg-brand-500 h-1.5 rounded-full transition-all"
              style={{ width: `${Math.min(100, (account.connections_sent_today / account.daily_connection_limit) * 100)}%` }} />
          </div>
        </div>
        <div>
          <div className="flex justify-between text-xs text-gray-500 mb-1">
            <span>Messages today</span>
            <span>{account.messages_sent_today}/{account.daily_message_limit}</span>
          </div>
          <div className="bg-gray-800 rounded-full h-1.5">
            <div className="bg-green-500 h-1.5 rounded-full transition-all"
              style={{ width: `${Math.min(100, (account.messages_sent_today / account.daily_message_limit) * 100)}%` }} />
          </div>
        </div>
      </div>
    </div>
  );
}

function EmptyState({ onAdd }: { onAdd: () => void }) {
  return (
    <div className="card text-center py-14">
      <div className="w-14 h-14 bg-gray-800 rounded-full flex items-center justify-center mx-auto mb-4">
        <Users className="w-7 h-7 text-gray-500" />
      </div>
      <h3 className="text-white font-semibold mb-1">No accounts connected</h3>
      <p className="text-gray-400 text-sm mb-6 max-w-sm mx-auto">
        Connect LinkedIn using your session cookie. Each account gets its own proxy for safety.
      </p>
      <button onClick={onAdd} className="btn-primary inline-flex items-center gap-2">
        <Plus className="w-4 h-4" /> Connect Account
      </button>

      <div className="mt-8 p-4 bg-gray-800/50 rounded-lg text-left max-w-md mx-auto">
        <p className="text-xs font-semibold text-gray-300 mb-2">How to get your li_at cookie:</p>
        <ol className="text-xs text-gray-400 space-y-1.5 list-decimal list-inside">
          <li>Open LinkedIn in Chrome and log in</li>
          <li>Press F12 → Application tab → Cookies → linkedin.com</li>
          <li>Find <code className="text-brand-400 bg-gray-800 px-1 rounded">li_at</code> and copy its Value</li>
          <li>Paste it in the form below</li>
        </ol>
      </div>
    </div>
  );
}

function AddAccountForm({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    label: "",
    li_at_cookie: "",
    proxy_host: "",
    proxy_port: "",
    proxy_username: "",
    proxy_password: "",
    daily_connection_limit: "20",
    daily_message_limit: "50",
  });
  const [showCookie, setShowCookie] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.label.trim() || !form.li_at_cookie.trim()) {
      setError("Label and cookie are required");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await api.post("/accounts/", {
        label: form.label.trim(),
        li_at_cookie: form.li_at_cookie.trim(),
        proxy_host: form.proxy_host.trim() || null,
        proxy_port: form.proxy_port ? parseInt(form.proxy_port) : null,
        proxy_username: form.proxy_username.trim() || null,
        proxy_password: form.proxy_password.trim() || null,
        daily_connection_limit: parseInt(form.daily_connection_limit) || 20,
        daily_message_limit: parseInt(form.daily_message_limit) || 50,
      });
      qc.invalidateQueries({ queryKey: ["accounts"] });
      onClose();
    } catch (err) {
      setError(getErrorMessage(err));
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4 overflow-y-auto">
      <div className="bg-gray-900 border border-gray-800 rounded-xl w-full max-w-lg p-6 space-y-5 my-8">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-white">Connect LinkedIn Account</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        <div className="p-3 bg-blue-950/50 border border-blue-800/40 rounded-lg text-xs text-blue-300">
          Cookie auth is the most reliable method — no 2FA issues, lasts ~1 year. The connection is verified automatically in the background after you click Connect.
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Account Label <span className="text-red-400">*</span></label>
            <input className="input" placeholder="e.g. My Main Account" value={form.label} onChange={set("label")} required />
          </div>

          <div>
            <label className="label">li_at Cookie <span className="text-red-400">*</span></label>
            <div className="relative">
              <input
                className="input pr-10 font-mono text-xs"
                type={showCookie ? "text" : "password"}
                placeholder="AQEDARxxxxxx..."
                value={form.li_at_cookie}
                onChange={set("li_at_cookie")}
                required
              />
              <button type="button" onClick={() => setShowCookie(s => !s)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-200">
                {showCookie ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <div className="border-t border-gray-800 pt-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Proxy (optional but recommended)</p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Host / IP</label>
                <input className="input" placeholder="1.2.3.4" value={form.proxy_host} onChange={set("proxy_host")} />
              </div>
              <div>
                <label className="label">Port</label>
                <input className="input" type="number" placeholder="8080" value={form.proxy_port} onChange={set("proxy_port")} />
              </div>
              <div>
                <label className="label">Username</label>
                <input className="input" placeholder="optional" value={form.proxy_username} onChange={set("proxy_username")} />
              </div>
              <div>
                <label className="label">Password</label>
                <input className="input" type="password" placeholder="optional" value={form.proxy_password} onChange={set("proxy_password")} />
              </div>
            </div>
          </div>

          <div className="border-t border-gray-800 pt-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Daily Safety Limits</p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Max connections/day</label>
                <input className="input" type="number" min="1" max="50" value={form.daily_connection_limit} onChange={set("daily_connection_limit")} />
              </div>
              <div>
                <label className="label">Max messages/day</label>
                <input className="input" type="number" min="1" max="100" value={form.daily_message_limit} onChange={set("daily_message_limit")} />
              </div>
            </div>
          </div>

          {error && <p className="text-sm text-red-400">{error}</p>}

          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={saving} className="btn-primary flex-1 flex items-center justify-center gap-2">
              {saving ? <><Loader2 className="w-4 h-4 animate-spin" /> Connecting...</> : "Connect & Verify"}
            </button>
            <button type="button" onClick={onClose} disabled={saving} className="btn-secondary">Cancel</button>
          </div>
          <p className="text-xs text-gray-500 text-center">Verification runs in the background — status updates within 30 seconds</p>
        </form>
      </div>
    </div>
  );
}
