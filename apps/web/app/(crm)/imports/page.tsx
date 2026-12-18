"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Download, FileSpreadsheet, Upload } from "lucide-react";
import { apiDownloadBlob, apiRequest, ApiError } from "@/lib/api";
import { useToast } from "@/components/ui/ToastProvider";
import { StatusBadge } from "@/components/ui/StatusBadge";

interface WorksheetSummary {
  name: string;
  row_count: number;
  suggested_module: string;
  detected_header_row: number;
  detected_headers: string[];
}

interface SheetPreview {
  batch_id: string;
  worksheet_name: string;
  header_row_index: number;
  headers: string[];
  suggested_module: string;
  suggested_mapping: Record<string, string>;
  available_crm_fields: string[];
  sample_rows: Array<Record<string, unknown>>;
  total_data_rows: number;
}

interface ValidationResult {
  batch_id: string;
  worksheet_name: string;
  target_module: string;
  total_rows: number;
  valid_rows: number;
  duplicate_rows: number;
  error_rows: number;
  review_required_rows: number;
  rows: Array<{
    row_number: number;
    status: string;
    error_message?: string | null;
    raw_data: Record<string, unknown>;
    mapped_data?: Record<string, unknown> | null;
  }>;
}

interface ImportBatch {
  id: string;
  uploaded_by?: string | null;
  uploaded_by_name?: string | null;
  filename: string;
  worksheet_name?: string | null;
  target_module?: string | null;
  status: string;
  total_rows: number;
  imported_rows: number;
  duplicate_rows: number;
  error_rows: number;
  review_required_rows: number;
  created_at: string;
}

export default function ImportsPage() {
  const { toast } = useToast();

  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [uploading, setUploading] = useState(false);

  const [batchId, setBatchId] = useState<string | null>(null);
  const [filename, setFilename] = useState<string>("");
  const [worksheets, setWorksheets] = useState<WorksheetSummary[]>([]);

  const [selectedSheet, setSelectedSheet] = useState<string>("");
  const [targetModule, setTargetModule] = useState<string>("follow_up");
  const [headerRow, setHeaderRow] = useState<number>(1);
  const [preview, setPreview] = useState<SheetPreview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});

  const [validation, setValidation] = useState<ValidationResult | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [autoLinkLeadAndFollowup, setAutoLinkLeadAndFollowup] = useState(true);
  const [skipDuplicates, setSkipDuplicates] = useState(true);
  const [defaultWorkType, setDefaultWorkType] = useState("installation");

  const loadBatches = useCallback(async () => {
    try {
      const res = await apiRequest<ImportBatch[]>("/imports/batches");
      setBatches(res);
    } catch {
      // Ignore if employee role
    }
  }, []);

  useEffect(() => {
    void loadBatches();
  }, [loadBatches]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setValidation(null);
    setPreview(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiRequest<{
        batch_id: string;
        filename: string;
        worksheets: WorksheetSummary[];
      }>("/imports/upload", {
        method: "POST",
        body: fd,
      });
      setBatchId(res.batch_id);
      setFilename(res.filename);
      setWorksheets(res.worksheets);
      if (res.worksheets.length > 0) {
        const first = res.worksheets[0];
        void loadPreview(res.batch_id, first.name, first.suggested_module, first.detected_header_row);
      }
      toast({ title: "Workbook uploaded", description: `${res.worksheets.length} worksheets detected`, variant: "success" });
    } catch (err) {
      toast({
        title: "Upload failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setUploading(false);
    }
  };

  const loadPreview = async (
    bId: string,
    sheetName: string,
    mod?: string,
    hdrRow?: number
  ) => {
    setSelectedSheet(sheetName);
    setValidation(null);
    try {
      const params = new URLSearchParams({ worksheet_name: sheetName });
      if (mod) params.set("target_module", mod);
      if (hdrRow) params.set("header_row_index", String(hdrRow));
      const res = await apiRequest<SheetPreview>(`/imports/${bId}/preview?${params.toString()}`);
      setPreview(res);
      setTargetModule(res.suggested_module);
      setHeaderRow(res.header_row_index);
      setMapping(res.suggested_mapping);
    } catch (err) {
      toast({
        title: "Failed to preview worksheet",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleValidate = async () => {
    if (!batchId || !selectedSheet) return;
    try {
      const res = await apiRequest<ValidationResult>(`/imports/${batchId}/validate`, {
        method: "POST",
        body: JSON.stringify({
          worksheet_name: selectedSheet,
          target_module: targetModule,
          header_row_index: headerRow,
          column_mapping: mapping,
        }),
      });
      setValidation(res);
      toast({ title: "Validation complete", variant: "success" });
    } catch (err) {
      toast({
        title: "Validation failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  const handleConfirm = async () => {
    if (!batchId || !selectedSheet) return;
    setConfirming(true);
    try {
      const res = await apiRequest<ImportBatch>(`/imports/${batchId}/confirm`, {
        method: "POST",
        body: JSON.stringify({
          worksheet_name: selectedSheet,
          target_module: targetModule,
          header_row_index: headerRow,
          column_mapping: mapping,
          skip_duplicates: skipDuplicates,
          import_review_rows: true,
          auto_link_lead_and_followup: autoLinkLeadAndFollowup,
          default_work_type: defaultWorkType,
        }),
      });
      toast({
        title: "Worksheet imported",
        description: `Imported ${res.imported_rows} records (${res.duplicate_rows} duplicates skipped).`,
        variant: "success",
      });
      setValidation(null);
      void loadBatches();
    } catch (err) {
      toast({
        title: "Import failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    } finally {
      setConfirming(false);
    }
  };

  const downloadErrors = async (bId: string) => {
    try {
      const blob = await apiDownloadBlob(`/imports/${bId}/errors.csv`);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `import_report_${bId}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      toast({
        title: "Download failed",
        description: err instanceof ApiError ? err.detail : "Error",
        variant: "error",
      });
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Excel Workbook Import System</h2>
        <p className="text-sm text-slate-500">
          Upload `.xlsx` workbooks, map columns per worksheet, preview validation & duplicates, and
          preserve original notes
        </p>
      </div>

      {/* Step 1: Upload */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
              <FileSpreadsheet className="h-6 w-6" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-900">1. Upload Excel Workbook (.xlsx)</h3>
              <p className="text-xs text-slate-500">
                Supports Follow-up, December Leads, Petrol/Travel, Progress Pipeline, and Done sheets
              </p>
            </div>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700">
            <Upload className="h-4 w-4" />
            {uploading ? "Inspecting..." : "Choose .xlsx File"}
            <input type="file" accept=".xlsx" className="hidden" onChange={handleUpload} />
          </label>
        </div>

        {worksheets.length > 0 && (
          <div className="mt-5 border-t border-slate-100 pt-4">
            <p className="mb-2 text-xs font-semibold text-slate-600">
              Detected Worksheets in <span className="text-slate-900">{filename}</span>:
            </p>
            <div className="flex flex-wrap gap-2">
              {worksheets.map((ws) => (
                <button
                  key={ws.name}
                  type="button"
                  onClick={() =>
                    batchId &&
                    void loadPreview(
                      batchId,
                      ws.name,
                      ws.suggested_module,
                      ws.detected_header_row
                    )
                  }
                  className={`rounded-xl border px-3 py-2 text-left text-xs transition ${
                    selectedSheet === ws.name
                      ? "border-emerald-600 bg-emerald-50 text-emerald-900"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <p className="font-bold">{ws.name}</p>
                  <p className="text-[11px] opacity-75">
                    {ws.row_count} rows • {ws.suggested_module.replace(/_/g, " ")}
                  </p>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Step 2: Column Mapping */}
      {preview && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-slate-900">
                2. Map Columns for &quot;{preview.worksheet_name}&quot; ({preview.total_data_rows} rows)
              </h3>
              <p className="text-xs text-slate-500">
                Header row detected at row #{preview.header_row_index}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={targetModule}
                onChange={(e) =>
                  batchId && void loadPreview(batchId, selectedSheet, e.target.value, headerRow)
                }
                className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold"
              >
                <option value="follow_up">Follow-ups Module</option>
                <option value="leads">Leads Module</option>
                <option value="pipeline_progress">Active Progress / Quotations</option>
                <option value="travel_petrol">Travel & Odometer</option>
                <option value="completed_work">Completed Work</option>
              </select>
              <input
                type="number"
                min={1}
                max={10}
                value={headerRow}
                onChange={(e) => {
                  const r = Number(e.target.value) || 1;
                  setHeaderRow(r);
                  if (batchId) void loadPreview(batchId, selectedSheet, targetModule, r);
                }}
                className="w-20 rounded-xl border border-slate-300 px-2.5 py-1.5 text-xs"
                title="Header Row Index"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {preview.headers.map((header) => (
              <div key={header} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <p className="truncate text-xs font-semibold text-slate-800">{header}</p>
                <select
                  value={mapping[header] || "__ignore__"}
                  onChange={(e) => setMapping({ ...mapping, [header]: e.target.value })}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="__ignore__">-- Ignore Column --</option>
                  {preview.available_crm_fields.map((f) => (
                    <option key={f} value={f}>
                      {f}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={handleValidate}
              className="rounded-xl bg-slate-900 px-5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Validate &amp; Preview Rows
            </button>
          </div>
        </div>
      )}

      {/* Step 3: Validation Preview & Confirm */}
      {validation && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-slate-900">3. Validation Preview</h3>
              <p className="text-xs text-slate-500">
                Total: {validation.total_rows} • Valid: {validation.valid_rows} • Needs Review:{" "}
                {validation.review_required_rows} • Duplicates: {validation.duplicate_rows} • Errors:{" "}
                {validation.error_rows}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-1.5 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={autoLinkLeadAndFollowup}
                  onChange={(e) => setAutoLinkLeadAndFollowup(e.target.checked)}
                />
                Auto-create &amp; link Lead + Follow-up
              </label>
              <label className="flex items-center gap-1.5 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={skipDuplicates}
                  onChange={(e) => setSkipDuplicates(e.target.checked)}
                />
                Skip duplicates
              </label>
              {targetModule === "completed_work" && (
                <select
                  value={defaultWorkType}
                  onChange={(e) => setDefaultWorkType(e.target.value)}
                  className="rounded-lg border border-slate-300 px-2 py-1 text-xs"
                >
                  <option value="installation">Work Type: Installation</option>
                  <option value="unspecified">Work Type: Unspecified</option>
                </select>
              )}
              <button
                type="button"
                onClick={handleConfirm}
                disabled={confirming}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                {confirming ? "Importing..." : "Confirm Import into CRM"}
              </button>
            </div>
          </div>

          <div className="max-h-80 overflow-auto rounded-xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-50 font-semibold text-slate-500">
                <tr>
                  <th className="px-3 py-2">Row</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Mapped Data</th>
                  <th className="px-3 py-2">Notes / Warnings</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {validation.rows.map((r) => (
                  <tr key={r.row_number}>
                    <td className="px-3 py-2 font-mono">{r.row_number}</td>
                    <td className="px-3 py-2">
                      <StatusBadge value={r.status} />
                    </td>
                    <td className="max-w-md truncate px-3 py-2 font-mono text-[11px] text-slate-700">
                      {JSON.stringify(r.mapped_data)}
                    </td>
                    <td className="px-3 py-2 text-slate-600">{r.error_message || "OK"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Batch History */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6">
        <h3 className="mb-3 text-sm font-bold text-slate-900">Import Batch History</h3>
        {batches.length === 0 ? (
          <p className="text-xs text-slate-500">No Excel import batches recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-3 py-2">File & Sheet</th>
                  <th className="px-3 py-2">Uploaded By</th>
                  <th className="px-3 py-2">Module</th>
                  <th className="px-3 py-2">Imported</th>
                  <th className="px-3 py-2">Duplicates</th>
                  <th className="px-3 py-2">Errors</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2 text-right">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batches.map((b) => (
                  <tr key={b.id}>
                    <td className="px-3 py-2 font-semibold text-slate-900">
                      {b.filename} {b.worksheet_name ? `(${b.worksheet_name})` : ""}
                    </td>
                    <td className="px-3 py-2 text-slate-600">{b.uploaded_by_name || "—"}</td>
                    <td className="px-3 py-2 capitalize">{b.target_module?.replace(/_/g, " ") || "—"}</td>
                    <td className="px-3 py-2 font-semibold text-emerald-700">{b.imported_rows}</td>
                    <td className="px-3 py-2">{b.duplicate_rows}</td>
                    <td className="px-3 py-2 text-rose-700">{b.error_rows}</td>
                    <td className="px-3 py-2">
                      <StatusBadge value={b.status} />
                    </td>
                    <td className="px-3 py-2 text-right">
                      <button
                        type="button"
                        onClick={() => void downloadErrors(b.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Errors CSV
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
