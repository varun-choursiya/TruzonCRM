"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Eye, Shield, UserX, X } from "lucide-react";
import type { User } from "@truzon/shared-types";
import { apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function EmployeesPage() {
  const { user: currentUser } = useAuth();
  const { toast } = useToast();
  const isAdmin = currentUser?.role === "owner" || currentUser?.role === "admin";

  const [employees, setEmployees] = useState<User[]>([]);
  const [tab, setTab] = useState<"all" | "pending">("all");
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState<{
    employee: User;
    metrics: Record<string, number>;
  } | null>(null);

  const loadEmployees = useCallback(async () => {
    setLoading(true);
    try {
      const path = tab === "pending" && isAdmin ? "/employees/pending" : "/employees";
      const res = await apiRequest<User[]>(path);
      setEmployees(res);
    } catch (err) {
      toast({
        title: "Failed to load employees",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [tab, isAdmin, toast]);

  useEffect(() => {
    void loadEmployees();
  }, [loadEmployees]);

  const handleApproval = async (empId: string, decision: "approved" | "rejected") => {
    try {
      await apiRequest(`/employees/${empId}/approval`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          role: "employee",
          rejection_reason: decision === "rejected" ? "Rejected by administrator" : undefined,
        }),
      });
      toast({ title: `Employee ${decision}`, variant: "success" });
      void loadEmployees();
    } catch (err) {
      toast({
        title: "Approval update failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleToggleActive = async (emp: User) => {
    try {
      await apiRequest(`/employees/${emp.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !emp.is_active }),
      });
      toast({
        title: emp.is_active ? "Account deactivated" : "Account activated",
        variant: "success",
      });
      void loadEmployees();
    } catch (err) {
      toast({
        title: "Update failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleChangeRole = async (emp: User, role: string) => {
    try {
      await apiRequest(`/employees/${emp.id}`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      toast({ title: `Role updated to ${role}`, variant: "success" });
      void loadEmployees();
    } catch (err) {
      toast({
        title: "Role change failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const openDetail = async (empId: string) => {
    try {
      const res = await apiRequest<{ employee: User; metrics: Record<string, number> }>(
        `/employees/${empId}`
      );
      setDetail(res);
    } catch (err) {
      toast({
        title: "Cannot view employee details",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Employee Management</h2>
          <p className="text-sm text-slate-500">
            Manage employee directory, public signup approvals, roles, and operational metrics
          </p>
        </div>

        {isAdmin && (
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => setTab("all")}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold ${
                tab === "all" ? "bg-emerald-600 text-white" : "text-slate-600"
              }`}
            >
              All Employees
            </button>
            <button
              type="button"
              onClick={() => setTab("pending")}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold ${
                tab === "pending" ? "bg-emerald-600 text-white" : "text-slate-600"
              }`}
            >
              Pending Approvals
            </button>
          </div>
        )}
      </div>

      {loading ? (
        <SkeletonTable />
      ) : employees.length === 0 ? (
        <EmptyState
          title={tab === "pending" ? "No pending approvals" : "No employees found"}
          description={
            tab === "pending"
              ? "All public employee registrations have been reviewed."
              : "Approved employees will appear here."
          }
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Employee ID</th>
                  <th className="px-4 py-3">Name & Contact</th>
                  <th className="px-4 py-3">Dept / Designation</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Approval</th>
                  <th className="px-4 py-3">Status</th>
                  {isAdmin && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {employees.map((emp) => (
                  <tr key={emp.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-700">
                      {emp.employee_code || "Pending"}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{emp.full_name}</p>
                      <p className="text-xs text-slate-500">
                        {emp.email} • {emp.phone}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {[emp.department, emp.designation].filter(Boolean).join(" • ") || "—"}
                    </td>
                    <td className="px-4 py-3">
                      {isAdmin && emp.id !== currentUser?.id && emp.role !== "owner" ? (
                        <select
                          value={emp.role}
                          onChange={(e) => void handleChangeRole(emp, e.target.value)}
                          className="rounded-lg border border-slate-200 px-2 py-1 text-xs font-medium capitalize"
                        >
                          <option value="employee">employee</option>
                          <option value="admin">admin</option>
                          {currentUser?.role === "owner" && <option value="owner">owner</option>}
                        </select>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold capitalize text-slate-700">
                          <Shield className="h-3.5 w-3.5 text-emerald-600" />
                          {emp.role}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={emp.approval_status} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={emp.is_active ? "present" : "rejected"} />
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => void openDetail(emp.id)}
                            className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                            title="View employee activity"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </button>
                          {emp.approval_status === "pending" && (
                            <>
                              <button
                                type="button"
                                onClick={() => void handleApproval(emp.id, "approved")}
                                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
                              >
                                <Check className="h-3.5 w-3.5" />
                                Approve
                              </button>
                              <button
                                type="button"
                                onClick={() => void handleApproval(emp.id, "rejected")}
                                className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                              >
                                <X className="h-3.5 w-3.5" />
                                Reject
                              </button>
                            </>
                          )}
                          {emp.approval_status === "approved" &&
                            emp.id !== currentUser?.id &&
                            emp.role !== "owner" && (
                              <button
                                type="button"
                                onClick={() => void handleToggleActive(emp)}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                              >
                                <UserX className="h-3.5 w-3.5" />
                                {emp.is_active ? "Deactivate" : "Activate"}
                              </button>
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

      {detail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <p className="font-mono text-xs font-semibold text-emerald-700">
                  {detail.employee.employee_code || "No Code"}
                </p>
                <h3 className="text-lg font-bold text-slate-900">{detail.employee.full_name}</h3>
              </div>
              <button
                type="button"
                onClick={() => setDetail(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              {Object.entries(detail.metrics).map(([k, v]) => (
                <div key={k} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                  <p className="text-xs capitalize text-slate-500">{k.replace(/_/g, " ")}</p>
                  <p className="mt-1 text-xl font-bold text-slate-900">{v}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
