"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { TrendingUp } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";

export default function AnalyticsPage() {
  const { data: overview } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => api.get("/analytics/overview").then(r => r.data),
    refetchInterval: 30000,
  });

  const funnelData = overview ? [
    { name: "Connections Sent", value: overview.outreach?.connections_sent ?? 0, color: "#3b82f6" },
    { name: "Accepted", value: overview.outreach?.connections_accepted ?? 0, color: "#8b5cf6" },
    { name: "DMs Sent", value: overview.outreach?.dms_sent ?? 0, color: "#f59e0b" },
    { name: "Replies", value: overview.outreach?.replies ?? 0, color: "#10b981" },
  ] : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <TrendingUp className="w-6 h-6 text-brand-400" /> Analytics
        </h1>
        <p className="text-gray-400 text-sm mt-1">Performance across all campaigns</p>
      </div>

      <div className="grid grid-cols-4 gap-4">
        {[
          { label: "Total Leads", value: overview?.leads?.total ?? 0, color: "text-blue-400" },
          { label: "Connections Sent", value: overview?.outreach?.connections_sent ?? 0, color: "text-purple-400" },
          { label: "Acceptance Rate", value: `${overview?.outreach?.acceptance_rate ?? 0}%`, color: "text-green-400" },
          { label: "Reply Rate", value: `${overview?.outreach?.reply_rate ?? 0}%`, color: "text-brand-400" },
        ].map(m => (
          <div key={m.label} className="card">
            <p className={`text-3xl font-bold ${m.color}`}>{m.value}</p>
            <p className="text-sm text-gray-400 mt-1">{m.label}</p>
          </div>
        ))}
      </div>

      <div className="card">
        <h2 className="text-base font-semibold text-white mb-4">Outreach Funnel</h2>
        {funnelData.length > 0 ? (
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={funnelData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
              <XAxis dataKey="name" tick={{ fill: "#9ca3af", fontSize: 12 }} />
              <YAxis tick={{ fill: "#9ca3af", fontSize: 12 }} />
              <Tooltip contentStyle={{ backgroundColor: "#111827", border: "1px solid #374151", borderRadius: "8px", color: "#f3f4f6" }} />
              <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                {funnelData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <div className="py-16 text-center text-gray-500 text-sm">No activity data yet — launch a campaign to see results</div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wide mb-3">Accounts</h2>
          <div className="space-y-2">
            <div className="flex justify-between"><span className="text-sm text-gray-400">Total</span><span className="text-sm text-white font-medium">{overview?.accounts?.total ?? 0}</span></div>
            <div className="flex justify-between"><span className="text-sm text-gray-400">Connected</span><span className="text-sm text-green-400 font-medium">{overview?.accounts?.connected ?? 0}</span></div>
          </div>
        </div>
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-400 uppercase tracking-wide mb-3">Campaigns</h2>
          <div className="space-y-2">
            <div className="flex justify-between"><span className="text-sm text-gray-400">Total</span><span className="text-sm text-white font-medium">{overview?.campaigns?.total ?? 0}</span></div>
            <div className="flex justify-between"><span className="text-sm text-gray-400">Active</span><span className="text-sm text-green-400 font-medium">{overview?.campaigns?.active ?? 0}</span></div>
          </div>
        </div>
      </div>
    </div>
  );
}
