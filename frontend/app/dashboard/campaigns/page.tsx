"use client";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, getErrorMessage } from "@/lib/api";
import Link from "next/link";
import {
  Plus, Rocket, Play, Pause, Trash2, Users, Brain,
  X, Loader2, ChevronRight, Settings,
} from "lucide-react";

interface Campaign {
  id: string;
  name: string;
  brand_dna_id: string | null;
  account_id: string | null;
  status: string;
  lead_source: string;
  daily_limit: number;
  is_running: boolean;
  lead_count: number;
  created_at: string;
}

export default function CampaignsPage() {
  const [showForm, setShowForm] = useState(false);
  const qc = useQueryClient();

  const { data: campaigns = [], isLoading } = useQuery<Campaign[]>({
    queryKey: ["campaigns"],
    queryFn: () => api.get("/campaigns/").then(r => r.data),
    refetchInterval: 10000,
  });

  const startMutation = useMutation({
    mutationFn: (id: string) => api.post(`/campaigns/${id}/start`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });

  const pauseMutation = useMutation({
    mutationFn: (id: string) => api.post(`/campaigns/${id}/pause`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/campaigns/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Campaigns</h1>
          <p className="text-gray-400 text-sm mt-1">Build outreach workflows and launch campaigns</p>
        </div>
        <button onClick={() => setShowForm(true)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" /> New Campaign
        </button>
      </div>

      {isLoading ? (
        <div className="card text-center py-12 text-gray-400">Loading...</div>
      ) : campaigns.length === 0 ? (
        <div className="card text-center py-14">
          <div className="w-14 h-14 bg-gray-800 rounded-full flex items-center justify-center mx-auto mb-4">
            <Rocket className="w-7 h-7 text-gray-500" />
          </div>
          <h3 className="text-white font-semibold mb-1">No campaigns yet</h3>
          <p className="text-gray-400 text-sm mb-6">Create your first campaign to start automating LinkedIn outreach</p>
          <button onClick={() => setShowForm(true)} className="btn-primary inline-flex items-center gap-2">
            <Plus className="w-4 h-4" /> Create Campaign
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          {campaigns.map(c => (
            <div key={c.id} className="card hover:border-gray-700 transition-colors">
              <div className="flex items-center gap-4">
                <div className="p-2.5 bg-brand-900/30 rounded-lg">
                  <Rocket className="w-4 h-4 text-brand-400" />
                </div>

                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-semibold text-white">{c.name}</h3>
                    <StatusBadge status={c.status} />
                  </div>
                  <p className="text-xs text-gray-500 mt-0.5">
                    {c.lead_count} leads · {c.daily_limit} actions/day · {c.lead_source}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  {c.status === "active" ? (
                    <button onClick={() => pauseMutation.mutate(c.id)}
                      className="btn-secondary text-sm py-1.5 px-3 flex items-center gap-1.5">
                      <Pause className="w-3.5 h-3.5" /> Pause
                    </button>
                  ) : (
                    <button onClick={() => startMutation.mutate(c.id)}
                      className="btn-primary text-sm py-1.5 px-3 flex items-center gap-1.5">
                      <Play className="w-3.5 h-3.5" /> Launch
                    </button>
                  )}

                  <Link href={`/dashboard/campaigns/${c.id}`}
                    className="btn-secondary text-sm py-1.5 px-3 flex items-center gap-1.5">
                    <Settings className="w-3.5 h-3.5" /> Workflow
                  </Link>

                  <button onClick={() => deleteMutation.mutate(c.id)}
                    className="p-2 text-gray-500 hover:text-red-400 transition-colors rounded">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {showForm && <CreateCampaignForm onClose={() => setShowForm(false)} />}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    active: "badge-green", paused: "badge-yellow", draft: "badge-gray", completed: "badge-blue",
  };
  return <span className={map[status] || "badge-gray"}>{status}</span>;
}

function CreateCampaignForm({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    name: "",
    brand_dna_id: "",
    account_id: "",
    lead_source: "manual",
    search_query: "",
    target_icp: "",
    daily_limit: "20",
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const { data: dnas = [] } = useQuery<any[]>({
    queryKey: ["brand-dna"],
    queryFn: () => api.get("/brand-dna/").then(r => r.data),
  });

  const { data: accounts = [] } = useQuery<any[]>({
    queryKey: ["accounts"],
    queryFn: () => api.get("/accounts/").then(r => r.data),
  });

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name.trim()) { setError("Name is required"); return; }
    setSaving(true);
    setError(null);
    try {
      const { data } = await api.post("/campaigns/", {
        name: form.name,
        brand_dna_id: form.brand_dna_id || null,
        account_id: form.account_id || null,
        lead_source: form.lead_source,
        search_query: form.search_query || null,
        target_icp: form.target_icp || null,
        daily_limit: parseInt(form.daily_limit) || 20,
      });
      qc.invalidateQueries({ queryKey: ["campaigns"] });
      onClose();
      // Navigate to campaign detail to set workflow
      window.location.href = `/dashboard/campaigns/${data.id}`;
    } catch (err) {
      setError(getErrorMessage(err));
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4 overflow-y-auto">
      <div className="bg-gray-900 border border-gray-800 rounded-xl w-full max-w-lg p-6 space-y-5 my-8">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-white">Create Campaign</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Campaign Name <span className="text-red-400">*</span></label>
            <input className="input" placeholder="e.g. SaaS Founders Q1 2025" value={form.name} onChange={set("name")} required />
          </div>

          <div>
            <label className="label">LinkedIn Account</label>
            <select className="input" value={form.account_id} onChange={set("account_id")}>
              <option value="">Select account...</option>
              {accounts.map((a: any) => (
                <option key={a.id} value={a.id} disabled={a.status !== "connected"}>
                  {a.label} {a.status !== "connected" ? `(${a.status})` : "✓"}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="label">Brand DNA</label>
            <select className="input" value={form.brand_dna_id} onChange={set("brand_dna_id")}>
              <option value="">Select Brand DNA...</option>
              {dnas.map((d: any) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>

          <div className="border-t border-gray-800 pt-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Lead Source</p>
            <div className="flex gap-3">
              {[
                { val: "manual", label: "Manual / CSV", desc: "Add leads yourself" },
                { val: "linkedin_search", label: "Auto Search", desc: "AI finds leads based on ICP" },
              ].map(opt => (
                <label key={opt.val} className={`flex-1 border rounded-lg p-3 cursor-pointer transition-colors ${
                  form.lead_source === opt.val ? "border-brand-500 bg-brand-900/20" : "border-gray-700 hover:border-gray-600"
                }`}>
                  <input type="radio" name="lead_source" value={opt.val} checked={form.lead_source === opt.val}
                    onChange={set("lead_source")} className="sr-only" />
                  <p className="text-sm font-medium text-white">{opt.label}</p>
                  <p className="text-xs text-gray-400 mt-0.5">{opt.desc}</p>
                </label>
              ))}
            </div>
          </div>

          {form.lead_source === "linkedin_search" && (
            <div>
              <label className="label">Search Query / ICP</label>
              <textarea className="input min-h-[80px]"
                placeholder="e.g. SaaS founder OR CEO at B2B startup, 10-100 employees, US"
                value={form.search_query} onChange={set("search_query")} />
            </div>
          )}

          <div>
            <label className="label">Daily Action Limit</label>
            <input className="input" type="number" min="1" max="50" value={form.daily_limit} onChange={set("daily_limit")} />
            <p className="text-xs text-gray-500 mt-1">Max actions per day across all steps (stays under LinkedIn limits)</p>
          </div>

          {error && <p className="text-sm text-red-400">{error}</p>}

          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={saving} className="btn-primary flex-1 flex items-center justify-center gap-2">
              {saving ? <><Loader2 className="w-4 h-4 animate-spin" /> Creating...</> : "Create & Design Workflow →"}
            </button>
            <button type="button" onClick={onClose} disabled={saving} className="btn-secondary">Cancel</button>
          </div>
        </form>
      </div>
    </div>
  );
}
