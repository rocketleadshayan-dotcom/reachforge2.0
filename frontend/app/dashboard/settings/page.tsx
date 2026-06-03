"use client";
import { useState, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Trash2, Mail, MessageCircle, RefreshCw, ExternalLink, Plus } from "lucide-react";

interface UnipileAccount {
  id: string;
  name: string;
  account_type: string;
  external_account_id: string;
  provider: string | null;
  status: string;
}

export default function SettingsPage() {
  const qc = useQueryClient();
  const [showManual, setShowManual] = useState(false);
  const [connecting, setConnecting] = useState<string | null>(null);

  const { data: accounts = [], isLoading } = useQuery<UnipileAccount[]>({
    queryKey: ["unipile-accounts"],
    queryFn: () => api.get("/unipile/accounts").then(r => r.data),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/unipile/accounts/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["unipile-accounts"] }),
  });

  const syncMutation = useMutation({
    mutationFn: () => api.post("/unipile/accounts/sync"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["unipile-accounts"] }),
  });

  // Handle redirect back from Unipile hosted auth
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("connected") === "true") {
      syncMutation.mutate();
      window.history.replaceState({}, "", "/dashboard/settings");
    }
  }, []);

  async function connectViaUnipile(type: "email" | "whatsapp") {
    setConnecting(type);
    try {
      const name = type === "email" ? "Email Account" : "WhatsApp Account";
      const { data } = await api.post("/unipile/accounts/hosted-auth", {
        account_type: type,
        name,
        redirect_base: window.location.origin,
      });
      window.location.href = data.url;
    } catch {
      alert("Failed to get Unipile auth link. Check your UNIPILE_API_KEY.");
      setConnecting(null);
    }
  }

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Settings</h1>
        <p className="text-gray-400 text-sm mt-1">Configure integrations and omnichannel accounts</p>
      </div>

      <div className="card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">Unipile Accounts</h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => syncMutation.mutate()}
              disabled={syncMutation.isPending}
              className="btn-secondary flex items-center gap-1.5 text-sm py-1.5 px-3"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${syncMutation.isPending ? "animate-spin" : ""}`} />
              Sync
            </button>
          </div>
        </div>

        <p className="text-xs text-gray-400">
          Connect email and WhatsApp accounts via Unipile. You&apos;ll be redirected to Unipile to authenticate.
        </p>

        {/* Connect buttons */}
        <div className="flex gap-3">
          <button
            onClick={() => connectViaUnipile("email")}
            disabled={connecting === "email"}
            className="btn-primary flex items-center gap-2 text-sm py-2 px-4"
          >
            <Mail className="w-4 h-4" />
            {connecting === "email" ? "Redirecting..." : "Connect Email"}
            <ExternalLink className="w-3 h-3 opacity-60" />
          </button>
          <button
            onClick={() => connectViaUnipile("whatsapp")}
            disabled={connecting === "whatsapp"}
            className="bg-green-600 hover:bg-green-500 text-white rounded-lg font-medium transition-colors flex items-center gap-2 text-sm py-2 px-4"
          >
            <MessageCircle className="w-4 h-4" />
            {connecting === "whatsapp" ? "Redirecting..." : "Connect WhatsApp"}
            <ExternalLink className="w-3 h-3 opacity-60" />
          </button>
          <button
            onClick={() => setShowManual(true)}
            className="btn-secondary flex items-center gap-1.5 text-sm py-2 px-3"
          >
            <Plus className="w-3.5 h-3.5" /> Manual
          </button>
        </div>

        {/* Account list */}
        {isLoading ? (
          <p className="text-gray-500 text-sm py-4 text-center">Loading...</p>
        ) : accounts.length === 0 ? (
          <p className="text-gray-500 text-sm py-4 text-center">No accounts connected yet</p>
        ) : (
          <div className="space-y-2">
            {accounts.map(a => (
              <div key={a.id} className="flex items-center justify-between bg-gray-800/50 rounded-lg p-3">
                <div className="flex items-center gap-3">
                  {a.account_type === "email" ? (
                    <Mail className="w-4 h-4 text-blue-400" />
                  ) : (
                    <MessageCircle className="w-4 h-4 text-green-400" />
                  )}
                  <div>
                    <p className="text-sm font-medium text-white">{a.name}</p>
                    <p className="text-xs text-gray-400 capitalize">
                      {a.account_type}{a.provider ? ` · ${a.provider}` : ""}
                      <span className={`ml-2 ${a.status === "active" ? "text-green-400" : "text-yellow-400"}`}>
                        · {a.status}
                      </span>
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => deleteMutation.mutate(a.id)}
                  className="p-1.5 text-gray-500 hover:text-red-400 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {showManual && <ManualAddModal onClose={() => setShowManual(false)} />}
    </div>
  );
}

function ManualAddModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({ name: "", account_type: "email", external_account_id: "", provider: "" });

  const mutation = useMutation({
    mutationFn: (data: typeof form) => api.post("/unipile/accounts", data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["unipile-accounts"] });
      onClose();
    },
  });

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-900 border border-gray-800 rounded-xl w-full max-w-md p-6 space-y-4">
        <h2 className="text-lg font-semibold text-white">Add Account Manually</h2>
        <p className="text-sm text-gray-400">Paste the account ID from your Unipile dashboard.</p>
        <form onSubmit={e => { e.preventDefault(); mutation.mutate(form); }} className="space-y-3">
          <div>
            <label className="label">Name</label>
            <input className="input" value={form.name} onChange={e => setForm({...form, name: e.target.value})} required />
          </div>
          <div>
            <label className="label">Type</label>
            <select className="input" value={form.account_type} onChange={e => setForm({...form, account_type: e.target.value})}>
              <option value="email">Email</option>
              <option value="whatsapp">WhatsApp</option>
            </select>
          </div>
          <div>
            <label className="label">Unipile Account ID</label>
            <input className="input" placeholder="acc_..." value={form.external_account_id} onChange={e => setForm({...form, external_account_id: e.target.value})} required />
          </div>
          <div>
            <label className="label">Provider (optional)</label>
            <input className="input" placeholder="gmail, outlook, whatsapp..." value={form.provider} onChange={e => setForm({...form, provider: e.target.value})} />
          </div>
          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={mutation.isPending} className="btn-primary flex-1">
              {mutation.isPending ? "Adding..." : "Add"}
            </button>
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          </div>
        </form>
      </div>
    </div>
  );
}
