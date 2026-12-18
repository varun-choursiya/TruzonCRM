"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";
import { apiDownloadBlob, apiRequest, ApiError } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { SkeletonTable } from "@/components/ui/Skeleton";

interface EmployeeReportRow {
  employee_id: string | null;
  employee_name: string;
  leads_assigned: number;
  leads_converted: number;
  total_kw: number;
  attendance_days: number;
  travel_km: number;
  petrol_amount: number;
  completed_works: number;
}

interface ReportsOverview {
  employee_reports: EmployeeReportRow[];
  totals: {
    leads: number;
    converted_leads: number;
    total_kw: number;
    attendance_records: number;
    travel_km: number;
    petrol_total_amount: number;
    completed_works: number;
  };
}

export default function ReportsPage() {
  const { toast } = useToast();
  const [data, setData] = useState<ReportsOverview | null>(null);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [loading, setLoading] = useState(true);

  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      const res = await apiRequest<ReportsOverview>(`/reports/overview?${params.toString()}`);
      setData(res);
    } catch (err) {
      toast({
        title: "Failed to load reports",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate, toast]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  const exportPetrol = async () => {
    const blob = await apiDownloadBlob("/petrol/export.xlsx");
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "truzon_petrol_reimbursements.xlsx";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Operational Reports</h2>
          <p className="text-sm text-slate-500">
            Employee-wise sales, attendance, travel distance, petrol claims & completed work
          </p>
        </div>
        <button
          type="button"
          onClick={() => void exportPetrol()}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-4 w-4" />
          Export Petrol Report (.xlsx)
        </button>
      </div>

      <div className="flex flex-wrap items-end gap-3 rounded-2xl border border-slate-200 bg-white p-4">
        <div>
          <label className="block text-xs font-semibold text-slate-600">Start Date</label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="mt-1 rounded-xl border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600">End Date</label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="mt-1 rounded-xl border border-slate-300 px-3 py-1.5 text-sm"
          />
        </div>
      </div>

      {loading || !data ? (
        <SkeletonTable />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Total Leads / kW</p>
              <p className="mt-1 text-xl font-bold text-slate-900">
                {data.totals.leads} ({data.totals.total_kw.toFixed(1)} kW)
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Attendance Logs</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{data.totals.attendance_records}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Total Travel KM</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{data.totals.travel_km} km</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4">
              <p className="text-xs text-slate-500">Petrol Claims Total</p>
              <p className="mt-1 text-xl font-bold text-emerald-700">
                ₹{data.totals.petrol_total_amount.toFixed(2)}
              </p>
            </div>
          </div>

          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Employee</th>
                    <th className="px-4 py-3">Leads</th>
                    <th className="px-4 py-3">Converted</th>
                    <th className="px-4 py-3">Solar kW</th>
                    <th className="px-4 py-3">Attendance</th>
                    <th className="px-4 py-3">Travel KM</th>
                    <th className="px-4 py-3">Petrol (₹)</th>
                    <th className="px-4 py-3">Completed Work</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.employee_reports.map((row, idx) => (
                    <tr key={row.employee_id || `unassigned-${idx}`}>
                      <td className="px-4 py-3 font-semibold text-slate-900">{row.employee_name}</td>
                      <td className="px-4 py-3">{row.leads_assigned}</td>
                      <td className="px-4 py-3">{row.leads_converted}</td>
                      <td className="px-4 py-3">{row.total_kw.toFixed(1)} kW</td>
                      <td className="px-4 py-3">{row.attendance_days}</td>
                      <td className="px-4 py-3">{row.travel_km} km</td>
                      <td className="px-4 py-3 font-semibold text-emerald-700">
                        ₹{row.petrol_amount.toFixed(2)}
                      </td>
                      <td className="px-4 py-3">{row.completed_works}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
