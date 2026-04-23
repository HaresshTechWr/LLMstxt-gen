"use client";

import { useState } from "react";
import type { GenerateResponse, OutputTab } from "@/app/lib/types";

const SOURCE_LABELS: Record<string, string> = {
  git_repo: "Git repo",
  sitemap: "Sitemap",
  homepage_crawl: "Homepage crawl",
  existing_llmstxt: "Existing llms.txt",
};

// Whether the browser supports the File System Access API
function supportsFilePicker() {
  return typeof window !== "undefined" && "showSaveFilePicker" in window;
}
function supportsDirectoryPicker() {
  return typeof window !== "undefined" && "showDirectoryPicker" in window;
}

// Save a single file — uses native save dialog when available, blob download otherwise
async function saveFile(text: string, filename: string) {
  if (supportsFilePicker()) {
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const handle = await (window as any).showSaveFilePicker({
        suggestedName: filename,
        types: [{ description: "Text file", accept: { "text/plain": [".txt"] } }],
      });
      const writable = await handle.createWritable();
      await writable.write(text);
      await writable.close();
      return;
    } catch (err: unknown) {
      // User cancelled the dialog — do nothing
      if (err instanceof Error && err.name === "AbortError") return;
    }
  }
  // Fallback: blob download
  triggerDownload(text, filename);
}

// Save both files into a user-chosen directory, or fall back to two sequential downloads
async function saveBoth(llmsTxt: string, llmsFullTxt: string) {
  if (supportsDirectoryPicker()) {
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const dir = await (window as any).showDirectoryPicker({ mode: "readwrite" });
      for (const [name, content] of [
        ["llms.txt", llmsTxt],
        ["llms-full.txt", llmsFullTxt],
      ] as [string, string][]) {
        const fileHandle = await dir.getFileHandle(name, { create: true });
        const writable = await fileHandle.createWritable();
        await writable.write(content);
        await writable.close();
      }
      return;
    } catch (err: unknown) {
      if (err instanceof Error && err.name === "AbortError") return;
      // Fall through to sequential downloads on unexpected errors
    }
  }
  // Fallback: two sequential downloads
  triggerDownload(llmsTxt, "llms.txt");
  await new Promise((r) => setTimeout(r, 400));
  triggerDownload(llmsFullTxt, "llms-full.txt");
}

function triggerDownload(text: string, filename: string) {
  const blob = new Blob([text], { type: "text/plain" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

// ── Sub-components ────────────────────────────────────────────────────────────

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
  return (
    <button
      onClick={() => saveFile(text, filename)}
      className="rounded-md border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-600 transition hover:bg-zinc-50 hover:text-zinc-900"
    >
      Download
    </button>
  );
}

function DownloadBothButton({
  llmsTxt,
  llmsFullTxt,
}: {
  llmsTxt: string;
  llmsFullTxt: string;
}) {
  const [state, setState] = useState<"idle" | "saving">("idle");

  async function handleClick() {
    setState("saving");
    await saveBoth(llmsTxt, llmsFullTxt);
    setState("idle");
  }

  const label = supportsDirectoryPicker()
    ? "Download Both…"   // "…" signals a folder picker will open
    : "Download Both";

  return (
    <button
      onClick={handleClick}
      disabled={state === "saving"}
      className="rounded-md border border-zinc-900 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-zinc-700 disabled:opacity-50"
    >
      {state === "saving" ? "Saving…" : label}
    </button>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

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

      {/* Download Both — sits above the tabs so it's always visible */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-zinc-400">
          {supportsDirectoryPicker()
            ? "Choose a folder to save both files."
            : "Downloads both files to your default downloads folder."}
        </span>
        <DownloadBothButton
          llmsTxt={result.llms_txt}
          llmsFullTxt={result.llms_full_txt}
        />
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
