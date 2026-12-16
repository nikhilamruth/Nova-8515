import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Download, Plus, RotateCcw } from "lucide-react";
import { apiRequest, downloadProtectedFile } from "../api/client";
import { RecordPaymentModal } from "../components/RecordPaymentModal";
import { Avatar, LoadingSpinner, Modal, StatusBadge } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatDateIST, formatDateTimeIST, formatINR } from "../utils/format";

export function CollectionsPage() {
  const navigate = useNavigate();
  const { notify } = useToast();
  const [searchParams] = useSearchParams();

  const [board, setBoard] = useState<any>(null);
  const [payments, setPayments] = useState<any[]>([]);
  const [activeLoans, setActiveLoans] = useState<any[]>([]);
  const [tab, setTab] = useState<"due_today" | "upcoming" | "overdue" | "history">("due_today");
  const [loading, setLoading] = useState(true);

  const [showRecord, setShowRecord] = useState(searchParams.get("record") === "1");
  const [selectedLoanId, setSelectedLoanId] = useState<number | null>(null);
  const [selectedInstId, setSelectedInstId] = useState<number | null>(null);
  const [reverseTarget, setReverseTarget] = useState<any>(null);
  const [reverseReason, setReverseReason] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([apiRequest("/payments/collections-board"), apiRequest("/payments?page_size=50"), apiRequest("/loans?page_size=100")])
      .then(([b, p, l]) => {
        setBoard(b);
        setPayments(p.items || []);
        setActiveLoans((l.items || []).filter((x: any) => ["active", "overdue"].includes(x.status)));
      })
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleReverse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reverseTarget) return;
    try {
      await apiRequest(`/payments/${reverseTarget.id}/reverse`, {
        method: "POST",
        body: JSON.stringify({ reversal_reason: reverseReason }),
      });
      notify("Payment reversed", "success");
      setReverseTarget(null);
      setReverseReason("");
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!board) return null;

  const scheduleRows = tab === "due_today" ? board.due_today : tab === "upcoming" ? board.upcoming_7_days : board.overdue;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Collections & Receipts</h1>
          <p className="text-xs text-slate-500">Monitor daily & weekly dues, collect payments, and download PDF receipts.</p>
        </div>
        <button
          onClick={() => {
            setSelectedLoanId(null);
            setSelectedInstId(null);
            setShowRecord(true);
          }}
          className="inline-flex items-center gap-2 rounded-full bg-gpay-blue hover:bg-gpay-blueDark text-white px-5 py-2.5 text-sm font-semibold"
        >
          <Plus className="w-4 h-4" /> Record Payment
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {[
          ["due_today", `Due Today (${board.due_today.length})`],
          ["upcoming", `Next 7 Days (${board.upcoming_7_days.length})`],
          ["overdue", `Overdue (${board.overdue.length})`],
          ["history", `Receipts History (${payments.length})`],
        ].map(([k, label]) => (
          <button
            key={k}
            onClick={() => setTab(k as any)}
            className={`rounded-full px-4 py-2 text-xs font-semibold transition-colors ${
              tab === k ? "bg-slate-900 text-white" : "bg-white border border-gpay-border text-slate-600 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab !== "history" ? (
        <div className="space-y-2.5">
          {scheduleRows.length === 0 ? (
            <div className="rounded-3xl bg-white border border-gpay-border p-10 text-center text-sm text-slate-500">
              No collections in this list.
            </div>
          ) : (
            scheduleRows.map((r: any) => (
              <div
                key={r.instalment_id}
                className="rounded-3xl bg-white border border-gpay-border p-4 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3.5">
                  <Avatar name={r.customer_name} />
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-slate-900">{r.customer_name}</span>
                      <StatusBadge status={r.status} />
                    </div>
                    <p className="text-xs text-slate-500">
                      {r.loan_account_number} · Instalment #{r.instalment_number}/{r.duration_count} · Due {formatDateIST(r.due_date)}
                      {r.days_overdue > 0 ? ` (${r.days_overdue}d overdue)` : ""}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-4 justify-end">
                  <span className="text-base font-bold tabular-nums text-slate-900">{formatINR(r.balance_due)}</span>
                  <button
                    onClick={() => {
                      setSelectedLoanId(r.loan_id);
                      setSelectedInstId(r.instalment_id);
                      setShowRecord(true);
                    }}
                    className="rounded-full bg-gpay-blueSoft text-gpay-blue px-4 py-1.5 text-xs font-semibold hover:bg-blue-100"
                  >
                    Collect
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="rounded-3xl bg-white border border-gpay-border shadow-soft overflow-hidden">
          {payments.length === 0 ? (
            <p className="p-8 text-center text-sm text-slate-500">No payments recorded yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {payments.map((p) => (
                <div key={p.id} className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">{p.customer_name}</span>
                      <span className="font-mono text-slate-500">{p.receipt_number}</span>
                      <StatusBadge status={p.status} />
                    </div>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      {p.loan_account_number} · {formatDateTimeIST(p.payment_date)} · {p.payment_method.toUpperCase()}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-bold text-gpay-green tabular-nums">{formatINR(p.amount_received)}</span>
                    <button
                      onClick={() => downloadProtectedFile(`/payments/${p.id}/receipt/download`, `${p.receipt_number}.pdf`)}
                      className="inline-flex items-center gap-1 rounded-full border border-gpay-border px-3 py-1 font-semibold text-gpay-blue hover:bg-slate-50"
                    >
                      <Download className="w-3 h-3" /> Receipt
                    </button>
                    {!p.is_reversal && p.status !== "reversed" && (
                      <button
                        onClick={() => setReverseTarget(p)}
                        className="inline-flex items-center gap-1 text-gpay-red font-semibold hover:underline"
                      >
                        <RotateCcw className="w-3 h-3" /> Reverse
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <RecordPaymentModal
        open={showRecord}
        onClose={() => setShowRecord(false)}
        onSuccess={load}
        activeLoans={activeLoans}
        initialLoanId={selectedLoanId}
        initialInstalmentId={selectedInstId}
      />

      <Modal open={!!reverseTarget} onClose={() => setReverseTarget(null)} title="Reverse Payment">
        <form onSubmit={handleReverse} className="space-y-4">
          <p className="text-xs text-slate-600">
            Reversing {reverseTarget?.receipt_number} ({formatINR(reverseTarget?.amount_received)}) creates an offsetting ledger entry and restores the loan balance.
          </p>
          <input required minLength={4} placeholder="Reason for reversal *" value={reverseReason} onChange={(e) => setReverseReason(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setReverseTarget(null)} className="rounded-full border border-gpay-border px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-full bg-gpay-red px-5 py-2 text-sm font-semibold text-white">Confirm Reversal</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
