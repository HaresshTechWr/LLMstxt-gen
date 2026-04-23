"use client";

import { useState, type FormEvent } from "react";
import { generate } from "@/app/lib/api";
import type { GenerateResponse, Status } from "@/app/lib/types";
import { ProgressSteps } from "@/app/components/ProgressSteps";
import { ResultsPanel } from "@/app/components/ResultsPanel";

const EXAMPLES = [
  "https://github.com/tiangolo/fastapi",
  "https://github.com/withastro/starlight",
  "https://docs.python.org",
  "https://vitepress.dev",
];

function sleep(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

export default function HomePage() {
  const [url, setUrl] = useState("");
  const [siteName, setSiteName] = useState("");
  const [siteDescription, setSiteDescription] = useState("");
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isLoading = status === "detecting" || status === "fetching" || status === "building";

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!url.trim() || isLoading) return;

    setResult(null);
    setError(null);
    setStatus("detecting");

    // Advance to "fetching" after a short pause so "detecting" is visible
    const timer = setTimeout(() => setStatus("fetching"), 700);

    try {
      const data = await generate({
        url: url.trim(),
        site_name: siteName.trim() || undefined,
        site_description: siteDescription.trim() || undefined,
      });
      clearTimeout(timer);
      setStatus("building");
      await sleep(500);
      setResult(data);
      setStatus("done");
    } catch (err) {
      clearTimeout(timer);
      setError(err instanceof Error ? err.message : "An unexpected error occurred.");
      setStatus("error");
    }
  }

  function handleReset() {
    setStatus("idle");
    setResult(null);
    setError(null);
  }

  return (
    <div className="min-h-screen bg-white">
      <div className="mx-auto max-w-2xl px-6 py-16">
        {/* Header */}
        <div className="mb-12 text-center">
          <h1 className="text-3xl font-bold tracking-tight text-zinc-900">
            llms.txt generator
          </h1>
          <p className="mt-3 text-zinc-500">
            Generate{" "}
            <code className="rounded bg-zinc-100 px-1.5 py-0.5 text-sm font-mono text-zinc-700">
              llms.txt
            </code>{" "}
            and{" "}
            <code className="rounded bg-zinc-100 px-1.5 py-0.5 text-sm font-mono text-zinc-700">
              llms-full.txt
            </code>{" "}
            for any docs site or Git repository.
          </p>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <div className="flex gap-2">
            <input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://github.com/owner/repo or https://docs.example.com"
              required
              disabled={isLoading}
              className="flex-1 rounded-lg border border-zinc-300 bg-white px-4 py-2.5 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-2 focus:ring-zinc-200 disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={isLoading || !url.trim()}
              className="rounded-lg bg-zinc-900 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-zinc-700 disabled:opacity-40 disabled:cursor-not-allowed"
            >
              {isLoading ? "Generating…" : "Generate"}
            </button>
          </div>

          {/* Advanced options */}
          <div>
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              className="text-xs text-zinc-400 underline-offset-2 hover:text-zinc-600 hover:underline"
            >
              {showAdvanced ? "Hide options" : "Set site name / description"}
            </button>

            {showAdvanced && (
              <div className="mt-3 flex flex-col gap-3">
                <input
                  type="text"
                  value={siteName}
                  onChange={(e) => setSiteName(e.target.value)}
                  maxLength={200}
                  placeholder="Site name (auto-detected if blank)"
                  disabled={isLoading}
                  className="rounded-lg border border-zinc-300 bg-white px-4 py-2.5 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-2 focus:ring-zinc-200 disabled:opacity-50"
                />
                <textarea
                  value={siteDescription}
                  onChange={(e) => setSiteDescription(e.target.value)}
                  maxLength={1000}
                  rows={2}
                  placeholder="Site description (auto-detected if blank)"
                  disabled={isLoading}
                  className="resize-none rounded-lg border border-zinc-300 bg-white px-4 py-2.5 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-zinc-500 focus:outline-none focus:ring-2 focus:ring-zinc-200 disabled:opacity-50"
                />
              </div>
            )}
          </div>

          {/* Example URLs */}
          {status === "idle" && (
            <div className="flex flex-wrap gap-2">
              <span className="text-xs text-zinc-400">Try:</span>
              {EXAMPLES.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => setUrl(ex)}
                  className="rounded-full border border-zinc-200 px-2.5 py-0.5 text-xs text-zinc-500 transition hover:border-zinc-400 hover:text-zinc-700"
                >
                  {ex.replace(/^https?:\/\//, "")}
                </button>
              ))}
            </div>
          )}
        </form>

        {/* Progress */}
        {status !== "idle" && status !== "done" && (
          <div className="mt-8">
            <ProgressSteps status={status} />
            {status === "error" && error && (
              <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
                <button
                  onClick={handleReset}
                  className="ml-3 text-red-500 underline underline-offset-2 hover:text-red-700"
                >
                  Try again
                </button>
              </div>
            )}
          </div>
        )}

        {/* Results */}
        {status === "done" && result && (
          <div className="mt-10 flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-zinc-900">Output</h2>
              <button
                onClick={handleReset}
                className="text-xs text-zinc-400 underline-offset-2 hover:text-zinc-600 hover:underline"
              >
                Generate another
              </button>
            </div>
            <ResultsPanel result={result} />
          </div>
        )}
      </div>
    </div>
  );
}
