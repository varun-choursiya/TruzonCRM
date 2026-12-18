import type { User, AttendanceRecord, TravelLog } from "@truzon/shared-types";

const API_URL = process.env.EXPO_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export async function mobileLogin(email: string, password: string): Promise<{ access_token: string; user: User }> {
  const res = await fetch(`${API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchMobileAttendance(token: string): Promise<AttendanceRecord[]> {
  const res = await fetch(`${API_URL}/attendance`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function fetchMobileTravel(token: string): Promise<TravelLog[]> {
  const res = await fetch(`${API_URL}/travel`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
