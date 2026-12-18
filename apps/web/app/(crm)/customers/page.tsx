"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Plus, Search, X } from "lucide-react";
import type { Customer, PaginatedResponse } from "@truzon/shared-types";
import { apiRequest, ApiError } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function CustomersPage() {
  const { toast } = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({
    name: "",
    phone: "",
    email: "",
    area: "",
    city: "",
    customer_type: "residential",
    required_kw: "",
    quotation_sent: true,
    site_visit_done: false,
    notes: "",
  });

  const [shiftingCustomer, setShiftingCustomer] = useState<Customer | null>(null);
  const [shiftForm, setShiftForm] = useState({
    project_status: "completed",
    work_type: "installation",
    completion_status: "Done",
    notes: "",
  });

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: "1", page_size: "50" });
      if (search.trim()) params.set("search", search.trim());
      const res = await apiRequest<PaginatedResponse<Customer>>(`/customers?${params.toString()}`);
      setCustomers(res.items);
      setTotal(res.total);
    } catch (err) {
      toast({
        title: "Failed to load customers",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [search, toast]);

  useEffect(() => {
    void loadCustomers();
  }, [loadCustomers]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<Customer>("/customers", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          email: form.email || null,
          required_kw: form.required_kw ? Number(form.required_kw) : null,
        }),
      });
      toast({ title: "Customer created", variant: "success" });
      setShowCreate(false);
      setForm({
        name: "",
        phone: "",
        email: "",
        area: "",
        city: "",
        customer_type: "residential",
        required_kw: "",
        quotation_sent: true,
        site_visit_done: false,
        notes: "",
      });
      void loadCustomers();
    } catch (err) {
      toast({
        title: "Failed to create customer",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleToggleQuotationVisit = async (
    c: Customer,
    field: "quotation_sent" | "site_visit_done"
  ) => {
    try {
      await apiRequest(`/customers/${c.id}`, {
        method: "PATCH",
        body: JSON.stringify({ [field]: !c[field] }),
      });
      void loadCustomers();
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleShiftToProgress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!shiftingCustomer) return;
    try {
      await apiRequest(`/customers/${shiftingCustomer.id}/shift-to-progress`, {
        method: "POST",
        body: JSON.stringify(shiftForm),
      });
      toast({
        title: "Shifted to Completed / Installed Work",
        description: `${shiftingCustomer.name} added to Completed Work.`,
        variant: "success",
      });
      setShiftingCustomer(null);
      void loadCustomers();
    } catch (err) {
      toast({
        title: "Failed to shift customer",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Customers ({total})</h2>
          <p className="text-sm text-slate-500">
            Interested clients with quotation sent or site visit completed — shift to Progress/Installed once solar is installed
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
        >
          <Plus className="h-4 w-4" />
          Add Customer
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <div className="relative max-w-md">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search customer name, code, phone, city..."
            className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-emerald-600"
          />
        </div>
      </div>

      {loading ? (
        <SkeletonTable />
      ) : customers.length === 0 ? (
        <EmptyState
          title="No customers yet"
          description="Move interested follow-ups to Customers or create a customer directly."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">kW</th>
                  <th className="px-4 py-3">Quotation / Visit</th>
                  <th className="px-4 py-3">Progress Status</th>
                  <th className="px-4 py-3">Owner</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {customers.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-emerald-700">
                      {c.customer_code}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{c.name}</p>
                      <p className="text-xs text-slate-500">
                        {c.phone} {[c.area, c.city].filter(Boolean).join(", ") ? `• ${[c.area, c.city].filter(Boolean).join(", ")}` : ""}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs font-semibold text-slate-800">
                      {c.required_kw ? `${c.required_kw} kW` : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1.5 text-[11px]">
                        <button
                          type="button"
                          onClick={() => void handleToggleQuotationVisit(c, "quotation_sent")}
                          className={`rounded-full border px-2 py-0.5 font-semibold ${
                            c.quotation_sent
                              ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                              : "border-slate-200 bg-slate-50 text-slate-500"
                          }`}
                        >
                          {c.quotation_sent ? "Quotation Sent ✓" : "Quotation Pending"}
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleToggleQuotationVisit(c, "site_visit_done")}
                          className={`rounded-full border px-2 py-0.5 font-semibold ${
                            c.site_visit_done
                              ? "border-sky-200 bg-sky-50 text-sky-700"
                              : "border-slate-200 bg-slate-50 text-slate-500"
                          }`}
                        >
                          {c.site_visit_done ? "Visit Done ✓" : "Visit Pending"}
                        </button>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={c.project_status || "quotation_visit"} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <p className="font-medium text-slate-800">
                        {c.assigned_employee_name || "Unassigned"}
                      </p>
                      {c.created_by_name && (
                        <p className="text-[11px] text-slate-500">By: {c.created_by_name}</p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {c.project_status !== "completed" && (
                        <button
                          type="button"
                          onClick={() => {
                            setShiftingCustomer(c);
                            setShiftForm({
                              project_status: "completed",
                              work_type: "installation",
                              completion_status: "Done",
                              notes: c.notes || "",
                            });
                          }}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Solar Installed
                        </button>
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
              <h3 className="text-lg font-bold text-slate-900">New Customer</h3>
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
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-2 gap-3">
                <input
                  required
                  placeholder="Phone Number *"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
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
                  placeholder="Area"
                  value={form.area}
                  onChange={(e) => setForm({ ...form, area: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  placeholder="City"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex gap-4 text-xs font-medium text-slate-700">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={form.quotation_sent}
                    onChange={(e) => setForm({ ...form, quotation_sent: e.target.checked })}
                  />
                  Quotation Sent
                </label>
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={form.site_visit_done}
                    onChange={(e) => setForm({ ...form, site_visit_done: e.target.checked })}
                  />
                  Site Visit Done
                </label>
              </div>
              <textarea
                rows={2}
                placeholder="Notes"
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
                  Create Customer
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {shiftingCustomer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">Shift to Progress / Installed</h3>
                <p className="text-xs text-slate-500">{shiftingCustomer.name}</p>
              </div>
              <button type="button" onClick={() => setShiftingCustomer(null)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleShiftToProgress} className="space-y-3">
              <select
                value={shiftForm.project_status}
                onChange={(e) =>
                  setShiftForm({
                    ...shiftForm,
                    project_status: e.target.value,
                    completion_status: e.target.value === "completed" ? "Done" : "In Progress",
                  })
                }
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="completed">Solar Installed (Completed)</option>
                <option value="installation_in_progress">Installation In Progress</option>
              </select>
              <select
                value={shiftForm.work_type}
                onChange={(e) => setShiftForm({ ...shiftForm, work_type: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="installation">Solar Installation</option>
                <option value="meter_setup">Meter Setup</option>
              </select>
              <textarea
                rows={2}
                placeholder="Installation / Progress Notes"
                value={shiftForm.notes}
                onChange={(e) => setShiftForm({ ...shiftForm, notes: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShiftingCustomer(null)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  Save to Completed Work
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
