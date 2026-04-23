"use client";

import type { Status } from "@/app/lib/types";

const STEPS: { id: Status; label: string }[] = [
  { id: "detecting", label: "Detecting input type" },
  { id: "fetching", label: "Fetching content" },
  { id: "building", label: "Building llms.txt" },
];

const ORDER: Status[] = ["idle", "detecting", "fetching", "building", "done", "error"];

function rank(s: Status) {
  return ORDER.indexOf(s);
}

export function ProgressSteps({ status }: { status: Status }) {
  if (status === "idle") return null;

  return (
    <div className="flex flex-col gap-3 py-4">
      {STEPS.map((step) => {
        const stepRank = rank(step.id);
        const currentRank = rank(status);
        const isDone = currentRank > stepRank && status !== "error";
        const isActive = status === step.id || (status === "error" && currentRank === stepRank);
        const isPending = currentRank < stepRank;

        return (
          <div key={step.id} className="flex items-center gap-3">
            <span
              className={[
                "inline-flex h-6 w-6 flex-shrink-0 items-center justify-center rounded-full text-xs font-semibold",
                isDone
                  ? "bg-emerald-500 text-white"
                  : isActive && status !== "error"
                  ? "bg-blue-500 text-white"
                  : isActive && status === "error"
                  ? "bg-red-500 text-white"
                  : "bg-zinc-100 text-zinc-400",
              ].join(" ")}
            >
              {isDone ? "✓" : isActive ? (status === "error" ? "✕" : "·") : "·"}
            </span>

            <span
              className={[
                "text-sm",
                isDone
                  ? "text-zinc-600"
                  : isActive
                  ? "font-medium text-zinc-900"
                  : isPending
                  ? "text-zinc-400"
                  : "text-zinc-400",
              ].join(" ")}
            >
              {step.label}
              {isActive && status !== "error" && status !== "done" && (
                <span className="ml-1 animate-pulse">…</span>
              )}
            </span>
          </div>
        );
      })}
    </div>
  );
}
