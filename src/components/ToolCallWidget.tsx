"use client";

import { ChevronDown, ChevronRight, CheckCircle2, AlertTriangle, Wrench } from "lucide-react";
import { useState } from "react";
import type { ToolCall } from "@/lib/types";
import { cn } from "@/lib/utils";

function summarize(value: unknown) {
  if (!value) return "no data";
  if (Array.isArray(value)) return `${value.length} item(s)`;
  if (typeof value !== "object") return String(value);
  const object = value as Record<string, unknown>;
  if ("title" in object) return String(object.title);
  if ("matches" in object && Array.isArray(object.matches)) return `${object.matches.length} match(es)`;
  if ("estimates" in object && Array.isArray(object.estimates)) return `${object.estimates.length} estimate(s)`;
  if ("effort_min_md" in object && "effort_max_md" in object) {
    return `${object.effort_min_md}-${object.effort_max_md} md`;
  }
  return Object.keys(object).slice(0, 4).join(", ") || "object";
}

export function ToolCallWidget({ call }: { call: ToolCall }) {
  const [open, setOpen] = useState(false);
  const failed = call.status === "failed";

  return (
    <div
      className={cn(
        "my-2 border bg-white text-xs shadow-[2px_2px_0_#d4d4d8]",
        failed ? "border-red-300" : "border-zinc-300",
      )}
      data-testid="tool-call-widget"
    >
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center gap-2 px-3 py-2 text-left"
      >
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        <Wrench size={14} className="text-blue-700" />
        <span className="font-mono font-semibold uppercase text-zinc-900">{call.name}</span>
        <span
          className={cn(
            "ml-auto flex items-center gap-1 font-mono uppercase",
            failed ? "text-red-700" : "text-emerald-700",
          )}
        >
          {failed ? <AlertTriangle size={13} /> : <CheckCircle2 size={13} />}
          {call.status}
        </span>
      </button>
      <div className="border-t border-zinc-200 px-3 py-2 font-mono text-zinc-600">
        args: {summarize(call.arguments)} · result: {failed ? call.error_text : summarize(call.result)}
      </div>
      {open ? (
        <pre className="max-h-80 overflow-auto border-t border-zinc-200 bg-zinc-950 p-3 text-[11px] leading-5 text-zinc-100">
          {JSON.stringify({ arguments: call.arguments, result: call.result, error: call.error_text }, null, 2)}
        </pre>
      ) : null}
    </div>
  );
}
