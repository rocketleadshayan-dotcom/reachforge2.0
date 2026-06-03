"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Users, Brain, Rocket, MessageSquare, ArrowRight, Zap } from "lucide-react";
import Link from "next/link";

export default function DashboardPage() {
  const { data: stats } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => api.get("/analytics/overview").then(r => r.data),
    refetchInterval: 30000,
  });

  const cards = [
    { title: "Accounts Connected", value: stats?.accounts?.connected ?? 0, sub: `${stats?.accounts?.total ?? 0} total`, icon: Users, color: "text-blue-400", bg: "bg-blue-900/20", href: "/dashboard/accounts" },
    { title: "Active Campaigns", value: stats?.campaigns?.active ?? 0, sub: `${stats?.campaigns?.total ?? 0} total`, icon: Rocket, color: "text-brand-400", bg: "bg-brand-900/20", href: "/dashboard/campaigns" },
    { title: "Total Leads", value: stats?.leads?.total ?? 0, sub: "in pipeline", icon: Brain, color: "text-purple-400", bg: "bg-purple-900/20", href: "/dashboard/leads" },
    { title: "DMs Sent", value: stats?.outreach?.dms_sent ?? 0, sub: `${stats?.outreach?.reply_rate ?? 0}% reply rate`, icon: MessageSquare, color: "text-green-400", bg: "bg-green-900/20", href: "/dashboard/inbox" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
          <Zap className="w-5 h-5 text-white" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-white">Reachforge</h1>
          <p className="text-gray-400 text-sm">LinkedIn outreach at scale</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        {cards.map(c => (
          <Link key={c.href} href={c.href} className="card hover:border-gray-700 transition-colors group">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-sm text-gray-400">{c.title}</p>
                <p className="text-3xl font-bold text-white mt-1">{c.value}</p>
                <p className="text-xs text-gray-500 mt-0.5">{c.sub}</p>
              </div>
              <div className={`p-2.5 rounded-lg ${c.bg}`}>
                <c.icon className={`w-5 h-5 ${c.color}`} />
              </div>
            </div>
            <div className="flex items-center gap-1 mt-3 text-xs text-gray-500 group-hover:text-gray-300 transition-colors">
              View <ArrowRight className="w-3 h-3" />
            </div>
          </Link>
        ))}
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div className="card">
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Funnel</p>
          <div className="space-y-3">
            {[
              { label: "Connections Sent", value: stats?.outreach?.connections_sent ?? 0 },
              { label: "Connections Accepted", value: stats?.outreach?.connections_accepted ?? 0 },
              { label: "DMs Sent", value: stats?.outreach?.dms_sent ?? 0 },
              { label: "Replies", value: stats?.outreach?.replies ?? 0 },
            ].map(row => (
              <div key={row.label} className="flex items-center justify-between">
                <span className="text-sm text-gray-400">{row.label}</span>
                <span className="text-sm font-semibold text-white">{row.value}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="card col-span-2">
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-3">Quick Start</p>
          <div className="space-y-2">
            {[
              { step: "1", label: "Connect a LinkedIn account", href: "/dashboard/accounts", done: (stats?.accounts?.connected ?? 0) > 0 },
              { step: "2", label: "Create your Brand DNA", href: "/dashboard/brand-dna", done: false },
              { step: "3", label: "Launch a campaign", href: "/dashboard/campaigns", done: (stats?.campaigns?.active ?? 0) > 0 },
            ].map(a => (
              <Link key={a.href} href={a.href}
                className={`flex items-center justify-between px-4 py-3 rounded-lg transition-colors ${a.done ? "bg-green-900/20 border border-green-800/30" : "bg-gray-800 hover:bg-gray-700"}`}>
                <div className="flex items-center gap-3">
                  <span className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${a.done ? "bg-green-600 text-white" : "bg-gray-700 text-gray-400"}`}>
                    {a.done ? "✓" : a.step}
                  </span>
                  <span className="text-sm text-gray-200">{a.label}</span>
                </div>
                {!a.done && <ArrowRight className="w-4 h-4 text-gray-500" />}
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
