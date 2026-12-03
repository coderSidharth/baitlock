"use client";

import { useState } from "react";
import { API_V1_URL, apiError, errorMessage, getAuthHeaders, type ScoreResult } from "@/lib/api";

export default function URLScanner({ onScan }: { onScan: () => void }) {
  const [url, setUrl] = useState("https://example.com");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [error, setError] = useState("");

  async function scan(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setResult(null);
    setError("");
    try {
      const response = await fetch(`${API_V1_URL}/phishing/check`, {
        method: "POST",
        headers: getAuthHeaders(),
        body: JSON.stringify({ url: url.trim(), fast_mode: true }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(apiError(data.detail, "URL check failed."));
      setResult(data);
      onScan();
    } catch (error: unknown) {
      setError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="surface-panel p-5 space-y-3">
      <h2 className="text-sm font-semibold">Check a URL</h2>
      <p className="text-xs text-muted-foreground">Checks URL signals without opening the destination.</p>
      <form onSubmit={scan} className="space-y-3">
        <label htmlFor="scan-url" className="sr-only">URL to check</label>
        <input id="scan-url" type="url" required maxLength={2048} value={url} disabled={loading}
          onChange={event => { setUrl(event.target.value); setResult(null); setError(""); }}
          className="input-base w-full px-3 py-2 text-xs font-mono" />
        <div className="flex flex-wrap gap-2">
          {[
            ["Safe example", "https://example.com"],
            ["Suspicious example", "http://example.com@signin.demo.invalid/login"],
          ].map(([label, value]) => (
            <button key={label} type="button" disabled={loading}
              onClick={() => { setUrl(value); setResult(null); setError(""); }}
              className="btn-secondary rounded-md px-2 py-1 text-xs cursor-pointer disabled:opacity-50">{label}</button>
          ))}
        </div>
        <button type="submit" disabled={loading}
          className="btn-primary w-full rounded-lg px-3 py-2 text-sm cursor-pointer disabled:opacity-50">
          {loading ? "Checking URL…" : "Scan URL"}
        </button>
      </form>
      <div aria-live="polite">
        {error && <p role="alert" className="text-xs text-destructive break-words">{error}</p>}
        {result && (
          <div className="rounded-lg border border-border p-3 space-y-2">
            <p className={`text-sm font-semibold ${result.tier === "safe" ? "text-success" : "text-destructive"}`}>
              {result.verdict} · {result.final_score}/100
            </p>
            <p className="text-xs text-muted-foreground">Safety score: higher is safer. Tier: {result.tier}.</p>
            {result.reasons.length > 0 && <ul className="list-disc pl-4 text-xs space-y-1">
              {result.reasons.map((reason, index) => <li key={index}>{reason}</li>)}
            </ul>}
            <p className="text-[11px] text-muted-foreground">Quick URL check. Content AI is skipped.</p>
          </div>
        )}
      </div>
    </section>
  );
}
