"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Camera, CheckCircle2, Eye, MapPin, ShieldCheck, X } from "lucide-react";
import type { AttendanceRecord } from "@truzon/shared-types";
import { apiDownloadBlob, apiRequest, ApiError } from "@/lib/api";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { EmptyState, SkeletonTable } from "@/components/ui/Skeleton";

export default function AttendancePage() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isAdmin = user?.role === "owner" || user?.role === "admin";

  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [loading, setLoading] = useState(true);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [selfieBlob, setSelfieBlob] = useState<Blob | null>(null);
  const [selfiePreviewUrl, setSelfiePreviewUrl] = useState<string | null>(null);
  const [coords, setCoords] = useState<{
    lat: number;
    lon: number;
    accuracy: number;
  } | null>(null);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [viewingSelfie, setViewingSelfie] = useState<{ url: string; name: string } | null>(null);

  const loadRecords = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiRequest<AttendanceRecord[]>("/attendance");
      setRecords(res);
    } catch (err) {
      toast({
        title: "Failed to load attendance",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadRecords();
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
      }
    };
  }, [loadRecords]);

  const startCameraAndLocation = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      setCameraActive(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      }, 50);

      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setCoords({
            lat: pos.coords.latitude,
            lon: pos.coords.longitude,
            accuracy: pos.coords.accuracy,
          });
        },
        (geoErr) => {
          toast({
            title: "Location permission needed",
            description: geoErr.message,
            variant: "error",
          });
        },
        { enableHighAccuracy: true, timeout: 15000 }
      );
    } catch (err) {
      toast({
        title: "Camera access denied or unavailable",
        description: err instanceof Error ? err.message : "Allow camera access to check in.",
        variant: "error",
      });
    }
  };

  const captureSelfie = () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        setSelfieBlob(blob);
        setSelfiePreviewUrl(URL.createObjectURL(blob));
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        setCameraActive(false);
      },
      "image/jpeg",
      0.85
    );
  };

  const handleCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selfieBlob || !coords) {
      toast({
        title: "Selfie and GPS required",
        description: "Capture your live selfie and allow GPS location before checking in.",
        variant: "error",
      });
      return;
    }

    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("selfie", selfieBlob, "checkin.jpg");
      fd.append("latitude", String(coords.lat));
      fd.append("longitude", String(coords.lon));
      fd.append("gps_accuracy_meters", String(coords.accuracy));
      if (notes.trim()) fd.append("notes", notes.trim());

      await apiRequest<AttendanceRecord>("/attendance/check-in", {
        method: "POST",
        body: fd,
      });
      toast({ title: "Daily attendance recorded", variant: "success" });
      setSelfieBlob(null);
      setSelfiePreviewUrl(null);
      setNotes("");
      void loadRecords();
    } catch (err) {
      toast({
        title: "Check-in failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerify = async (recordId: string, verification_status: "verified" | "flagged" | "rejected") => {
    try {
      await apiRequest(`/attendance/${recordId}/verify`, {
        method: "POST",
        body: JSON.stringify({ verification_status }),
      });
      toast({ title: `Attendance marked ${verification_status}`, variant: "success" });
      void loadRecords();
    } catch (err) {
      toast({
        title: "Verification failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const openSelfieViewer = async (rec: AttendanceRecord) => {
    try {
      const blob = await apiDownloadBlob(rec.selfie_url);
      const url = URL.createObjectURL(blob);
      setViewingSelfie({ url, name: rec.employee_name || "Selfie" });
    } catch (err) {
      toast({
        title: "Could not load selfie",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Daily Attendance (Selfie + GPS)</h2>
        <p className="text-sm text-slate-500">
          Live camera capture and device coordinates with server-generated UTC check-in timestamps.
        </p>
      </div>

      {/* Check-In Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="space-y-3">
            <h3 className="text-base font-semibold text-slate-900">Live Check-In</h3>
            <p className="text-xs text-slate-500">
              Note: GPS accuracy and selfies assist administrative verification and do not alone
              guarantee physical presence. Low-accuracy coordinates (&gt;150m) are flagged for review.
            </p>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={startCameraAndLocation}
                className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <Camera className="h-4 w-4" />
                Enable Camera & GPS
              </button>
              {cameraActive && (
                <button
                  type="button"
                  onClick={captureSelfie}
                  className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Capture Live Selfie
                </button>
              )}
            </div>

            {coords && (
              <div className="inline-flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                <MapPin className="h-4 w-4" />
                <span>
                  Lat {coords.lat.toFixed(5)}, Lon {coords.lon.toFixed(5)} (Accuracy: ±
                  {Math.round(coords.accuracy)}m)
                </span>
              </div>
            )}

            <form onSubmit={handleCheckIn} className="space-y-3 pt-2">
              <input
                type="text"
                placeholder="Optional field note (e.g., Indore site visit)"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                disabled={submitting || !selfieBlob || !coords}
                className="rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {submitting ? "Submitting Check-In..." : "Submit Daily Check-In"}
              </button>
            </form>
          </div>

          <div className="flex items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-4 min-h-[240px]">
            {cameraActive ? (
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className="max-h-64 rounded-xl object-cover"
              />
            ) : selfiePreviewUrl ? (
              <img
                src={selfiePreviewUrl}
                alt="Captured selfie preview"
                className="max-h-64 rounded-xl object-cover"
              />
            ) : (
              <div className="text-center text-xs text-slate-500">
                <Camera className="mx-auto mb-2 h-8 w-8 text-slate-400" />
                Click &quot;Enable Camera &amp; GPS&quot; to capture a live check-in photo
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Attendance History */}
      {loading ? (
        <SkeletonTable />
      ) : records.length === 0 ? (
        <EmptyState
          title="No attendance records yet"
          description="Submitted daily check-ins with selfie and GPS coordinates will appear here."
        />
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Date & Time</th>
                  <th className="px-4 py-3">Employee</th>
                  <th className="px-4 py-3">GPS & Accuracy</th>
                  <th className="px-4 py-3">Verification</th>
                  <th className="px-4 py-3">Selfie</th>
                  {isAdmin && <th className="px-4 py-3 text-right">Admin Review</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.map((rec) => (
                  <tr key={rec.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 text-xs">
                      <p className="font-semibold text-slate-900">{rec.attendance_date}</p>
                      <p className="text-slate-500">
                        {new Date(rec.check_in_at).toLocaleTimeString()}
                      </p>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {rec.employee_name || rec.employee_id}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <p>
                        {Number(rec.latitude).toFixed(5)}, {Number(rec.longitude).toFixed(5)}
                      </p>
                      <p className="text-slate-500">±{Number(rec.gps_accuracy_meters)}m</p>
                      {rec.suspicious_flags && rec.suspicious_flags.length > 0 && (
                        <span className="mt-1 inline-flex items-center gap-1 rounded bg-orange-50 px-1.5 py-0.5 text-[10px] font-semibold text-orange-700">
                          <AlertTriangle className="h-3 w-3" />
                          {rec.suspicious_flags.join(", ")}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={rec.verification_status} />
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => void openSelfieViewer(rec)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        View
                      </button>
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          <button
                            type="button"
                            onClick={() => void handleVerify(rec.id, "verified")}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                          >
                            <ShieldCheck className="h-3.5 w-3.5" />
                            Verify
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleVerify(rec.id, "rejected")}
                            className="rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            Reject
                          </button>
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

      {viewingSelfie && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/70 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-4 shadow-2xl">
            <div className="mb-3 flex items-center justify-between">
              <h4 className="font-semibold text-slate-900">{viewingSelfie.name} — Check-in Selfie</h4>
              <button
                type="button"
                onClick={() => {
                  URL.revokeObjectURL(viewingSelfie.url);
                  setViewingSelfie(null);
                }}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <img src={viewingSelfie.url} alt="Attendance selfie" className="w-full rounded-xl" />
          </div>
        </div>
      )}
    </div>
  );
}
