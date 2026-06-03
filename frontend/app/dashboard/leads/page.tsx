"use client";
import { useState, useRef } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, getErrorMessage } from "@/lib/api";
import { Plus, Trash2, Upload, X, Loader2, Users, ExternalLink } from "lucide-react";

interface Lead {
  id: string;
  first_name: string | null;
  last_name: string | null;
  headline: string | null;
  company: string | null;
  location: string | null;
  linkedin_url: string;
  email: string | null;
  source: string;
  created_at: string;
}

export default function LeadsPage() {
  const [showForm, setShowForm] = useState(false);
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<{ created: number; errors: string[] } | null>(null);

  const { data: leads = [], isLoading } = useQuery<Lead[]>({
    queryKey: ["leads"],
    queryFn: () => api.get("/leads/").then(r => r.data),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.delete(`/leads/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["leads"] }),
  });

  async function handleCSV(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    setImportResult(null);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const res = await fetch(`${base}/leads/import-csv`, { method: "POST", body: fd });
      const data = await res.json();
      setImportResult(data);
      qc.invalidateQueries({ queryKey: ["leads"] });
    } catch (err) {
      setImportResult({ created: 0, errors: ["CSV import failed"] });
    } finally {
      setImporting(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Leads</h1>
          <p className="text-gray-400 text-sm mt-1">Your prospect database — {leads.length} total</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => fileRef.current?.click()}
            disabled={importing}
            className="btn-secondary flex items-center gap-2"
          >
            {importing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
            Import CSV
          </button>
          <input ref={fileRef} type="file" accept=".csv" className="hidden" onChange={handleCSV} />
          <button onClick={() => setShowForm(true)} className="btn-primary flex items-center gap-2">
            <Plus className="w-4 h-4" /> Add Lead
          </button>
        </div>
      </div>

      {importResult && (
        <div className={`p-3 rounded-lg text-sm ${importResult.created > 0 ? "bg-green-900/20 border border-green-700/40 text-green-300" : "bg-red-900/20 border border-red-700/40 text-red-300"}`}>
          {importResult.created > 0 && `✓ Imported ${importResult.created} leads.`}
          {importResult.errors.length > 0 && ` ${importResult.errors.length} errors: ${importResult.errors.slice(0, 3).join(", ")}`}
        </div>
      )}

      <div className="p-3 bg-gray-800/50 rounded-lg text-xs text-gray-400">
        <strong className="text-gray-300">CSV format:</strong> columns should include <code className="text-brand-400">linkedin_url</code> (required), plus optionally <code className="text-brand-400">first_name, last_name, headline, company, location, email</code>
      </div>

      {isLoading ? (
        <div className="card text-center py-12 text-gray-400">Loading...</div>
      ) : leads.length === 0 ? (
        <div className="card text-center py-14">
          <Users className="w-10 h-10 text-gray-600 mx-auto mb-3" />
          <p className="text-white font-semibold mb-1">No leads yet</p>
          <p className="text-gray-400 text-sm mb-6">Add leads manually or import from a CSV file</p>
          <div className="flex gap-3 justify-center">
            <button onClick={() => fileRef.current?.click()} className="btn-secondary flex items-center gap-2">
              <Upload className="w-4 h-4" /> Import CSV
            </button>
            <button onClick={() => setShowForm(true)} className="btn-primary flex items-center gap-2">
              <Plus className="w-4 h-4" /> Add Manually
            </button>
          </div>
        </div>
      ) : (
        <div className="card overflow-hidden p-0">
          <table className="w-full text-sm">
            <thead className="border-b border-gray-800">
              <tr className="text-gray-400">
                <th className="text-left py-3 px-4">Name</th>
                <th className="text-left py-3 px-4">Company</th>
                <th className="text-left py-3 px-4">Headline</th>
                <th className="text-left py-3 px-4">Source</th>
                <th className="py-3 px-4"></th>
              </tr>
            </thead>
            <tbody>
              {leads.map(lead => (
                <tr key={lead.id} className="border-b border-gray-800/50 hover:bg-gray-800/30 transition-colors">
                  <td className="py-3 px-4">
                    <div className="flex items-center gap-2">
                      <div>
                        <p className="text-white font-medium">
                          {[lead.first_name, lead.last_name].filter(Boolean).join(" ") || "Unknown"}
                        </p>
                        <a href={lead.linkedin_url} target="_blank" rel="noopener noreferrer"
                          className="text-xs text-brand-400 hover:text-brand-300 flex items-center gap-1">
                          LinkedIn <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      </div>
                    </div>
                  </td>
                  <td className="py-3 px-4 text-gray-400">{lead.company || "—"}</td>
                  <td className="py-3 px-4 text-gray-400 max-w-[200px] truncate">{lead.headline || "—"}</td>
                  <td className="py-3 px-4">
                    <span className="badge-gray text-xs">{lead.source}</span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button onClick={() => deleteMutation.mutate(lead.id)}
                      className="p-1.5 text-gray-500 hover:text-red-400 transition-colors rounded">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showForm && <AddLeadForm onClose={() => setShowForm(false)} />}
    </div>
  );
}

function AddLeadForm({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    first_name: "", last_name: "", headline: "", company: "",
    location: "", linkedin_url: "", email: "", notes: "",
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm(f => ({ ...f, [k]: e.target.value }));

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!form.linkedin_url.trim()) { setError("LinkedIn URL is required"); return; }
    setSaving(true);
    setError(null);
    try {
      await api.post("/leads/", form);
      qc.invalidateQueries({ queryKey: ["leads"] });
      onClose();
    } catch (err) {
      setError(getErrorMessage(err));
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4 overflow-y-auto">
      <div className="bg-gray-900 border border-gray-800 rounded-xl w-full max-w-lg p-6 space-y-4 my-8">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-white">Add Lead</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-white"><X className="w-5 h-5" /></button>
        </div>
        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="label">LinkedIn URL <span className="text-red-400">*</span></label>
            <input className="input" placeholder="https://linkedin.com/in/username" value={form.linkedin_url} onChange={set("linkedin_url")} required />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">First Name</label><input className="input" value={form.first_name} onChange={set("first_name")} /></div>
            <div><label className="label">Last Name</label><input className="input" value={form.last_name} onChange={set("last_name")} /></div>
          </div>
          <div><label className="label">Headline</label><input className="input" placeholder="CEO at..." value={form.headline} onChange={set("headline")} /></div>
          <div><label className="label">Company</label><input className="input" value={form.company} onChange={set("company")} /></div>
          <div><label className="label">Location</label><input className="input" value={form.location} onChange={set("location")} /></div>
          <div><label className="label">Email</label><input className="input" type="email" value={form.email} onChange={set("email")} /></div>
          <div><label className="label">Notes</label><textarea className="input min-h-[60px]" value={form.notes} onChange={set("notes")} /></div>
          {error && <p className="text-sm text-red-400">{error}</p>}
          <div className="flex gap-3 pt-2">
            <button type="submit" disabled={saving} className="btn-primary flex-1">
              {saving ? "Saving..." : "Add Lead"}
            </button>
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          </div>
        </form>
      </div>
    </div>
  );
}
