"use client";

import { useState } from "react";
import type { GenerateResponse, OutputTab } from "@/app/lib/types";

const SOURCE_LABELS: Record<string, string> = {
  git_repo: "Git repo",
  sitemap: "Sitemap",
  homepage_crawl: "Homepage crawl",
  existing_llmstxt: "Existing llms.txt",
};

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <button
      onClick={handleCopy}
      className="rounded-md border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-600 transition hover:bg-zinc-50 hover:text-zinc-900"
    >
      {copied ? "Copied!" : "Copy"}
    </button>
  );
}

function DownloadButton({ text, filename }: { text: string; filename: string }) {
  function handleDownload() {
    const blob = new Blob([text], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <button
      onClick={handleDownload}
      className="rounded-md border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-600 transition hover:bg-zinc-50 hover:text-zinc-900"
    >
      Download
    </button>
  );
}

export function ResultsPanel({ result }: { result: GenerateResponse }) {
  const [tab, setTab] = useState<OutputTab>("llms_txt");

  const content = tab === "llms_txt" ? result.llms_txt : result.llms_full_txt;
  const filename = tab === "llms_txt" ? "llms.txt" : "llms-full.txt";

  return (
    <div className="flex flex-col gap-4">
      {/* Meta badges */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-600">
          {result.site_name}
        </span>
        <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-600">
          {result.total_pages} pages
        </span>
        <span className="rounded-full bg-violet-50 px-2.5 py-0.5 text-xs font-medium text-violet-600">
          {SOURCE_LABELS[result.source] ?? result.source}
        </span>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 border-b border-zinc-200">
        {(["llms_txt", "llms_full_txt"] as OutputTab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={[
              "px-4 py-2 text-sm font-medium transition",
              tab === t
                ? "border-b-2 border-zinc-900 text-zinc-900"
                : "text-zinc-500 hover:text-zinc-700",
            ].join(" ")}
          >
            {t === "llms_txt" ? "llms.txt" : "llms-full.txt"}
          </button>
        ))}
      </div>

      {/* Output box */}
      <div className="relative rounded-xl border border-zinc-200 bg-zinc-50">
        {/* Toolbar */}
        <div className="flex items-center justify-between border-b border-zinc-200 px-4 py-2">
          <span className="text-xs text-zinc-400">
            {content.length.toLocaleString()} characters
          </span>
          <div className="flex gap-2">
            <CopyButton text={content} />
            <DownloadButton text={content} filename={filename} />
          </div>
        </div>

        {/* Content */}
        <pre className="max-h-96 overflow-auto p-4 text-xs leading-relaxed text-zinc-700 whitespace-pre-wrap break-words font-mono">
          {content}
        </pre>
      </div>
    </div>
  );
}
