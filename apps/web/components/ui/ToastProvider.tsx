"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

type ToastVariant = "success" | "error" | "info";

interface ToastItem {
  id: number;
  title: string;
  description?: string;
  variant: ToastVariant;
}

interface ToastContextValue {
  toast: (opts: { title: string; description?: string; variant?: ToastVariant }) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const toast = useCallback(
    ({
      title,
      description,
      variant = "info",
    }: {
      title: string;
      description?: string;
      variant?: ToastVariant;
    }) => {
      const id = Date.now() + Math.floor(Math.random() * 1000);
      setItems((prev) => [...prev, { id, title, description, variant }]);
      setTimeout(() => {
        setItems((prev) => prev.filter((item) => item.id !== id));
      }, 4500);
    },
    []
  );

  const dismiss = (id: number) => setItems((prev) => prev.filter((item) => item.id !== id));

  return (
    <ToastContext.Provider value={{ toast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0">
        {items.map((item) => {
          const styles =
            item.variant === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : item.variant === "error"
              ? "border-rose-200 bg-rose-50 text-rose-950"
              : "border-slate-200 bg-white text-slate-900";
          const Icon =
            item.variant === "success"
              ? CheckCircle2
              : item.variant === "error"
              ? AlertCircle
              : Info;
          const iconColor =
            item.variant === "success"
              ? "text-emerald-600"
              : item.variant === "error"
              ? "text-rose-600"
              : "text-sky-600";

          return (
            <div
              key={item.id}
              className={`flex items-start gap-3 rounded-xl border p-3.5 shadow-lg ${styles}`}
              role="status"
            >
              <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${iconColor}`} />
              <div className="flex-1 text-sm">
                <p className="font-semibold">{item.title}</p>
                {item.description && <p className="mt-0.5 text-xs opacity-80">{item.description}</p>}
              </div>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                className="rounded p-0.5 opacity-60 hover:opacity-100"
                aria-label="Close notification"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}
