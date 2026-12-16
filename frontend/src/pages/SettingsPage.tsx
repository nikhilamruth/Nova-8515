import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { apiRequest } from "../api/client";
import { LoadingSpinner } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatDateTimeIST } from "../utils/format";

const SETTING_LABELS: Record<string, { label: string; help: string; type?: "boolean" | "number" | "text" }> = {
  business_name: {
    label: "Business Name",
    help: "Shown on payment receipts, loan schedules, and closure certificates.",
    type: "text",
  },
  business_tagline: {
    label: "Business Tagline",
    help: "Short subtitle displayed beneath your business name on PDFs.",
    type: "text",
  },
  karnataka_licence_number: {
    label: "Registration / Licence Number",
    help: "Optional business or Karnataka lending registration number shown on receipts.",
    type: "text",
  },
  default_upfront_percent: {
    label: "Default Upfront Deduction (%)",
    help: "Standard percentage deducted upfront when issuing a loan (15% for the 85:15 model).",
    type: "number",
  },
  default_grace_period_days: {
    label: "Grace Period Before Overdue (Days)",
    help: "Number of days after a due date before an unpaid instalment is flagged as overdue.",
    type: "number",
  },
  capital_reserve_ratio_percent: {
    label: "Capital Reserve Ratio (%)",
    help: "Minimum percentage of your total capital kept in reserve and excluded from deployable funds.",
    type: "number",
  },
  require_kyc_before_loan: {
    label: "Require Verified KYC Before Issuing a Loan",
    help: "When enabled, a customer's KYC status must be marked Verified before you can issue them a loan.",
    type: "boolean",
  },
};

function formatFallbackLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function SettingsPage() {
  const { notify } = useToast();
  const [settings, setSettings] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([apiRequest("/settings"), apiRequest("/audit-logs?page_size=30")])
      .then(([s, l]) => {
        setSettings(s || []);
        setLogs(l.items || []);
      })
      .finally(() => setLoading(false));
  }, []);

  const save = async () => {
    try {
      await apiRequest("/settings", {
        method: "PUT",
        body: JSON.stringify({ items: settings.map((s) => ({ setting_key: s.setting_key, setting_value: s.setting_value })) }),
      });
      notify("Business settings saved", "success");
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Business Settings & Activity</h1>
          <p className="text-xs text-slate-500">Manage your business profile, default lending rules, and recent account activity.</p>
        </div>
        <button onClick={save} className="inline-flex items-center gap-1.5 rounded-full bg-gpay-blue hover:bg-gpay-blueDark px-5 py-2.5 text-xs font-semibold text-white">
          <Save className="w-3.5 h-3.5" /> Save Changes
        </button>
      </div>

      <div className="rounded-3xl bg-white border border-gpay-border p-5 sm:p-6 shadow-soft grid grid-cols-1 md:grid-cols-2 gap-4">
        {settings.map((s, idx) => {
          const meta = SETTING_LABELS[s.setting_key];
          const label = meta?.label || formatFallbackLabel(s.setting_key);
          const help = meta?.help || s.description;
          const isBool = meta?.type === "boolean";

          return (
            <div key={s.setting_key} className="rounded-2xl bg-slate-50 border border-slate-100 p-4 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-3 mb-1.5">
                  <label className="text-sm font-semibold text-slate-900">{label}</label>
                  {isBool && (
                    <button
                      type="button"
                      onClick={() => {
                        const next = [...settings];
                        next[idx] = { ...s, setting_value: s.setting_value === "true" ? "false" : "true" };
                        setSettings(next);
                      }}
                      className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                        s.setting_value === "true" ? "bg-gpay-blue" : "bg-slate-300"
                      }`}
                    >
                      <span
                        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                          s.setting_value === "true" ? "translate-x-6" : "translate-x-1"
                        }`}
                      />
                    </button>
                  )}
                </div>

                {!isBool && (
                  <input
                    type={meta?.type === "number" ? "number" : "text"}
                    step={meta?.type === "number" ? "0.01" : undefined}
                    value={s.setting_value}
                    onChange={(e) => {
                      const next = [...settings];
                      next[idx] = { ...s, setting_value: e.target.value };
                      setSettings(next);
                    }}
                    className="w-full rounded-xl border border-gpay-border bg-white px-3.5 py-2 text-sm text-slate-900 focus:border-gpay-blue focus:outline-none"
                  />
                )}
              </div>
              <p className="text-xs text-slate-500 mt-2 leading-relaxed">{help}</p>
            </div>
          );
        })}
      </div>

      <div className="rounded-3xl bg-white border border-gpay-border shadow-soft overflow-hidden">
        <div className="px-5 py-4 border-b border-gpay-border">
          <h3 className="text-sm font-semibold text-slate-900">Recent Activity Log</h3>
        </div>
        {logs.length === 0 ? (
          <p className="p-6 text-xs text-slate-500 text-center">No activity recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {logs.map((l) => (
              <div key={l.id} className="px-5 py-3 flex justify-between items-center text-xs gap-4">
                <div>
                  <span className="font-mono text-gpay-blue font-semibold mr-2">{l.action}</span>
                  <span className="text-slate-700">{l.summary}</span>
                </div>
                <span className="text-[11px] text-slate-400 shrink-0">{formatDateTimeIST(l.created_at)}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
