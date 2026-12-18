"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  ArrowRightLeft,
  Download,
  PhoneCall,
  Plus,
  Search,
  UserPlus,
  X,
} from "lucide-react";
import type { Lead, PaginatedResponse, User } from "@truzon/shared-types";
import { apiDownloadBlob, apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function LeadsPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isAdmin = user?.role === "owner" || user?.role === "admin";

  const [leads, setLeads] = useState<Lead[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [reviewFilter, setReviewFilter] = useState("");
  const [ownerFilter, setOwnerFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const [employees, setEmployees] = useState<User[]>([]);

  const [showCreate, setShowCreate] = useState(false);
  const [editingLead, setEditingLead] = useState<Lead | null>(null);
  const [followupLead, setFollowupLead] = useState<Lead | null>(null);
  const [followupForm, setFollowupForm] = useState({ notes: "", next_followup_at: "" });
  const [detailLead, setDetailLead] = useState<{
    lead: Lead;
    activities: Array<{ id: string; activity_type: string; summary: string; created_at: string }>;
  } | null>(null);

  const [form, setForm] = useState({
    customer_name: "",
    phone: "",
    secondary_phone: "",
    email: "",
    area: "",
    city: "",
    address: "",
    customer_type: "residential",
    required_kw: "",
    lead_source: "",
    assigned_to: "",
    progress_notes: "",
    notes: "",
    allow_duplicate_phone: false,
  });
  const [saving, setSaving] = useState(false);
  const [dupConflict, setDupConflict] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "20" });
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter) params.set("status", statusFilter);
      if (reviewFilter === "true") params.set("needs_review", "true");
      if (ownerFilter && isAdmin) params.set("owner_id", ownerFilter);

      const [res, empRes] = await Promise.all([
        apiRequest<PaginatedResponse<Lead>>(`/leads?${params.toString()}`),
        apiRequest<User[]>("/employees"),
      ]);
      setLeads(res.items);
      setTotal(res.total);
      setEmployees(empRes);
    } catch (err) {
      toast({
        title: "Failed to load leads",
        description: err instanceof ApiError ? err.detail : "Unexpected error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, reviewFilter, ownerFilter, isAdmin, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const resetForm = () => {
    setForm({
      customer_name: "",
      phone: "",
      secondary_phone: "",
      email: "",
      area: "",
      city: "",
      address: "",
      customer_type: "residential",
      required_kw: "",
      lead_source: "",
      assigned_to: "",
      progress_notes: "",
      notes: "",
      allow_duplicate_phone: false,
    });
    setDupConflict(null);
  };

  const handleSave = async (e: React.FormEvent, forceDup = false) => {
    e.preventDefault();
    setSaving(true);
    setDupConflict(null);
    const payload = {
      customer_name: form.customer_name,
      phone: form.phone || null,
      secondary_phone: form.secondary_phone || null,
      email: form.email || null,
      area: form.area || null,
      city: form.city || null,
      address: form.address || null,
      customer_type: form.customer_type,
      required_kw: form.required_kw ? Number(form.required_kw) : null,
      lead_source: form.lead_source || null,
      assigned_to: form.assigned_to || null,
      progress_notes: form.progress_notes || null,
      notes: form.notes || null,
      allow_duplicate_phone: forceDup || form.allow_duplicate_phone,
    };

    try {
      if (editingLead) {
        await apiRequest<Lead>(`/leads/${editingLead.id}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        toast({ title: "Lead updated", variant: "success" });
        setEditingLead(null);
      } else {
        await apiRequest<Lead>("/leads", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        toast({ title: "Lead created", variant: "success" });
        setShowCreate(false);
      }
      resetForm();
      void loadData();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setDupConflict(err.detail);
      } else {
        toast({
          title: "Could not save lead",
          description: err instanceof ApiError ? err.detail : "Error",
          variant: "error",
        });
      }
    } finally {
      setSaving(false);
    }
  };

  const openEdit = (lead: Lead) => {
    setEditingLead(lead);
    setForm({
      customer_name: lead.customer_name,
      phone: lead.phone || "",
      secondary_phone: lead.secondary_phone || "",
      email: lead.email || "",
      area: lead.area || "",
      city: lead.city || "",
      address: lead.address || "",
      customer_type: lead.customer_type || "residential",
      required_kw: lead.required_kw ? String(lead.required_kw) : "",
      lead_source: lead.lead_source || "",
      assigned_to: lead.assigned_to || "",
      progress_notes: lead.progress_notes || "",
      notes: lead.notes || "",
      allow_duplicate_phone: true,
    });
  };

  const handleSendToFollowUp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!followupLead) return;
    try {
      await apiRequest(`/leads/${followupLead.id}/send-to-followup`, {
        method: "POST",
        body: JSON.stringify({
          notes: followupForm.notes,
          next_followup_at: followupForm.next_followup_at
            ? new Date(followupForm.next_followup_at).toISOString()
            : null,
        }),
      });
      toast({
        title: "Sent to Follow-ups",
        description: `${followupLead.customer_name} added to Follow-ups for call/meeting scheduling.`,
        variant: "success",
      });
      setFollowupLead(null);
      setFollowupForm({ notes: "", next_followup_at: "" });
      void loadData();
    } catch (err) {
      toast({
        title: "Failed to send to follow-up",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const openDetail = async (leadId: string) => {
    try {
      const res = await apiRequest<{
        lead: Lead;
        activities: Array<{ id: string; activity_type: string; summary: string; created_at: string }>;
      }>(`/leads/${leadId}`);
      setDetailLead(res);
    } catch (err) {
      toast({
        title: "Failed to load details",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleConvert = async (lead: Lead) => {
    try {
      await apiRequest(`/leads/${lead.id}/convert`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      toast({ title: "Lead converted to Customer", variant: "success" });
      setDetailLead(null);
      void loadData();
    } catch (err) {
      toast({
        title: "Conversion failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleExportCsv = async () => {
    try {
      const blob = await apiDownloadBlob("/leads/export/csv");
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "truzon_leads.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast({
        title: "Export failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Leads Management</h2>
          <p className="text-sm text-slate-500">
            Track solar inquiries, kW requirements, assignments, and customer conversions
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" />
            Export CSV
          </button>
          <button
            type="button"
            onClick={() => {
              resetForm();
              setShowCreate(true);
            }}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
          >
            <Plus className="h-4 w-4" />
            New Lead
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search name, phone, area, lead #..."
            className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm outline-none focus:border-emerald-600"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-700"
        >
          <option value="">All Statuses</option>
          <option value="new">New</option>
          <option value="in_followup">In Follow-up</option>
          <option value="converted">Moved to Customer</option>
          <option value="lost">Lost</option>
        </select>
        <select
          value={reviewFilter}
          onChange={(e) => {
            setPage(1);
            setReviewFilter(e.target.value);
          }}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-700"
        >
          <option value="">All Records</option>
          <option value="true">Needs Admin Review</option>
        </select>
        {isAdmin && (
          <select
            value={ownerFilter}
            onChange={(e) => {
              setPage(1);
              setOwnerFilter(e.target.value);
            }}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-700"
          >
            <option value="">All Users (Owner Filter)</option>
            {employees.map((emp) => (
              <option key={emp.id} value={emp.id}>
                {emp.full_name} ({emp.role})
              </option>
            ))}
          </select>
        )}
      </div>

      {loading ? (
        <SkeletonTable />
      ) : leads.length === 0 ? (
        <EmptyState
          title="No leads found"
          description="Create a new lead or import your company Excel workbook to populate Truzon Solar leads."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Lead #</th>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">kW</th>
                  <th className="px-4 py-3">Area / City</th>
                  <th className="px-4 py-3">Notes</th>
                  <th className="px-4 py-3">Assigned</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {leads.map((lead) => (
                  <tr key={lead.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-700">
                      {lead.lead_number}
                      {lead.needs_admin_review && (
                        <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-sans text-amber-800">
                          Review
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => void openDetail(lead.id)}
                        className="font-semibold text-slate-900 hover:text-emerald-700 hover:underline"
                      >
                        {lead.customer_name}
                      </button>
                      <p className="text-xs text-slate-500">
                        {lead.phone || "No phone"}
                        {lead.secondary_phone ? ` / ${lead.secondary_phone}` : ""}
                      </p>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-800">
                      {lead.required_kw ? `${lead.required_kw} kW` : "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {[lead.area, lead.city].filter(Boolean).join(", ") || "—"}
                    </td>
                    <td className="max-w-xs truncate px-4 py-3 text-xs text-slate-700">
                      {lead.progress_notes || lead.notes || "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <p className="font-medium text-slate-800">
                        {lead.assigned_employee_name || "Unassigned"}
                      </p>
                      {isAdmin && lead.created_by_name && (
                        <p className="text-[11px] text-slate-500">By: {lead.created_by_name}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={lead.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => openEdit(lead)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          Edit
                        </button>
                        {!lead.is_converted && (
                          <button
                            type="button"
                            onClick={() => {
                              setFollowupLead(lead);
                              setFollowupForm({
                                notes: lead.progress_notes || "Contacted — schedule call/meeting",
                                next_followup_at: "",
                              });
                            }}
                            className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                          >
                            <PhoneCall className="h-3 w-3" />
                            Follow-up
                          </button>
                        )}
                        {!lead.is_converted && (
                          <button
                            type="button"
                            onClick={() => void handleConvert(lead)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                          >
                            <ArrowRightLeft className="h-3 w-3" />
                            Customer
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
            <span>
              Showing {leads.length} of {total} leads
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="rounded-lg border border-slate-200 px-3 py-1 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page * 20 >= total}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-slate-200 px-3 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Create / Edit Modal */}
      {(showCreate || editingLead) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">
                {editingLead ? `Edit Lead ${editingLead.lead_number}` : "Create Solar Lead"}
              </h3>
              <button
                type="button"
                onClick={() => {
                  setShowCreate(false);
                  setEditingLead(null);
                }}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {dupConflict && (
              <div className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
                <p className="font-semibold">{dupConflict}</p>
                <button
                  type="button"
                  onClick={(e) => void handleSave(e, true)}
                  className="mt-2 rounded-lg bg-amber-700 px-3 py-1.5 font-semibold text-white hover:bg-amber-800"
                >
                  Create Anyway (Separate kW Inquiry)
                </button>
              </div>
            )}

            <form onSubmit={(e) => void handleSave(e)} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Customer Name *</label>
                <input
                  required
                  value={form.customer_name}
                  onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Phone Number</label>
                <input
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Required Solar (kW)</label>
                <input
                  type="number"
                  step="0.1"
                  value={form.required_kw}
                  onChange={(e) => setForm({ ...form, required_kw: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Lead Source</label>
                <input
                  value={form.lead_source}
                  onChange={(e) => setForm({ ...form, lead_source: e.target.value })}
                  placeholder="Call / Walk-in / Referral"
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Area</label>
                <input
                  value={form.area}
                  onChange={(e) => setForm({ ...form, area: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">City</label>
                <input
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              {isAdmin && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Assigned Employee</label>
                  <select
                    value={form.assigned_to}
                    onChange={(e) => setForm({ ...form, assigned_to: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="">Unassigned</option>
                    {employees.map((emp) => (
                      <option key={emp.id} value={emp.id}>
                        {emp.full_name} ({emp.employee_code || emp.role})
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700">Progress Notes</label>
                <textarea
                  rows={2}
                  value={form.progress_notes}
                  onChange={(e) => setForm({ ...form, progress_notes: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700">Additional Notes</label>
                <textarea
                  rows={2}
                  value={form.notes}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-3 sm:col-span-2">
                <button
                  type="button"
                  onClick={() => {
                    setShowCreate(false);
                    setEditingLead(null);
                  }}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-xl bg-emerald-600 px-5 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {saving ? "Saving..." : editingLead ? "Save Changes" : "Create Lead"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Detail Drawer */}
      {detailLead && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40">
          <div className="h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between border-b border-slate-200 pb-4">
              <div>
                <span className="font-mono text-xs font-semibold text-emerald-700">
                  {detailLead.lead.lead_number}
                </span>
                <h3 className="text-lg font-bold text-slate-900">
                  {detailLead.lead.customer_name}
                </h3>
                <p className="text-xs text-slate-500">{detailLead.lead.phone || "No phone"}</p>
              </div>
              <button
                type="button"
                onClick={() => setDetailLead(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-3 text-sm">
              <div className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-3">
                <div>
                  <p className="text-xs text-slate-500">Required Solar</p>
                  <p className="font-semibold">
                    {detailLead.lead.required_kw ? `${detailLead.lead.required_kw} kW` : "—"}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Status</p>
                  <p className="font-semibold capitalize">{detailLead.lead.status.replace(/_/g, " ")}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Lead Source</p>
                  <p className="font-semibold">{detailLead.lead.lead_source || "—"}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">Area / City</p>
                  <p className="font-semibold">
                    {[detailLead.lead.area, detailLead.lead.city].filter(Boolean).join(", ") || "—"}
                  </p>
                </div>
              </div>

              {detailLead.lead.progress_notes && (
                <div className="rounded-xl border border-slate-200 p-3">
                  <p className="text-xs font-semibold text-slate-500">Progress Notes</p>
                  <p className="mt-1 text-slate-800">{detailLead.lead.progress_notes}</p>
                </div>
              )}

              {!detailLead.lead.is_converted && (
                <button
                  type="button"
                  onClick={() => void handleConvert(detailLead.lead)}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700"
                >
                  <UserPlus className="h-4 w-4" />
                  Convert Lead to Customer
                </button>
              )}

              <div className="pt-4">
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Activity History
                </h4>
                <div className="space-y-2">
                  {detailLead.activities.map((act) => (
                    <div key={act.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs font-semibold text-slate-800">{act.summary}</p>
                      <p className="mt-0.5 text-[11px] text-slate-400">
                        {new Date(act.created_at).toLocaleString()}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Send to Follow-up Modal */}
      {followupLead && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">Send to Follow-up</h3>
                <p className="text-xs text-slate-500">{followupLead.customer_name}</p>
              </div>
              <button
                type="button"
                onClick={() => setFollowupLead(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSendToFollowUp} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Next Call / Meeting Date & Time
                </label>
                <input
                  type="datetime-local"
                  value={followupForm.next_followup_at}
                  onChange={(e) =>
                    setFollowupForm({ ...followupForm, next_followup_at: e.target.value })
                  }
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Call / Meeting Notes *
                </label>
                <textarea
                  required
                  rows={3}
                  value={followupForm.notes}
                  onChange={(e) => setFollowupForm({ ...followupForm, notes: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setFollowupLead(null)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
                >
                  Schedule Follow-up
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
