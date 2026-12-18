"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Check, Plus, X } from "lucide-react";
import type { TravelLog, User } from "@truzon/shared-types";
import { apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function TravelPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isAdmin = user?.role === "owner" || user?.role === "admin";

  const [logs, setLogs] = useState<TravelLog[]>([]);
  const [employees, setEmployees] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({
    travel_date: new Date().toISOString().slice(0, 10),
    morning_odometer: "",
    evening_odometer: "",
    notes: "",
  });

  const [assigningLog, setAssigningLog] = useState<TravelLog | null>(null);
  const [selectedEmpId, setSelectedEmpId] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [tRes, eRes] = await Promise.all([
        apiRequest<TravelLog[]>("/travel"),
        apiRequest<User[]>("/employees"),
      ]);
      setLogs(tRes);
      setEmployees(eRes);
    } catch (err) {
      toast({
        title: "Failed to load travel records",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const morning = Number(form.morning_odometer || 0);
  const evening = Number(form.evening_odometer || 0);
  const previewDistance = evening >= morning ? evening - morning : null;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (evening < morning) {
      toast({
        title: "Invalid odometer reading",
        description: "Evening reading cannot be lower than morning reading.",
        variant: "error",
      });
      return;
    }
    try {
      await apiRequest("/travel", {
        method: "POST",
        body: JSON.stringify({
          travel_date: form.travel_date,
          morning_odometer: morning,
          evening_odometer: evening,
          notes: form.notes || null,
        }),
      });
      toast({ title: "Travel log submitted", variant: "success" });
      setShowCreate(false);
      setForm({
        travel_date: new Date().toISOString().slice(0, 10),
        morning_odometer: "",
        evening_odometer: "",
        notes: "",
      });
      void loadData();
    } catch (err) {
      toast({
        title: "Submission failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleApproval = async (id: string, decision: "approved" | "rejected") => {
    try {
      await apiRequest(`/travel/${id}/approval`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      toast({ title: `Travel log ${decision}`, variant: "success" });
      void loadData();
    } catch (err) {
      toast({
        title: "Action failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleAssignEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assigningLog || !selectedEmpId) return;
    try {
      await apiRequest(`/travel/${assigningLog.id}/assign`, {
        method: "POST",
        body: JSON.stringify({ employee_id: selectedEmpId }),
      });
      toast({ title: "Employee assigned to travel log", variant: "success" });
      setAssigningLog(null);
      setSelectedEmpId("");
      void loadData();
    } catch (err) {
      toast({
        title: "Assignment failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const totalKm = logs.reduce((acc, l) => acc + l.calculated_distance_km, 0);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Travel & Odometer Logs</h2>
          <p className="text-sm text-slate-500">
            Daily morning/evening odometer tracking ({totalKm.toLocaleString()} total KM recorded)
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
        >
          <Plus className="h-4 w-4" />
          Log Daily Travel
        </button>
      </div>

      {loading ? (
        <SkeletonTable />
      ) : logs.length === 0 ? (
        <EmptyState
          title="No travel logs yet"
          description="Submit daily morning and evening odometer readings or import the petrol worksheet."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">Morning</th>
                  <th className="px-4 py-3">Evening</th>
                  <th className="px-4 py-3">Distance</th>
                  <th className="px-4 py-3">Flags</th>
                  <th className="px-4 py-3">Approval</th>
                  {isAdmin && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-medium text-slate-900">{log.travel_date}</td>
                    <td className="px-4 py-3 text-xs">
                      {log.employee_name ? (
                        <span className="font-medium text-slate-800">{log.employee_name}</span>
                      ) : (
                        <span className="rounded bg-amber-50 px-2 py-0.5 font-semibold text-amber-800">
                          Unassigned (Import)
                        </span>
                      )}
                      {isAdmin && log.created_by_name && (
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          Uploaded/Created by: {log.created_by_name}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs">{log.morning_odometer}</td>
                    <td className="px-4 py-3 font-mono text-xs">{log.evening_odometer}</td>
                    <td className="px-4 py-3 font-semibold text-emerald-700">
                      {log.calculated_distance_km} km
                      {log.has_distance_discrepancy && log.reported_distance_km !== null && (
                        <p className="text-[11px] font-normal text-amber-700">
                          Sheet reported: {log.reported_distance_km} km
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {log.is_zero_reading && (
                        <span className="mr-1 rounded bg-slate-100 px-2 py-0.5 text-slate-600">
                          Zero Reading
                        </span>
                      )}
                      {log.has_distance_discrepancy && (
                        <span className="inline-flex items-center gap-1 rounded bg-amber-50 px-2 py-0.5 text-amber-700">
                          <AlertTriangle className="h-3 w-3" />
                          Mismatch
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={log.approval_status} />
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          {!log.employee_id && (
                            <button
                              type="button"
                              onClick={() => {
                                setAssigningLog(log);
                                setSelectedEmpId(employees[0]?.id || "");
                              }}
                              className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                            >
                              Assign
                            </button>
                          )}
                          {log.approval_status === "pending" && log.employee_id && (
                            <>
                              <button
                                type="button"
                                onClick={() => void handleApproval(log.id, "approved")}
                                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
                              >
                                <Check className="h-3 w-3" />
                                Approve
                              </button>
                              <button
                                type="button"
                                onClick={() => void handleApproval(log.id, "rejected")}
                                className="rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                              >
                                Reject
                              </button>
                            </>
                          )}
                        </div>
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
              <h3 className="text-lg font-bold text-slate-900">Submit Daily Travel</h3>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Travel Date</label>
                <input
                  type="date"
                  required
                  value={form.travel_date}
                  onChange={(e) => setForm({ ...form, travel_date: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Morning Odometer
                  </label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={form.morning_odometer}
                    onChange={(e) => setForm({ ...form, morning_odometer: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700">
                    Evening Odometer
                  </label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={form.evening_odometer}
                    onChange={(e) => setForm({ ...form, evening_odometer: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 px-3 py-2 text-xs">
                Calculated Distance:{" "}
                <strong className="text-emerald-700">
                  {previewDistance !== null ? `${previewDistance} km` : "Invalid (Evening < Morning)"}
                </strong>
              </div>
              <textarea
                rows={2}
                placeholder="Notes (optional)"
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
                  Submit Travel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {assigningLog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
            <h3 className="mb-3 text-base font-bold text-slate-900">
              Assign Employee ({assigningLog.travel_date})
            </h3>
            <form onSubmit={handleAssignEmployee} className="space-y-4">
              <select
                required
                value={selectedEmpId}
                onChange={(e) => setSelectedEmpId(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select Employee</option>
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name}
                  </option>
                ))}
              </select>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setAssigningLog(null)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  Assign
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
