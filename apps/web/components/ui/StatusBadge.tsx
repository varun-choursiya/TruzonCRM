import React from "react";

const VARIANT_CLASSES: Record<string, string> = {
  approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
  verified: "bg-emerald-50 text-emerald-700 border-emerald-200",
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  converted: "bg-emerald-50 text-emerald-700 border-emerald-200",
  paid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  present: "bg-emerald-50 text-emerald-700 border-emerald-200",
  valid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  imported: "bg-emerald-50 text-emerald-700 border-emerald-200",

  pending: "bg-amber-50 text-amber-700 border-amber-200",
  unpaid: "bg-amber-50 text-amber-700 border-amber-200",
  needs_review: "bg-amber-50 text-amber-700 border-amber-200",
  flagged: "bg-orange-50 text-orange-700 border-orange-200",
  duplicate: "bg-slate-100 text-slate-700 border-slate-200",

  rejected: "bg-rose-50 text-rose-700 border-rose-200",
  overdue: "bg-rose-50 text-rose-700 border-rose-200",
  lost: "bg-rose-50 text-rose-700 border-rose-200",
  error: "bg-rose-50 text-rose-700 border-rose-200",

  new: "bg-sky-50 text-sky-700 border-sky-200",
  qualified: "bg-indigo-50 text-indigo-700 border-indigo-200",
  contacted: "bg-cyan-50 text-cyan-700 border-cyan-200",
};

export function StatusBadge({ value }: { value: string }) {
  const key = (value || "").toLowerCase();
  const cls = VARIANT_CLASSES[key] || "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}
    >
      {value.replace(/_/g, " ")}
    </span>
  );
}
