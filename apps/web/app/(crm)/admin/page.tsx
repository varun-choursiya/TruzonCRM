"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { SkeletonTable } from "@/components/ui/Skeleton";

interface AuditLog {
  id: string;
  actor_name?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  changes?: Record<string, unknown> | null;
  created_at: string;
}

export default function AdminPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [orgName, setOrgName] = useState("");
  const [loading, setLoading] = useState(true);

  const loadAdminData = useCallback(async () => {
    setLoading(true);
    try {
      const [auditRes, orgRes] = await Promise.all([
        apiRequest<AuditLog[]>("/admin/audit-logs"),
        apiRequest<{ id: string; name: string; slug: string }>("/admin/organization"),
      ]);
      setLogs(auditRes);
      setOrgName(orgRes.name);
    } catch (err) {
      toast({
        title: "Admin access error",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadAdminData();
  }, [loadAdminData]);

  const handleSaveOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/admin/organization", {
        method: "PATCH",
        body: JSON.stringify({ name: orgName }),
      });
      toast({ title: "Organization settings updated", variant: "success" });
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Administration Control Center</h2>
        <p className="text-sm text-slate-500">
          Centralized monitoring, organization configuration, and immutable audit trail
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link href="/employees" className="rounded-2xl border border-slate-200 bg-white p-4 hover:border-emerald-300">
          <p className="text-xs font-semibold text-slate-500">Employee Approvals</p>
          <p className="mt-1 text-sm font-bold text-emerald-700">Review Signups & Roles →</p>
        </Link>
        <Link href="/attendance" className="rounded-2xl border border-slate-200 bg-white p-4 hover:border-emerald-300">
          <p className="text-xs font-semibold text-slate-500">Attendance Monitoring</p>
          <p className="mt-1 text-sm font-bold text-emerald-700">Verify Selfies & GPS →</p>
        </Link>
        <Link href="/travel" className="rounded-2xl border border-slate-200 bg-white p-4 hover:border-emerald-300">
          <p className="text-xs font-semibold text-slate-500">Travel & Petrol</p>
          <p className="mt-1 text-sm font-bold text-emerald-700">Approve Claims & Payouts →</p>
        </Link>
        <Link href="/imports" className="rounded-2xl border border-slate-200 bg-white p-4 hover:border-emerald-300">
          <p className="text-xs font-semibold text-slate-500">Excel Workbook Imports</p>
          <p className="mt-1 text-sm font-bold text-emerald-700">Upload & Map Sheets →</p>
        </Link>
      </div>

      {user?.role === "owner" && (
        <form
          onSubmit={handleSaveOrg}
          className="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200 bg-white p-5"
        >
          <div className="min-w-[240px] flex-1">
            <label className="block text-xs font-semibold text-slate-600">
              Company / Organization Name (Owner Only)
            </label>
            <input
              required
              value={orgName}
              onChange={(e) => setOrgName(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            Save Company Name
          </button>
        </form>
      )}

      {loading ? (
        <SkeletonTable />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="flex items-center gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            <h3 className="text-xs font-bold uppercase tracking-wide text-slate-700">
              Recent Audit Logs ({logs.length})
            </h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Timestamp</th>
                  <th className="px-4 py-2.5">Actor</th>
                  <th className="px-4 py-2.5">Action</th>
                  <th className="px-4 py-2.5">Entity</th>
                  <th className="px-4 py-2.5">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td className="px-4 py-2.5 text-slate-500">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 font-semibold text-slate-900">
                      {log.actor_name || "System"}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-emerald-700">{log.action}</td>
                    <td className="px-4 py-2.5 text-slate-600">{log.entity_type}</td>
                    <td className="max-w-md truncate px-4 py-2.5 font-mono text-[11px] text-slate-500">
                      {log.changes ? JSON.stringify(log.changes) : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
