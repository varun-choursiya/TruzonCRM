"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Briefcase,
  Camera,
  Car,
  CheckCircle2,
  Clock,
  Fuel,
  PhoneCall,
  UserCheck,
  Users,
} from "lucide-react";
import type { DashboardSummary } from "@truzon/shared-types";
import { apiRequest, ApiError } from "@/lib/api";
import { SkeletonCard } from "@/components/ui/Skeleton";

export default function DashboardPage() {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<DashboardSummary>("/dashboard/summary");
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load dashboard metrics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-rose-900">
        <p className="font-semibold">Unable to load dashboard</p>
        <p className="mt-1 text-sm">{error}</p>
        <button
          type="button"
          onClick={() => void loadSummary()}
          className="mt-4 rounded-xl bg-rose-700 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-800"
        >
          Retry
        </button>
      </div>
    );
  }

  const workflowStages = [
    {
      label: "1. Leads (New Inquiries)",
      count: data.total_leads,
      color: "#0ea5e9",
      href: "/leads",
    },
    {
      label: "2. Follow-ups (Call / Meeting Scheduled)",
      count: data.active_follow_ups,
      color: "#f59e0b",
      href: "/follow-ups",
    },
    {
      label: "3. Customers (Quotation / Visit)",
      count: data.total_customers,
      color: "#6366f1",
      href: "/customers",
    },
    {
      label: "4. Progress / Installed (Completed Work)",
      count: data.completed_work_total,
      color: "#059669",
      href: "/completed-work",
    },
  ];
  const maxWorkflowCount = Math.max(1, ...workflowStages.map((s) => s.count));

  const totalClaimsAmount =
    Number(data.petrol_reimbursement_pending_amount) +
    Number(data.petrol_reimbursement_approved_unpaid_amount) +
    Number(data.petrol_reimbursement_paid_amount);
  const estTravelPetrol = Number(data.estimated_travel_petrol_amount || 0);

  const kpis = [
    {
      label: "Total Leads",
      value: data.total_leads,
      sub: "Active solar inquiries",
      icon: Briefcase,
      href: "/leads",
      accent: "bg-emerald-50 text-emerald-700",
    },
    {
      label: "Total Customers",
      value: data.total_customers,
      sub: "Converted accounts",
      icon: UserCheck,
      href: "/customers",
      accent: "bg-sky-50 text-sky-700",
    },
    {
      label: "Active Employees",
      value: data.total_employees,
      sub: `${data.pending_approvals} pending approvals`,
      icon: Users,
      href: "/employees",
      accent: "bg-indigo-50 text-indigo-700",
    },
    {
      label: "Today's Attendance",
      value: data.todays_attendance,
      sub: `${data.absent_employees} absent / not checked in`,
      icon: Camera,
      href: "/attendance",
      accent: "bg-teal-50 text-teal-700",
    },
    {
      label: "Active Follow-ups",
      value: data.active_follow_ups,
      sub: `${data.overdue_follow_ups} overdue`,
      icon: PhoneCall,
      href: "/follow-ups",
      accent: data.overdue_follow_ups > 0 ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-700",
    },
    {
      label: "Completed Work",
      value: data.completed_work_total,
      sub: `${data.completed_installations} confirmed installations`,
      icon: CheckCircle2,
      href: "/completed-work",
      accent: "bg-emerald-50 text-emerald-700",
    },
    {
      label: "Monthly Travel",
      value: `${data.total_travel_km_month} km`,
      sub: `${data.pending_travel_approvals} pending approvals`,
      icon: Car,
      href: "/travel",
      accent: "bg-slate-100 text-slate-800",
    },
    {
      label: "Petrol Reimbursements",
      value:
        totalClaimsAmount > 0
          ? `₹${totalClaimsAmount.toLocaleString("en-IN")}`
          : estTravelPetrol > 0
          ? `Est. ₹${estTravelPetrol.toLocaleString("en-IN")}`
          : "₹0",
      sub:
        totalClaimsAmount > 0
          ? `Pending: ₹${Number(data.petrol_reimbursement_pending_amount).toLocaleString("en-IN")} • Approved: ₹${Number(data.petrol_reimbursement_approved_unpaid_amount).toLocaleString("en-IN")} • Paid: ₹${Number(data.petrol_reimbursement_paid_amount).toLocaleString("en-IN")}`
          : data.configured_petrol_rate_per_km
          ? `Rate: ₹${data.configured_petrol_rate_per_km}/km • Approve travel logs to generate claims`
          : "Configure ₹/km rate in Petrol settings",
      icon: Fuel,
      href: "/petrol",
      accent: "bg-amber-50 text-amber-700",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">
            {data.scoped_to_user ? "My Workspace Overview" : "Operations Overview"}
          </h2>
          <p className="text-sm text-slate-500">
            {data.scoped_to_user
              ? "Showing only records created by, imported by, or assigned to you"
              : "Live organization-wide metrics across Truzon Solar sales, attendance, travel & installations"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {data.pending_approvals > 0 && (
            <Link
              href="/employees"
              className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100"
            >
              <Clock className="h-4 w-4" />
              {data.pending_approvals} Pending Employee Approval(s)
            </Link>
          )}
          {data.configured_petrol_rate_per_km === null && (
            <Link
              href="/petrol"
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100"
            >
              <AlertTriangle className="h-4 w-4" />
              Configure Petrol Rate
            </Link>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <Link
              key={kpi.label}
              href={kpi.href}
              className="group rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-emerald-300 hover:shadow-sm"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {kpi.label}
                </span>
                <div className={`rounded-xl p-2 ${kpi.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-2xl font-bold text-slate-900">{kpi.value}</p>
              <p className="mt-1 text-xs text-slate-500">{kpi.sub}</p>
            </Link>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Sales Workflow Funnel */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">Solar Sales Workflow</h3>
              <p className="text-xs text-slate-500">
                Leads → Follow-ups → Customers (Quotation/Visit) → Progress / Installed
              </p>
            </div>
            <Link href="/leads" className="text-xs font-semibold text-emerald-700 hover:underline">
              Manage Leads
            </Link>
          </div>
          <div className="space-y-4">
            {workflowStages.map((stage) => {
              const pct = Math.round((stage.count / maxWorkflowCount) * 100);
              return (
                <Link key={stage.label} href={stage.href} className="block space-y-1 group">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-slate-800 group-hover:text-emerald-700">
                      {stage.label}
                    </span>
                    <span className="font-semibold text-slate-700">{stage.count} record(s)</span>
                  </div>
                  <div className="h-3 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{
                        width: `${Math.max(pct, stage.count > 0 ? 4 : 0)}%`,
                        backgroundColor: stage.color,
                      }}
                    />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>

        {/* Monthly Sales Overview */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">Monthly Sales Overview</h3>
              <p className="text-xs text-slate-500">Leads vs Conversions & kW</p>
            </div>
            <Link href="/leads" className="text-xs font-semibold text-emerald-700 hover:underline">
              View Leads
            </Link>
          </div>
          {data.monthly_sales.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              No monthly lead activity recorded yet.
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {data.monthly_sales.map((m) => (
                <div key={m.month} className="flex items-center justify-between py-2.5 text-sm">
                  <div>
                    <p className="font-semibold text-slate-900">{m.month}</p>
                    <p className="text-xs text-slate-500">
                      {m.leads_count} leads • {m.converted_count} converted
                    </p>
                  </div>
                  <span className="rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
                    {Number(m.total_kw).toFixed(1)} kW
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {!data.scoped_to_user && data.owner_breakdown && data.owner_breakdown.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <div className="mb-4">
            <h3 className="text-base font-semibold text-slate-900">
              Data Ownership by Team Member
            </h3>
            <p className="text-xs text-slate-500">
              Owner/Admin view showing which leads, customers, follow-ups, travel, and work belong to each user
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">User</th>
                  <th className="px-4 py-2.5">Role</th>
                  <th className="px-4 py-2.5">Leads</th>
                  <th className="px-4 py-2.5">Customers</th>
                  <th className="px-4 py-2.5">Follow-ups</th>
                  <th className="px-4 py-2.5">Travel KM</th>
                  <th className="px-4 py-2.5">Completed Work</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.owner_breakdown.map((row, idx) => (
                  <tr key={row.user_id || idx} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 font-semibold text-slate-900">{row.user_name}</td>
                    <td className="px-4 py-2.5 text-xs uppercase text-emerald-700">{row.role}</td>
                    <td className="px-4 py-2.5">{row.leads_count}</td>
                    <td className="px-4 py-2.5">{row.customers_count}</td>
                    <td className="px-4 py-2.5">{row.follow_ups_count}</td>
                    <td className="px-4 py-2.5">{row.travel_km} km</td>
                    <td className="px-4 py-2.5">{row.completed_work_count}</td>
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
