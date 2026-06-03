"use client";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, getErrorMessage } from "@/lib/api";
import {
  Plus, Brain, Trash2, CheckCircle, Clock, AlertCircle,
  ExternalLink, X, Loader2, Sparkles,
} from "lucide-react";

interface BrandDNA {
  id: string;
  name: string;
  website_url: string | null;
  icp_description: string | null;
  qualification_criteria: string | null;
  messaging_angles: string | null;
  personalization_approach: string | null;
  core_value_prop: string | null;
  industry: string | null;
  customer_mindset: string | null;
  competitors: string | null;
  differentiators: string | null;
  brand_guidelines: string | null;
  ai_insights: string | null;
  processing_status: string;
  processing_error: string | null;
  created_at: string;
}

export default function BrandDNAPage() {
  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState<BrandDNA | null>(null);
  const qc = useQueryClient();

  const { data: dnas = [], isLoading } = useQuery<BrandDNA[]>({
    queryKey: ["brand-dna"],
    queryFn: () => api.get("/brand-dna/").then(r => r.data),
    refetchInterval: 5000,
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/brand-dna/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["brand-dna"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Brand DNA</h1>
          <p className="text-gray-400 text-sm mt-1">AI-powered knowledge base that drives all outreach personalization</p>
        </div>
        <button onClick={() => { setEditing(null); setShowForm(true); }} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" /> New Brand DNA
        </button>
      </div>

      {isLoading ? (
        <div className="card text-center py-12 text-gray-400">Loading...</div>
      ) : dnas.length === 0 ? (
        <div className="card text-center py-14">
          <div className="w-14 h-14 bg-gray-800 rounded-full flex items-center justify-center mx-auto mb-4">
            <Brain className="w-7 h-7 text-gray-500" />
          </div>
          <h3 className="text-white font-semibold mb-1">No Brand DNA yet</h3>
          <p className="text-gray-400 text-sm mb-6 max-w-sm mx-auto">
            Fill in your ICP, messaging, and positioning — Claude will analyze it and generate outreach intelligence.
          </p>
          <button onClick={() => setShowForm(true)} className="btn-primary inline-flex items-center gap-2">
            <Plus className="w-4 h-4" /> Create Brand DNA
          </button>
        </div>
      ) : (
        <div className="grid gap-4">
          {dnas.map(dna => (
            <div key={dna.id} className="card">
              {/* Header */}
              <div className="flex items-start justify-between">
                <div className="flex items-start gap-3">
                  <div className="p-2 bg-brand-900/30 rounded-lg mt-0.5">
                    <Brain className="w-4 h-4 text-brand-400" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="font-semibold text-white">{dna.name}</h3>
                      <ProcessingBadge status={dna.processing_status} />
                    </div>
                    {dna.website_url && (
                      <a href={dna.website_url} target="_blank" rel="noopener noreferrer"
                        className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1 mt-0.5">
                        {dna.website_url} <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                    {dna.industry && <p className="text-xs text-gray-400 mt-1">Industry: {dna.industry}</p>}
                    {dna.processing_error && (
                      <p className="text-xs text-red-400 mt-1">{dna.processing_error}</p>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => { setEditing(dna); setShowForm(true); }}
                    className="btn-secondary text-sm py-1.5 px-3"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => deleteMutation.mutate(dna.id)}
                    className="p-2 text-gray-500 hover:text-red-400 transition-colors rounded"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* ICP preview */}
              {dna.icp_description && (
                <div className="mt-4 pt-4 border-t border-gray-800">
                  <p className="text-xs font-medium text-gray-400 uppercase tracking-wide mb-1">ICP</p>
                  <p className="text-sm text-gray-300 line-clamp-2">{dna.icp_description}</p>
                </div>
              )}

              {/* AI Insights */}
              {dna.ai_insights && (
                <div className="mt-4 pt-4 border-t border-gray-800">
                  <div className="flex items-center gap-1.5 mb-2">
                    <Sparkles className="w-3.5 h-3.5 text-brand-400" />
                    <p className="text-xs font-medium text-brand-400 uppercase tracking-wide">AI Insights</p>
                  </div>
                  <AIInsights markdown={dna.ai_insights} />
                </div>
              )}

              {dna.processing_status === "processing" && !dna.ai_insights && (
                <div className="mt-4 pt-4 border-t border-gray-800 flex items-center gap-2 text-xs text-gray-400">
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-brand-400" />
                  Claude is generating insights…
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {showForm && (
        <BrandDNAForm
          initial={editing}
          onClose={() => { setShowForm(false); setEditing(null); }}
        />
      )}
    </div>
  );
}

function ProcessingBadge({ status }: { status: string }) {
  if (status === "ready") return (
    <span className="badge-green flex items-center gap-1"><CheckCircle className="w-3 h-3" /> Ready</span>
  );
  if (status === "processing") return (
    <span className="badge-yellow flex items-center gap-1"><Clock className="w-3 h-3" /> Processing</span>
  );
  if (status === "error") return (
    <span className="badge-red flex items-center gap-1"><AlertCircle className="w-3 h-3" /> Error</span>
  );
  return <span className="badge-gray">Pending</span>;
}

function AIInsights({ markdown }: { markdown: string }) {
  const lines = markdown.split("\n").filter(l => l.trim());
  return (
    <div className="space-y-1.5">
      {lines.map((line, i) => {
        const boldMatch = line.match(/^\*\*(.+?)\*\*\s*[—–-]?\s*(.*)/);
        if (boldMatch) {
          return (
            <div key={i}>
              <span className="text-xs font-semibold text-white">{boldMatch[1]}</span>
              {boldMatch[2] && <span className="text-xs text-gray-300"> — {boldMatch[2]}</span>}
            </div>
          );
        }
        if (line.startsWith("•") || line.startsWith("-")) {
          return <p key={i} className="text-xs text-gray-400 pl-2">{line}</p>;
        }
        return <p key={i} className="text-xs text-gray-300">{line}</p>;
      })}
    </div>
  );
}

function BrandDNAForm({ initial, onClose }: { initial: BrandDNA | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    name: initial?.name ?? "",
    website_url: initial?.website_url ?? "",
    icp_description: initial?.icp_description ?? "",
    qualification_criteria: initial?.qualification_criteria ?? "",
    messaging_angles: initial?.messaging_angles ?? "",
    personalization_approach: initial?.personalization_approach ?? "",
    core_value_prop: initial?.core_value_prop ?? "",
    industry: initial?.industry ?? "",
    customer_mindset: initial?.customer_mindset ?? "",
    competitors: initial?.competitors ?? "",
    differentiators: initial?.differentiators ?? "",
    brand_guidelines: initial?.brand_guidelines ?? "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.name.trim()) { setError("Name is required"); return; }
    setSaving(true);
    setError(null);
    try {
      const endpoint = initial ? `/brand-dna/${initial.id}` : "/brand-dna/";
      const method = initial ? "patch" : "post";
      await api[method](endpoint, form);
      qc.invalidateQueries({ queryKey: ["brand-dna"] });
      onClose();
    } catch (err) {
      setError(getErrorMessage(err));
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4 overflow-y-auto">
      <div className="bg-gray-900 border border-gray-800 rounded-xl w-full max-w-2xl p-6 space-y-5 my-8">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-white">{initial ? "Edit" : "Create"} Brand DNA</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>

        <div className="p-3 bg-brand-950/50 border border-brand-800/30 rounded-lg text-xs text-brand-300">
          Fill in what you know — Claude will analyze everything and generate outreach intelligence automatically after saving.
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <Field label="Name" required>
            <input className="input" placeholder="e.g. Reachforge - B2B SaaS" value={form.name} onChange={set("name")} required />
          </Field>

          <Field label="Website URL (auto-scraped for context)">
            <input className="input" type="url" placeholder="https://yourcompany.com" value={form.website_url} onChange={set("website_url")} />
          </Field>

          <div className="border-t border-gray-800 pt-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">ICP & Targeting</p>
            <div className="space-y-3">
              <Field label="Ideal Customer Profile (ICP)">
                <textarea className="input min-h-[80px]" placeholder="Who exactly are you targeting? Job title, company size, industry, situation..." value={form.icp_description} onChange={set("icp_description")} />
              </Field>
              <Field label="Qualification Criteria">
                <textarea className="input min-h-[70px]" placeholder="What makes someone a good lead? What disqualifies them?" value={form.qualification_criteria} onChange={set("qualification_criteria")} />
              </Field>
            </div>
          </div>

          <div className="border-t border-gray-800 pt-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Messaging & Positioning</p>
            <div className="space-y-3">
              <Field label="Core Value Proposition">
                <textarea className="input min-h-[70px]" placeholder="What is the #1 outcome you deliver for customers?" value={form.core_value_prop} onChange={set("core_value_prop")} />
              </Field>
              <Field label="Messaging Angles">
                <textarea className="input min-h-[70px]" placeholder="Pain points you solve, outcomes you deliver, numbers/stats..." value={form.messaging_angles} onChange={set("messaging_angles")} />
              </Field>
              <Field label="Personalization Approach">
                <textarea className="input min-h-[70px]" placeholder="How should AI personalize messages? What details to reference? What to avoid?" value={form.personalization_approach} onChange={set("personalization_approach")} />
              </Field>
            </div>
          </div>

          <div className="border-t border-gray-800 pt-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Company Context</p>
            <div className="space-y-3">
              <Field label="Industry">
                <input className="input" placeholder="SaaS, FinTech, Healthcare, Agency..." value={form.industry} onChange={set("industry")} />
              </Field>
              <Field label="Customer Mindset">
                <textarea className="input min-h-[60px]" placeholder="What keeps your customers up at night? What are their goals?" value={form.customer_mindset} onChange={set("customer_mindset")} />
              </Field>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Competitors">
                  <textarea className="input min-h-[60px]" placeholder="Who else do they consider?" value={form.competitors} onChange={set("competitors")} />
                </Field>
                <Field label="Differentiators">
                  <textarea className="input min-h-[60px]" placeholder="Why choose you over them?" value={form.differentiators} onChange={set("differentiators")} />
                </Field>
              </div>
              <Field label="Brand / Tone Guidelines">
                <textarea className="input min-h-[60px]" placeholder="Tone of voice, words to avoid, style notes..." value={form.brand_guidelines} onChange={set("brand_guidelines")} />
              </Field>
            </div>
          </div>

          {error && <p className="text-sm text-red-400">{error}</p>}

          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={saving} className="btn-primary flex-1 flex items-center justify-center gap-2">
              {saving
                ? <><Loader2 className="w-4 h-4 animate-spin" /> Saving & analyzing...</>
                : <><Sparkles className="w-4 h-4" /> {initial ? "Save & Re-analyze" : "Save & Generate Insights"}</>}
            </button>
            <button type="button" onClick={onClose} disabled={saving} className="btn-secondary">Cancel</button>
          </div>
        </form>
      </div>
    </div>
  );
}

function Field({ label, required, children }: { label: string; required?: boolean; children: React.ReactNode }) {
  return (
    <div>
      <label className="label">{label}{required && <span className="text-red-400 ml-1">*</span>}</label>
      {children}
    </div>
  );
}
