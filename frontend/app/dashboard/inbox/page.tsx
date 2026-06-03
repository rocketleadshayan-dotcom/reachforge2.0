"use client";
import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { MessageSquare, Send, User, Bot } from "lucide-react";
import { formatDistanceToNow } from "date-fns";

interface Message {
  id: string;
  campaign_id: string | null;
  lead_id: string;
  account_id: string | null;
  direction: string;
  content: string;
  is_read: boolean;
  created_at: string;
  lead_name: string | null;
}

export default function InboxPage() {
  const qc = useQueryClient();

  const { data: messages = [] } = useQuery<Message[]>({
    queryKey: ["inbox"],
    queryFn: () => api.get("/inbox/").then(r => r.data),
    refetchInterval: 15000,
  });

  const unread = messages.filter(m => !m.is_read && m.direction === "inbound").length;

  const markRead = useMutation({
    mutationFn: (id: string) => api.post(`/inbox/${id}/read`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["inbox"] }),
  });

  const inbound = messages.filter(m => m.direction === "inbound");
  const outbound = messages.filter(m => m.direction === "outbound");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <MessageSquare className="w-6 h-6 text-brand-400" />
            Inbox
            {unread > 0 && (
              <span className="bg-brand-600 text-white text-xs rounded-full px-2 py-0.5">{unread}</span>
            )}
          </h1>
          <p className="text-gray-400 text-sm mt-1">Sent DMs and received replies from your campaigns</p>
        </div>
      </div>

      {messages.length === 0 ? (
        <div className="card text-center py-14">
          <MessageSquare className="w-10 h-10 text-gray-600 mx-auto mb-3" />
          <p className="text-white font-semibold mb-1">No messages yet</p>
          <p className="text-gray-400 text-sm">Messages sent by your campaigns will appear here</p>
        </div>
      ) : (
        <div className="space-y-4">
          {inbound.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">Replies received ({inbound.length})</p>
              <div className="space-y-2">
                {inbound.map(msg => (
                  <div key={msg.id}
                    className={`card cursor-pointer hover:border-gray-700 transition-colors ${!msg.is_read ? "border-brand-700/50 bg-brand-950/20" : ""}`}
                    onClick={() => !msg.is_read && markRead.mutate(msg.id)}>
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center flex-shrink-0">
                        <User className="w-4 h-4 text-gray-400" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium text-white">{msg.lead_name || "Unknown Lead"}</span>
                          <div className="flex items-center gap-2 flex-shrink-0">
                            {!msg.is_read && <span className="w-2 h-2 rounded-full bg-brand-500" />}
                            <span className="text-xs text-gray-500">{formatDistanceToNow(new Date(msg.created_at), { addSuffix: true })}</span>
                          </div>
                        </div>
                        <p className="text-sm text-gray-300 mt-0.5 line-clamp-2">{msg.content}</p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {outbound.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">Sent messages ({outbound.length})</p>
              <div className="space-y-2">
                {outbound.slice(0, 20).map(msg => (
                  <div key={msg.id} className="card opacity-75">
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-full bg-brand-800 flex items-center justify-center flex-shrink-0">
                        <Bot className="w-4 h-4 text-brand-300" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium text-gray-300">To: {msg.lead_name || "Unknown Lead"}</span>
                          <span className="text-xs text-gray-500 flex-shrink-0">{formatDistanceToNow(new Date(msg.created_at), { addSuffix: true })}</span>
                        </div>
                        <p className="text-sm text-gray-500 mt-0.5 line-clamp-2">{msg.content}</p>
                      </div>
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
