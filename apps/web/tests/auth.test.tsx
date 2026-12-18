import React from "react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import LoginPage from "@/app/(auth)/login/page";
import SignupPage from "@/app/(auth)/signup/page";
import { ToastProvider } from "@/components/ui/ToastProvider";

const mockPush = vi.fn();
const mockReplace = vi.fn();
const mockLogin = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: mockReplace }),
}));

vi.mock("@/hooks/useAuth", () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    login: mockLogin,
    logout: vi.fn(),
    refreshUser: vi.fn(),
  }),
}));

describe("Authentication pages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders Truzon Solar CRM login form and submits credentials", async () => {
    mockLogin.mockResolvedValueOnce({ id: "1", role: "owner" });
    render(
      React.createElement(ToastProvider, null, React.createElement(LoginPage))
    );

    fireEvent.change(screen.getByLabelText(/work email/i), {
      target: { value: "owner@truzonsolar.com" },
    });
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: "ChangeMe@12345" },
    });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("owner@truzonsolar.com", "ChangeMe@12345");
      expect(mockReplace).toHaveBeenCalledWith("/dashboard");
    });
  });

  it("renders public employee registration form with pending approval notice", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(JSON.stringify({ id: "u1", approval_status: "pending" }), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      })
    );

    render(
      React.createElement(ToastProvider, null, React.createElement(SignupPage))
    );

    expect(
      screen.getByText(/accounts require truzon solar administrator approval/i)
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/full name/i), {
      target: { value: "Aarav Patel" },
    });
    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: "aarav@truzonsolar.com" },
    });
    fireEvent.change(screen.getByLabelText(/phone number/i), {
      target: { value: "9876543210" },
    });
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: "Secret@123" },
    });
    fireEvent.click(screen.getByRole("button", { name: /submit registration/i }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalled();
      expect(mockPush).toHaveBeenCalledWith("/pending-approval");
    });
    fetchMock.mockRestore();
  });
});
