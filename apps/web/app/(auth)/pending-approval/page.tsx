"use client";

import Link from "next/link";
import { Clock, Sun } from "lucide-react";

export default function PendingApprovalPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-50 text-amber-600">
          <Clock className="h-7 w-7" />
        </div>
        <div className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
          <Sun className="h-3.5 w-3.5" />
          Truzon Solar CRM
        </div>
        <h1 className="mt-2 text-xl font-bold text-slate-900">Account Pending Approval</h1>
        <p className="mt-2 text-sm text-slate-600">
          Your employee registration has been received. An administrator or owner at Truzon Solar
          must approve your account before you can access CRM modules.
        </p>
        <div className="mt-6">
          <Link
            href="/login"
            className="inline-flex w-full justify-center rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700"
          >
            Return to Login
          </Link>
        </div>
      </div>
    </div>
  );
}
