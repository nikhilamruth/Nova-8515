import React, { useEffect, useState } from "react";
import { CalendarCheck2, CheckCircle2, Zap } from "lucide-react";
import { apiRequest } from "../api/client";
import { useToast } from "../context/ToastContext";
import { formatDateIST, formatINR } from "../utils/format";
import { Modal } from "./UI";

export function RecordPaymentModal({
  open,
  onClose,
  onSuccess,
  activeLoans,
  initialLoanId,
  initialInstalmentId,
}: {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
  activeLoans?: any[];
  initialLoanId?: number | null;
  initialInstalmentId?: number | null;
}) {
  const { notify } = useToast();

  const [loanId, setLoanId] = useState<string>(initialLoanId ? String(initialLoanId) : "");
  const [loanDetail, setLoanDetail] = useState<any>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [mode, setMode] = useState<"regular" | "early">("regular");
  const [selectedEarlyIds, setSelectedEarlyIds] = useState<number[]>([]);
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("upi");
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open) {
      setLoanId(initialLoanId ? String(initialLoanId) : "");
      setMode("regular");
      setSelectedEarlyIds([]);
      setReference("");
      setNotes("");
    }
  }, [open, initialLoanId]);

  useEffect(() => {
    if (!open || !loanId) {
      setLoanDetail(null);
      setAmount("");
      return;
    }
    setLoadingDetail(true);
    apiRequest(`/loans/${loanId}`)
      .then((res) => {
        setLoanDetail(res);
        const unpaid = (res.instalments || []).filter((i: any) => i.balance_due > 0);
        const target =
          (initialInstalmentId && unpaid.find((i: any) => i.id === initialInstalmentId)) ||
          unpaid[0];
        if (target) {
          setAmount(String(target.balance_due));
        } else {
          setAmount(String(res.loan?.total_outstanding || ""));
        }
      })
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoadingDetail(false));
  }, [open, loanId, initialInstalmentId]);

  const instalments: any[] = loanDetail?.instalments || [];
  const paidCount = instalments.filter((i) => i.status === "paid").length;
  const totalCount = instalments.length;
  const unpaid = instalments.filter((i) => i.balance_due > 0);
  const nextInst = unpaid[0] || null;
  const futureUnpaid = unpaid; // includes next and all subsequent instalments for early payment selection

  const handleModeSwitch = (nextMode: "regular" | "early") => {
    setMode(nextMode);
    if (nextMode === "regular") {
      setSelectedEarlyIds([]);
      setAmount(nextInst ? String(nextInst.balance_due) : "");
    } else {
      // Pre-select the 2nd unpaid (or next) instalment for early payment convenience
      const defaultPick = unpaid.length > 1 ? [unpaid[1].id] : unpaid.length === 1 ? [unpaid[0].id] : [];
      setSelectedEarlyIds(defaultPick);
      const sum = unpaid
        .filter((i) => defaultPick.includes(i.id))
        .reduce((acc, i) => acc + Number(i.balance_due), 0);
      setAmount(sum > 0 ? sum.toFixed(2) : "");
    }
  };

  const toggleEarlyInstalment = (instId: number) => {
    const nextIds = selectedEarlyIds.includes(instId)
      ? selectedEarlyIds.filter((id) => id !== instId)
      : [...selectedEarlyIds, instId];
    setSelectedEarlyIds(nextIds);
    const sum = unpaid
      .filter((i) => nextIds.includes(i.id))
      .reduce((acc, i) => acc + Number(i.balance_due), 0);
    setAmount(sum > 0 ? sum.toFixed(2) : "");
  };

  const selectAllRemaining = () => {
    const allIds = unpaid.map((i) => i.id);
    setSelectedEarlyIds(allIds);
    setAmount(String(loanDetail?.loan?.total_outstanding || ""));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!loanId || !loanDetail) return;
    if (mode === "early" && selectedEarlyIds.length === 0) {
      notify("Select at least one instalment for early payment", "error");
      return;
    }
    setSubmitting(true);
    try {
      const payload: any = {
        loan_id: Number(loanId),
        amount_received: parseFloat(amount),
        payment_method: method,
        transaction_reference: reference,
        notes,
        is_early_payment: mode === "early",
        idempotency_key: `n85-pay-${loanId}-${Date.now()}`,
      };
      if (mode === "early") {
        payload.instalment_ids = selectedEarlyIds;
      } else if (nextInst) {
        payload.instalment_id = nextInst.id;
      }

      const res = await apiRequest("/payments", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      notify(`Payment recorded (${res.receipt_number})`, "success");
      onSuccess();
      onClose();
    } catch (err: any) {
      notify(err.message, "error");
    } finally {
      setSubmitting(false);
    }
  };

  const pct = totalCount > 0 ? Math.round((paidCount / totalCount) * 100) : 0;

  return (
    <Modal open={open} onClose={onClose} title="Record Repayment" maxWidth="max-w-xl">
      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Loan selector when opened from Collections */}
        {activeLoans && !initialLoanId && (
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Select Borrower / Loan *</label>
            <select
              required
              value={loanId}
              onChange={(e) => setLoanId(e.target.value)}
              className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm bg-white"
            >
              <option value="">Choose borrower...</option>
              {activeLoans.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.customer_name} ({l.loan_account_number}) — {l.paid_instalments_count}/{l.total_instalments_count} Paid
                </option>
              ))}
            </select>
          </div>
        )}

        {loadingDetail && <p className="text-xs text-slate-500 py-2">Loading instalment schedule...</p>}

        {/* Live Instalment Progress Strip */}
        {loanDetail && (
          <>
            <div className="rounded-2xl bg-slate-50 border border-gpay-border p-4 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-900">
                  {loanDetail.loan.customer_name} · {loanDetail.loan.loan_account_number}
                </span>
                <span className="inline-flex items-center gap-1 font-bold text-gpay-green">
                  <CheckCircle2 className="w-3.5 h-3.5" /> {paidCount} of {totalCount} Paid
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
                <div className="h-full bg-gpay-green rounded-full transition-all" style={{ width: `${pct}%` }} />
              </div>
              <div className="flex flex-wrap justify-between gap-2 text-xs pt-0.5">
                {nextInst ? (
                  <span className="text-slate-600">
                    Next Due: <b className="text-slate-900">#{nextInst.instalment_number}</b> ({formatDateIST(nextInst.due_date)}) ·{" "}
                    <b className="text-gpay-blue">{formatINR(nextInst.balance_due)}</b>
                  </span>
                ) : (
                  <span className="text-gpay-green font-semibold">All instalments paid</span>
                )}
                <span className="text-slate-600">
                  Remaining: <b className="text-slate-900 tabular-nums">{formatINR(loanDetail.loan.total_outstanding)}</b>
                </span>
              </div>
            </div>

            {/* Mode Switch: Regular Next Instalment vs Early Payment Section */}
            <div className="flex rounded-full bg-slate-100 p-1 text-xs">
              <button
                type="button"
                onClick={() => handleModeSwitch("regular")}
                className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-full py-2 font-semibold transition-all ${
                  mode === "regular" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500"
                }`}
              >
                <CalendarCheck2 className="w-3.5 h-3.5" />
                Next Instalment {nextInst ? `(#${nextInst.instalment_number})` : ""}
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch("early")}
                className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-full py-2 font-semibold transition-all ${
                  mode === "early" ? "bg-white text-gpay-blue shadow-sm" : "text-slate-500"
                }`}
              >
                <Zap className="w-3.5 h-3.5" />
                Early Payment (Pay Ahead)
              </button>
            </div>

            {/* Dedicated Early Payment Instalment Selector */}
            {mode === "early" && (
              <div className="rounded-2xl border border-blue-200 bg-gpay-blueSoft/40 p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-slate-800">
                    Select Instalments Being Paid Early (skipped automatically from future dues):
                  </p>
                  <button
                    type="button"
                    onClick={selectAllRemaining}
                    className="text-[11px] font-semibold text-gpay-blue hover:underline shrink-0 ml-2"
                  >
                    Select All ({unpaid.length})
                  </button>
                </div>
                <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
                  {futureUnpaid.map((inst) => {
                    const checked = selectedEarlyIds.includes(inst.id);
                    return (
                      <label
                        key={inst.id}
                        className={`flex items-center justify-between rounded-xl px-3 py-2 text-xs cursor-pointer border transition-colors ${
                          checked
                            ? "bg-white border-gpay-blue text-slate-900"
                            : "bg-white/60 border-transparent hover:bg-white text-slate-600"
                        }`}
                      >
                        <span className="flex items-center gap-2.5">
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() => toggleEarlyInstalment(inst.id)}
                            className="rounded border-slate-300 text-gpay-blue"
                          />
                          <span className="font-semibold">Instalment #{inst.instalment_number}</span>
                          <span className="text-slate-400">· {formatDateIST(inst.due_date)}</span>
                        </span>
                        <span className="font-bold tabular-nums">{formatINR(inst.balance_due)}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Amount Received (₹) *</label>
                <input
                  type="number"
                  step="0.01"
                  min="1"
                  max={loanDetail.loan.total_outstanding}
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm font-semibold"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Payment Method</label>
                <select value={method} onChange={(e) => setMethod(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white">
                  <option value="upi">UPI</option>
                  <option value="cash">Cash</option>
                  <option value="bank_transfer">Bank Transfer</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <input
                placeholder="Transaction Reference (optional)"
                value={reference}
                onChange={(e) => setReference(e.target.value)}
                className="rounded-xl border border-gpay-border px-3 py-2 text-sm"
              />
              <input
                placeholder="Note (optional)"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="rounded-xl border border-gpay-border px-3 py-2 text-sm"
              />
            </div>
          </>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="rounded-full border border-gpay-border px-4 py-2 text-sm">
            Cancel
          </button>
          <button
            type="submit"
            disabled={!loanDetail || submitting}
            className="rounded-full bg-gpay-blue hover:bg-gpay-blueDark px-5 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {submitting ? "Saving..." : mode === "early" ? "Record Early Payment" : "Save & Generate Receipt"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
