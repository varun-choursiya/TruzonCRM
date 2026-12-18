"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Plus, Search, UserPlus, X } from "lucide-react";
import type { FollowUp, PaginatedResponse, User } from "@truzon/shared-types";
import { apiRequest, ApiError } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function FollowUpsPage() {
  const { toast } = useToast();
  const [items, setItems] = useState<FollowUp[]>([]);
  const [employees, setEmployees] = useState<User[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [movingFollowUp, setMovingFollowUp] = useState<FollowUp | null>(null);
  const [moveForm, setMoveForm] = useState({
    phone: "",
    required_kw: "",
    quotation_sent: true,
    site_visit_done: false,
    notes: "",
  });

  const [form, setForm] = useState({
    customer_name: "",
    contact_number: "",
    required_kw: "",
    assigned_to: "",
    notes: "",
    next_followup_at: "",
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: "1", page_size: "100" });
      if (statusFilter) params.set("status", statusFilter);
      if (search.trim()) params.set("search", search.trim());
      const [res, emps] = await Promise.all([
        apiRequest<PaginatedResponse<FollowUp>>(`/follow-ups?${params.toString()}`),
        apiRequest<User[]>("/employees"),
      ]);
      setItems(res.items);
      setEmployees(emps);
    } catch (err) {
      toast({
        title: "Failed to load follow-ups",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/follow-ups", {
        method: "POST",
        body: JSON.stringify({
          customer_name: form.customer_name,
          contact_number: form.contact_number || null,
          required_kw: form.required_kw ? Number(form.required_kw) : null,
          assigned_to: form.assigned_to || null,
          notes: form.notes,
          next_followup_at: form.next_followup_at
            ? new Date(form.next_followup_at).toISOString()
            : null,
        }),
      });
      toast({ title: "Follow-up scheduled", variant: "success" });
      setShowCreate(false);
      setForm({
        customer_name: "",
        contact_number: "",
        required_kw: "",
        assigned_to: "",
        notes: "",
        next_followup_at: "",
      });
      void loadData();
    } catch (err) {
      toast({
        title: "Failed to create follow-up",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleComplete = async (fu: FollowUp) => {
    try {
      await apiRequest(`/follow-ups/${fu.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "completed" }),
      });
      toast({ title: "Marked follow-up completed", variant: "success" });
      void loadData();
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleMoveToCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!movingFollowUp) return;
    try {
      await apiRequest(`/follow-ups/${movingFollowUp.id}/move-to-customer`, {
        method: "POST",
        body: JSON.stringify({
          phone: moveForm.phone || null,
          required_kw: moveForm.required_kw ? Number(moveForm.required_kw) : null,
          quotation_sent: moveForm.quotation_sent,
          site_visit_done: moveForm.site_visit_done,
          notes: moveForm.notes || null,
        }),
      });
      toast({
        title: "Moved to Customers",
        description: `${movingFollowUp.customer_name} moved to Customers (Quotation / Visit).`,
        variant: "success",
      });
      setMovingFollowUp(null);
      void loadData();
    } catch (err) {
      toast({
        title: "Move failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Follow-up Management</h2>
          <p className="text-sm text-slate-500">
            Track scheduled calls, pending/overdue reminders, and preserved company notes
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
        >
          <Plus className="h-4 w-4" />
          New Follow-up
        </button>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search customer, phone, or notes..."
            className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-emerald-600"
          />
        </div>
        <div className="flex gap-1.5">
          {["", "pending", "overdue", "completed"].map((st) => (
            <button
              key={st || "all"}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold capitalize ${
                statusFilter === st
                  ? "bg-emerald-600 text-white"
                  : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              {st || "All"}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <SkeletonTable />
      ) : items.length === 0 ? (
        <EmptyState
          title="No follow-ups matching filters"
          description="Schedule a new follow-up or import the Follow-up worksheet from Excel Imports."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Contact</th>
                  <th className="px-4 py-3">kW</th>
                  <th className="px-4 py-3">Original / Follow-up Notes</th>
                  <th className="px-4 py-3">Next Call</th>
                  <th className="px-4 py-3">Assigned</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((fu) => (
                  <tr key={fu.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-semibold text-slate-900">{fu.customer_name}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{fu.contact_number || "—"}</td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-800">
                      {fu.required_kw ? `${fu.required_kw} kW` : "—"}
                    </td>
                    <td className="max-w-md px-4 py-3 text-xs text-slate-700">{fu.notes}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {fu.next_followup_at
                        ? new Date(fu.next_followup_at).toLocaleString()
                        : "Unscheduled"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <p className="font-medium text-slate-800">
                        {fu.assigned_employee_name || "Unassigned"}
                      </p>
                      {fu.created_by_name && (
                        <p className="text-[11px] text-slate-500">By: {fu.created_by_name}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={fu.computed_status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {fu.computed_status !== "completed" && (
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => {
                              setMovingFollowUp(fu);
                              setMoveForm({
                                phone: fu.contact_number || "",
                                required_kw: fu.required_kw ? String(fu.required_kw) : "",
                                quotation_sent: true,
                                site_visit_done: false,
                                notes: fu.notes || "",
                              });
                            }}
                            className="inline-flex items-center gap-1 rounded-lg bg-sky-50 px-2.5 py-1 text-xs font-semibold text-sky-700 hover:bg-sky-100"
                          >
                            <UserPlus className="h-3.5 w-3.5" />
                            To Customer
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleComplete(fu)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                          >
                            <Check className="h-3.5 w-3.5" />
                            Done
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">Schedule Follow-up</h3>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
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
                <input
                  placeholder="Contact Number"
                  value={form.contact_number}
                  onChange={(e) => setForm({ ...form, contact_number: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="number"
                  step="0.1"
                  placeholder="Required kW"
                  value={form.required_kw}
                  onChange={(e) => setForm({ ...form, required_kw: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <input
                  type="datetime-local"
                  value={form.next_followup_at}
                  onChange={(e) => setForm({ ...form, next_followup_at: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
                <select
                  value={form.assigned_to}
                  onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Assign to me</option>
                  {employees.map((e) => (
                    <option key={e.id} value={e.id}>
                      {e.full_name}
                    </option>
                  ))}
                </select>
              </div>
              <textarea
                required
                rows={3}
                placeholder="Follow-up Notes *"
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
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
                >
                  Save Follow-up
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {movingFollowUp && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">Move to Customer</h3>
                <p className="text-xs text-slate-500">{movingFollowUp.customer_name}</p>
              </div>
              <button type="button" onClick={() => setMovingFollowUp(null)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleMoveToCustomer} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <input
                  required
                  placeholder="Phone Number *"
                  value={moveForm.phone}
                  onChange={(e) => setMoveForm({ ...moveForm, phone: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="number"
                  step="0.1"
                  placeholder="Required kW"
                  value={moveForm.required_kw}
                  onChange={(e) => setMoveForm({ ...moveForm, required_kw: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex gap-4 text-xs font-medium text-slate-700">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={moveForm.quotation_sent}
                    onChange={(e) =>
                      setMoveForm({ ...moveForm, quotation_sent: e.target.checked })
                    }
                  />
                  Quotation Sent
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={moveForm.site_visit_done}
                    onChange={(e) =>
                      setMoveForm({ ...moveForm, site_visit_done: e.target.checked })
                    }
                  />
                  Site Visit Done
                </label>
              </div>
              <textarea
                rows={2}
                placeholder="Quotation / Visit Notes"
                value={moveForm.notes}
                onChange={(e) => setMoveForm({ ...moveForm, notes: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setMovingFollowUp(null)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
                >
                  Move to Customers
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
