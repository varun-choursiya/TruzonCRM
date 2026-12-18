"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Plus, Search, X } from "lucide-react";
import type { CompletedWork, PaginatedResponse, User } from "@truzon/shared-types";
import { apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function CompletedWorkPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isAdmin = user?.role === "owner" || user?.role === "admin";

  const [works, setWorks] = useState<CompletedWork[]>([]);
  const [employees, setEmployees] = useState<User[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({
    customer_name: "",
    assigned_employee_id: "",
    team_members: "",
    work_type: "installation",
    completion_date: new Date().toISOString().slice(0, 10),
    completion_status: "Done",
    notes: "",
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: "1", page_size: "100" });
      if (search.trim()) params.set("search", search.trim());
      const [wRes, eRes] = await Promise.all([
        apiRequest<PaginatedResponse<CompletedWork>>(`/completed-work?${params.toString()}`),
        apiRequest<User[]>("/employees"),
      ]);
      setWorks(wRes.items);
      setEmployees(eRes);
    } catch (err) {
      toast({
        title: "Failed to load completed work",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [search, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/completed-work", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          assigned_employee_id: form.assigned_employee_id || null,
          completion_date: form.completion_date || null,
        }),
      });
      toast({ title: "Completed work recorded", variant: "success" });
      setShowCreate(false);
      void loadData();
    } catch (err) {
      toast({
        title: "Save failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleVerify = async (id: string, work_type?: string) => {
    try {
      await apiRequest(`/completed-work/${id}/verify`, {
        method: "POST",
        body: JSON.stringify({
          verification_status: "verified",
          work_type,
        }),
      });
      toast({ title: "Work verified", variant: "success" });
      void loadData();
    } catch (err) {
      toast({
        title: "Verification failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Completed Work</h2>
          <p className="text-sm text-slate-500">
            Track finished customer work, verification status, and imported Done sheet items
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
        >
          <Plus className="h-4 w-4" />
          Record Completed Work
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <div className="relative max-w-md">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search customer, team, or notes..."
            className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm"
          />
        </div>
      </div>

      {loading ? (
        <SkeletonTable />
      ) : works.length === 0 ? (
        <EmptyState
          title="No completed work records"
          description="Record finished installations or import the Done worksheet."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Work Type</th>
                  <th className="px-4 py-3">Employee / Team</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Sheet Status</th>
                  <th className="px-4 py-3">Verification</th>
                  {isAdmin && <th className="px-4 py-3 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {works.map((w) => (
                  <tr key={w.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-semibold text-slate-900">{w.customer_name}</td>
                    <td className="px-4 py-3 text-xs capitalize text-slate-700">
                      {w.work_type.replace(/_/g, " ")}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <p className="font-medium text-slate-800">
                        {w.assigned_employee_name || w.team_members || "Unassigned"}
                      </p>
                      {isAdmin && w.created_by_name && (
                        <p className="text-[11px] text-slate-500">By: {w.created_by_name}</p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{w.completion_date || "—"}</td>
                    <td className="px-4 py-3 text-xs font-medium">{w.completion_status}</td>
                    <td className="px-4 py-3">
                      <StatusBadge value={w.verification_status} />
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        {w.verification_status !== "verified" && (
                          <button
                            type="button"
                            onClick={() => void handleVerify(w.id)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                          >
                            <Check className="h-3.5 w-3.5" />
                            Verify
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">Record Completed Work</h3>
              <button type="button" onClick={() => setShowCreate(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <input
                required
                placeholder="Customer Name *"
                value={form.customer_name}
                onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-2 gap-3">
                <select
                  value={form.work_type}
                  onChange={(e) => setForm({ ...form, work_type: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="installation">Installation</option>
                  <option value="meter_setup">Meter Setup</option>
                  <option value="site_visit">Site Visit</option>
                  <option value="quotation">Quotation</option>
                  <option value="maintenance">Maintenance</option>
                  <option value="unspecified">Unspecified</option>
                </select>
                <input
                  type="date"
                  value={form.completion_date}
                  onChange={(e) => setForm({ ...form, completion_date: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <select
                value={form.assigned_employee_id}
                onChange={(e) => setForm({ ...form, assigned_employee_id: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Assign Employee</option>
                {employees.map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.full_name}
                  </option>
                ))}
              </select>
              <textarea
                rows={2}
                placeholder="Completion Notes"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  Save Record
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
