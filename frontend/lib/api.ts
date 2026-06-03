import axios from "axios";

export const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  headers: { "Content-Type": "application/json" },
  timeout: 60_000, // 60s — covers PDF uploads and website scraping
});

api.interceptors.response.use(
  res => res,
  err => {
    // Normalise every error into a readable message
    if (err.code === "ECONNABORTED" || err.message?.includes("timeout")) {
      err.displayMessage = "Request timed out — the server took too long. Try again.";
    } else if (!err.response) {
      err.displayMessage = "Cannot reach the server. Make sure the backend is running.";
    } else {
      const detail = err.response?.data?.detail;
      err.displayMessage = Array.isArray(detail)
        ? detail.map((d: any) => d.msg || JSON.stringify(d)).join(", ")
        : detail || err.message || "Something went wrong";
    }
    console.error("[API Error]", err.displayMessage, err?.config?.url);
    return Promise.reject(err);
  }
);

// Helper — extract display message from any axios error
export function getErrorMessage(err: unknown): string {
  if (err && typeof err === "object" && "displayMessage" in err) {
    return (err as any).displayMessage;
  }
  if (err && typeof err === "object" && "message" in err) {
    return (err as any).message;
  }
  return "An unexpected error occurred";
}
