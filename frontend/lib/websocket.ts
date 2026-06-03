"use client";
import { useEffect, useRef } from "react";

type WSEvent = Record<string, any>;

export function useWebSocket(onMessage: (event: WSEvent) => void) {
  const wsRef = useRef<WebSocket | null>(null);
  const pingRef = useRef<NodeJS.Timeout>();

  useEffect(() => {
    const wsUrl = (process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000") + "/ws/inbox";

    const connect = () => {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        pingRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send("ping");
        }, 25_000);
      };

      ws.onmessage = (e) => {
        if (e.data === "pong") return;
        try {
          const event = JSON.parse(e.data);
          onMessage(event);
        } catch {}
      };

      ws.onclose = () => {
        clearInterval(pingRef.current);
        // Reconnect after 3s
        setTimeout(connect, 3_000);
      };

      ws.onerror = () => ws.close();
    };

    connect();

    return () => {
      clearInterval(pingRef.current);
      wsRef.current?.close();
    };
  }, []); // eslint-disable-line
}
