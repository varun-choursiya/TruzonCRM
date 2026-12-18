import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import DashboardPage from "@/app/(crm)/dashboard/page";
import { ToastProvider } from "@/components/ui/ToastProvider";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) =>
    React.createElement("a", { href, ...props }, children),
}));

describe("Dashboard page", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders real database dashboard metrics without hardcoded placeholders", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          total_leads: 47,
          total_customers: 12,
          total_employees: 6,
          pending_approvals: 2,
          todays_attendance: 5,
          absent_employees: 1,
          active_follow_ups: 19,
          overdue_follow_ups: 3,
          completed_installations: 4,
          completed_work_total: 6,
          leads_by_stage: [
            { stage_id: "s1", stage_name: "Quotation", color: "#f59e0b", count: 14, total_kw: 72 },
          ],
          monthly_sales: [
            { month: "2026-12", leads_count: 47, converted_count: 12, total_kw: 185 },
          ],
          total_travel_km_month: 412,
          pending_travel_approvals: 3,
          petrol_reimbursement_pending_amount: "1200.00",
          petrol_reimbursement_approved_unpaid_amount: "850.00",
          petrol_reimbursement_paid_amount: "2400.00",
          configured_petrol_rate_per_km: "5.50",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(
      React.createElement(ToastProvider, null, React.createElement(DashboardPage))
    );

    await waitFor(() => {
      expect(screen.getByText("47")).toBeInTheDocument();
      expect(screen.getByText("12")).toBeInTheDocument();
      expect(screen.getByText("412 km")).toBeInTheDocument();
      expect(screen.getByText(/47 record\(s\)/i)).toBeInTheDocument();
    });

    fetchMock.mockRestore();
  });
});
