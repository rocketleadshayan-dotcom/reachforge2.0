"use client";
import { useState, useEffect, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, getErrorMessage } from "@/lib/api";
import { useParams, useRouter } from "next/navigation";
import dynamic from "next/dynamic";
import { Save, Play, Pause, ArrowLeft, Users, Plus, Loader2, Trash2 } from "lucide-react";
import Link from "next/link";

// React Flow must be loaded client-side only (no SSR)
const WorkflowBuilder = dynamic(() => import("@/components/workflow/WorkflowBuilder"), { ssr: false });

export default function CampaignDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();

  const [workflow, setWorkflow] = useState<any>(null);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const [tab, setTab] = useState<"workflow" | "leads">("workflow");

  const { data: campaign, isLoading } = useQuery({
    queryKey: ["campaign", id],
    queryFn: () => api.get(`/campaigns/${id}`).then(r => r.data),
    refetchInterval: 10000,
  });

  const { data: campaignLeads = [], refetch: refetchLeads } = useQuery({
    queryKey: ["campaign-leads", id],
    queryFn: () => api.get(`/leads/campaign/${id}`).then(r => r.data),
    enabled: tab === "leads",
  });

  const { data: allLeads = [] } = useQuery<any[]>({
    queryKey: ["leads"],
    queryFn: () => api.get("/leads/").then(r => r.data),
    enabled: tab === "leads",
  });

  useEffect(() => {
    if (campaign?.workflow && !workflow) {
      setWorkflow(campaign.workflow);
    }
  }, [campaign]);

  async function saveWorkflow() {
    setSaving(true);
    setSaveMsg(null);
    try {
      await api.patch(`/campaigns/${id}`, { workflow });
      qc.invalidateQueries({ queryKey: ["campaign", id] });
      setSaveMsg("Saved!");
      setTimeout(() => setSaveMsg(null), 2000);
    } catch (err) {
      setSaveMsg(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  const startMutation = useMutation({
    mutationFn: () => api.post(`/campaigns/${id}/start`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaign", id] }),
  });

  const pauseMutation = useMutation({
    mutationFn: () => api.post(`/campaigns/${id}/pause`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaign", id] }),
  });

  const addLeadMutation = useMutation({
    mutationFn: (leadId: string) => api.post(`/leads/campaign/${id}/add`, [leadId]),
    onSuccess: () => { refetchLeads(); qc.invalidateQueries({ queryKey: ["campaign", id] }); },
  });

  const removeLeadMutation = useMutation({
    mutationFn: (leadId: string) => api.delete(`/leads/campaign/${id}/remove/${leadId}`),
    onSuccess: () => refetchLeads(),
  });

  if (isLoading) return <div className="text-gray-400 p-6">Loading...</div>;
  if (!campaign) return <div className="text-red-400 p-6">Campaign not found</div>;

  const campaignLeadIds = new Set(campaignLeads.map((cl: any) => cl.lead_id));
  const availableLeads = allLeads.filter((l: any) => !campaignLeadIds.has(l.id));

  return (
    <div className="flex flex-col h-full -m-6">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800 bg-gray-900">
        <div className="flex items-center gap-3">
          <Link href="/dashboard/campaigns" className="text-gray-400 hover:text-white transition-colors">
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div>
            <h1 className="font-bold text-white">{campaign.name}</h1>
            <p className="text-xs text-gray-400">
              {campaign.lead_count} leads · {campaign.daily_limit} actions/day
            </p>
          </div>
          <StatusBadge status={campaign.status} />
        </div>

        <div className="flex items-center gap-2">
          {saveMsg && (
            <span className={`text-sm ${saveMsg === "Saved!" ? "text-green-400" : "text-red-400"}`}>{saveMsg}</span>
          )}
          <button onClick={saveWorkflow} disabled={saving || !workflow}
            className="btn-secondary flex items-center gap-2 text-sm">
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Save Workflow
          </button>
          {campaign.status === "active" ? (
            <button onClick={() => pauseMutation.mutate()} className="btn-secondary flex items-center gap-2 text-sm">
              <Pause className="w-4 h-4" /> Pause
            </button>
          ) : (
            <button onClick={() => startMutation.mutate()} className="btn-primary flex items-center gap-2 text-sm">
              <Play className="w-4 h-4" /> Launch
            </button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 px-6 py-2 border-b border-gray-800 bg-gray-900">
        {[{ val: "workflow", label: "Workflow Builder" }, { val: "leads", label: `Leads (${campaign.lead_count})` }].map(t => (
          <button key={t.val} onClick={() => setTab(t.val as any)}
            className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${tab === t.val ? "bg-brand-600/20 text-brand-300" : "text-gray-400 hover:text-white"}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Content */}
      {tab === "workflow" ? (
        <div className="flex-1 overflow-hidden">
          {workflow && (
            <WorkflowBuilder
              initialWorkflow={workflow}
              onChange={setWorkflow}
            />
          )}
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Campaign leads */}
          <div>
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">
              In campaign ({campaignLeads.length})
            </p>
            {campaignLeads.length === 0 ? (
              <p className="text-gray-500 text-sm">No leads in this campaign yet</p>
            ) : (
              <div className="space-y-2">
                {campaignLeads.map((cl: any) => (
                  <div key={cl.id} className="card p-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm font-medium text-white">
                          {[cl.lead?.first_name, cl.lead?.last_name].filter(Boolean).join(" ") || cl.lead?.linkedin_url}
                        </p>
                        <p className="text-xs text-gray-400">{cl.lead?.company} · {cl.lead?.headline}</p>
                        <span className={`text-xs mt-1 inline-block ${
                          cl.status === "completed" ? "text-green-400" :
                          cl.status === "failed" ? "text-red-400" :
                          cl.status === "connected" ? "text-purple-400" : "text-gray-400"
                        }`}>{cl.status}</span>
                      </div>
                      <button onClick={() => removeLeadMutation.mutate(cl.lead_id)}
                        className="p-1.5 text-gray-500 hover:text-red-400 transition-colors rounded">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Available leads to add */}
          {availableLeads.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">
                Add from your leads ({availableLeads.length} available)
              </p>
              <div className="space-y-2">
                {availableLeads.slice(0, 50).map((lead: any) => (
                  <div key={lead.id} className="card p-3">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm font-medium text-white">
                          {[lead.first_name, lead.last_name].filter(Boolean).join(" ") || lead.linkedin_url}
                        </p>
                        <p className="text-xs text-gray-400">{lead.company} · {lead.headline}</p>
                      </div>
                      <button onClick={() => addLeadMutation.mutate(lead.id)}
                        className="btn-primary text-xs py-1 px-3 flex items-center gap-1.5">
                        <Plus className="w-3 h-3" /> Add
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    active: "badge-green", paused: "badge-yellow", draft: "badge-gray", completed: "badge-blue",
  };
  return <span className={map[status] || "badge-gray"}>{status}</span>;
}
