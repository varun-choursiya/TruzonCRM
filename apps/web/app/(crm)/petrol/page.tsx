"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Download, DollarSign, Plus, X } from "lucide-react";
import type { PetrolRateConfig, PetrolReimbursement } from "@truzon/shared-types";
import { apiDownloadBlob, apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function PetrolPage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isAdmin = user?.role === "owner" || user?.role === "admin";

  const [claims, setClaims] = useState<PetrolReimbursement[]>([]);
  const [rates, setRates] = useState<PetrolRateConfig[]>([]);
  const [loading, setLoading] = useState(true);

  const [rateForm, setRateForm] = useState({
    rate_per_km: "",
    effective_from: `${new Date().getFullYear()}-01-01`,
    policy_notes: "",
    requires_travel_approval: true,
  });

  const [payingClaim, setPayingClaim] = useState<PetrolReimbursement | null>(null);
  const [paymentRef, setPaymentRef] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [cRes, rRes] = await Promise.all([
        apiRequest<PetrolReimbursement[]>("/petrol/reimbursements"),
        apiRequest<PetrolRateConfig[]>("/petrol/rates"),
      ]);
      setClaims(cRes);
      setRates(rRes);
    } catch (err) {
      toast({
        title: "Failed to load petrol data",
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

  const handleSaveRate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/petrol/rates", {
        method: "POST",
        body: JSON.stringify({
          rate_per_km: Number(rateForm.rate_per_km),
          effective_from: rateForm.effective_from,
          policy_notes: rateForm.policy_notes || null,
          requires_travel_approval: rateForm.requires_travel_approval,
        }),
      });
      toast({
        title: "Petrol rate saved",
        description: "Historical claims retain their original rate snapshot.",
        variant: "success",
      });
      setRateForm({
        rate_per_km: "",
        effective_from: `${new Date().getFullYear()}-01-01`,
        policy_notes: "",
        requires_travel_approval: true,
      });
      void loadData();
    } catch (err) {
      toast({
        title: "Failed to save rate",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleApproveClaim = async (id: string, decision: "approved" | "rejected") => {
    try {
      await apiRequest(`/petrol/reimbursements/${id}/approval`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      toast({ title: `Claim ${decision}`, variant: "success" });
      void loadData();
    } catch (err) {
      toast({
        title: "Action failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleMarkPaid = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payingClaim) return;
    try {
      await apiRequest(`/petrol/reimbursements/${payingClaim.id}/pay`, {
        method: "POST",
        body: JSON.stringify({ payment_reference: paymentRef || null }),
      });
      toast({ title: "Claim marked as paid", variant: "success" });
      setPayingClaim(null);
      setPaymentRef("");
      void loadData();
    } catch (err) {
      toast({
        title: "Payment update failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleGenerateMissing = async () => {
    try {
      const res = await apiRequest<{ created: number; skipped_no_rate: number }>(
        "/petrol/reimbursements/generate-missing",
        { method: "POST" }
      );
      toast({
        title: `Generated ${res.created} petrol claim(s)`,
        description:
          res.skipped_no_rate > 0
            ? `${res.skipped_no_rate} log(s) skipped because no rate is effective on their travel date.`
            : undefined,
        variant: res.created > 0 ? "success" : "info",
      });
      void loadData();
    } catch (err) {
      toast({
        title: "Failed to generate claims",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleExportXlsx = async () => {
    try {
      const blob = await apiDownloadBlob("/petrol/export.xlsx");
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "truzon_petrol_reimbursements.xlsx";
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

  const activeRate = rates[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Petrol Reimbursement</h2>
          <p className="text-sm text-slate-500">
            How it works: 1) Configure ₹/KM rate below → 2) Assign &amp; Approve Travel logs → 3) Claims calculate automatically (Approved KM × Rate) → 4) Approve &amp; Mark Paid
          </p>
        </div>
        {isAdmin && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => void handleGenerateMissing()}
              className="inline-flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
            >
              Calculate Approved Travel Claims
            </button>
            <button
              type="button"
              onClick={handleExportXlsx}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-4 w-4" />
              Export Excel (.xlsx)
            </button>
          </div>
        )}
      </div>

      {/* Rate Configuration */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-bold text-slate-900">Current Petrol Rate Policy</h3>
          {activeRate ? (
            <div className="mt-3 space-y-2">
              <p className="text-3xl font-bold text-emerald-700">₹{activeRate.rate_per_km} / km</p>
              <p className="text-xs text-slate-500">Effective from {activeRate.effective_from}</p>
              {activeRate.policy_notes && (
                <p className="rounded-lg bg-slate-50 p-2 text-xs text-slate-600">
                  {activeRate.policy_notes}
                </p>
              )}
            </div>
          ) : (
            <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
              No petrol rate configured yet. Configure a rate per KM before approving travel payouts.
            </p>
          )}
        </div>

        {isAdmin && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 lg:col-span-2">
            <h3 className="mb-3 text-sm font-bold text-slate-900">Configure New Rate per KM</h3>
            <form onSubmit={handleSaveRate} className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600">Rate (₹ / KM)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.1"
                  required
                  value={rateForm.rate_per_km}
                  onChange={(e) => setRateForm({ ...rateForm, rate_per_km: e.target.value })}
                  placeholder="e.g. 5.50"
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Effective Date</label>
                <input
                  type="date"
                  required
                  value={rateForm.effective_from}
                  onChange={(e) => setRateForm({ ...rateForm, effective_from: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600">Policy Notes</label>
                <input
                  value={rateForm.policy_notes}
                  onChange={(e) => setRateForm({ ...rateForm, policy_notes: e.target.value })}
                  placeholder="Two-wheeler allowance"
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex items-center justify-between sm:col-span-3">
                <label className="flex items-center gap-2 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={rateForm.requires_travel_approval}
                    onChange={(e) =>
                      setRateForm({ ...rateForm, requires_travel_approval: e.target.checked })
                    }
                  />
                  Require travel approval before reimbursement
                </label>
                <button
                  type="submit"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Save Rate
                </button>
              </div>
            </form>
          </div>
        )}
      </div>

      {/* Claims Table */}
      {loading ? (
        <SkeletonTable />
      ) : claims.length === 0 ? (
        <EmptyState
          title="No petrol reimbursement claims"
          description="Approving an employee's travel log with a configured petrol rate generates a claim automatically."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">Distance</th>
                  <th className="px-4 py-3">Snapshot Rate</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Approval</th>
                  <th className="px-4 py-3">Payment</th>
                  {isAdmin && <th className="px-4 py-3 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {claims.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-medium">{c.claim_date}</td>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {c.employee_name || c.employee_id}
                    </td>
                    <td className="px-4 py-3 text-xs">{c.approved_distance_km} km</td>
                    <td className="px-4 py-3 text-xs">₹{c.rate_per_km_snapshot}/km</td>
                    <td className="px-4 py-3 font-bold text-slate-900">₹{c.amount}</td>
                    <td className="px-4 py-3">
                      <StatusBadge value={c.approval_status} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={c.payment_status} />
                      {c.payment_reference && (
                        <p className="mt-0.5 text-[10px] text-slate-500">{c.payment_reference}</p>
                      )}
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          {c.approval_status === "pending" && (
                            <>
                              <button
                                type="button"
                                onClick={() => void handleApproveClaim(c.id, "approved")}
                                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
                              >
                                <Check className="h-3 w-3" />
                                Approve
                              </button>
                              <button
                                type="button"
                                onClick={() => void handleApproveClaim(c.id, "rejected")}
                                className="rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700"
                              >
                                Reject
                              </button>
                            </>
                          )}
                          {c.approval_status === "approved" && c.payment_status === "unpaid" && (
                            <button
                              type="button"
                              onClick={() => setPayingClaim(c)}
                              className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                            >
                              <DollarSign className="h-3.5 w-3.5" />
                              Mark Paid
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

      {payingClaim && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">Record Petrol Payout</h3>
              <button
                type="button"
                onClick={() => setPayingClaim(null)}
                className="rounded-lg p-1 text-slate-400"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <p className="mb-4 text-sm text-slate-600">
              Mark ₹{payingClaim.amount} for {payingClaim.employee_name} as paid.
            </p>
            <form onSubmit={handleMarkPaid} className="space-y-3">
              <input
                placeholder="Payment Reference / UTR (optional)"
                value={paymentRef}
                onChange={(e) => setPaymentRef(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setPayingClaim(null)}
                  className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  Confirm Payment
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
