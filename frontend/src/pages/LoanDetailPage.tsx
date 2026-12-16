import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Award, CreditCard, Download, RefreshCw } from "lucide-react";
import { apiRequest, downloadProtectedFile } from "../api/client";
import { RecordPaymentModal } from "../components/RecordPaymentModal";
import { Avatar, LoadingSpinner, Modal, StatusBadge } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatDateIST, formatDateTimeIST, formatINR } from "../utils/format";

export function LoanDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { notify } = useToast();

  const [detail, setDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const [showPay, setShowPay] = useState(false);
  const [payInstId, setPayInstId] = useState<number | null>(null);

  const [showResched, setShowResched] = useState(false);
  const [resched, setResched] = useState({
    reason: "",
    repayment_unit: "weeks",
    duration_count: "8",
    first_collection_date: new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10),
  });

  const load = () => {
    setLoading(true);
    apiRequest(`/loans/${id}`)
      .then(setDetail)
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [id]);

  const handleClose = async () => {
    try {
      await apiRequest(`/loans/${id}/close`, { method: "POST" });
      notify("Loan closed & No-Dues Certificate generated!", "success");
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleReschedule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest(`/loans/${id}/restructure`, {
        method: "POST",
        body: JSON.stringify({ ...resched, duration_count: parseInt(resched.duration_count, 10) }),
      });
      notify("Schedule updated", "success");
      setShowResched(false);
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!detail) return null;

  const { loan, instalments, payments } = detail;

  return (
    <div className="space-y-6">
      <button onClick={() => navigate("/loans")} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Loans
      </button>

      <div className="rounded-3xl bg-white border border-gpay-border p-6 shadow-soft flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Avatar name={loan.customer_name} size="lg" />
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl font-bold text-slate-900">{loan.customer_name}</h1>
              <span className="font-mono text-xs font-bold text-gpay-blue">{loan.loan_account_number}</span>
              <StatusBadge status={loan.status} />
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Given {formatDateIST(loan.disbursement_date)} · {loan.duration_count} {loan.repayment_unit} · Completes {formatDateIST(loan.completion_date)}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadProtectedFile(`/loans/${loan.id}/agreement/download`, `${loan.loan_account_number}-Schedule.pdf`)}
            className="inline-flex items-center gap-1.5 rounded-full border border-gpay-border bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" /> Schedule PDF
          </button>
          {["active", "overdue"].includes(loan.status) && (
            <>
              <button
                onClick={() => {
                  const next = instalments.find((i: any) => i.balance_due > 0);
                  setPayInstId(next ? next.id : null);
                  setShowPay(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-full bg-gpay-blue px-4 py-2 text-xs font-semibold text-white hover:bg-gpay-blueDark"
              >
                <CreditCard className="w-3.5 h-3.5" /> Record Payment
              </button>
              <button
                onClick={() => setShowResched(true)}
                className="inline-flex items-center gap-1.5 rounded-full border border-gpay-border px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Reschedule
              </button>
            </>
          )}
          {loan.status === "closure_eligible" && (
            <button onClick={handleClose} className="inline-flex items-center gap-1.5 rounded-full bg-gpay-green px-4 py-2 text-xs font-semibold text-white">
              <Award className="w-3.5 h-3.5" /> Close Loan & Issue NOC
            </button>
          )}
          {loan.status === "closed" && (
            <button
              onClick={() => downloadProtectedFile(`/loans/${loan.id}/closure-certificate/download`, `NOC-${loan.loan_account_number}.pdf`)}
              className="inline-flex items-center gap-1.5 rounded-full bg-gpay-greenSoft px-4 py-2 text-xs font-semibold text-gpay-green"
            >
              <Download className="w-3.5 h-3.5" /> No-Dues Certificate
            </button>
          )}
        </div>
      </div>

      {/* 85:15 Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-3xl bg-white border border-gpay-border p-4 shadow-soft">
          <p className="text-xs text-slate-500">85% Cash Given</p>
          <p className="mt-1 text-xl font-bold text-slate-900 tabular-nums">{formatINR(loan.actual_disbursed_amount)}</p>
          <p className="text-[11px] text-slate-400">15% Deducted: {formatINR(loan.upfront_deduction_amount)}</p>
        </div>
        <div className="rounded-3xl bg-white border border-gpay-border p-4 shadow-soft">
          <p className="text-xs text-slate-500">Total Repayable</p>
          <p className="mt-1 text-xl font-bold text-slate-900 tabular-nums">{formatINR(loan.total_repayable)}</p>
        </div>
        <div className="rounded-3xl bg-white border border-gpay-border p-4 shadow-soft">
          <p className="text-xs text-slate-500">Collected</p>
          <p className="mt-1 text-xl font-bold text-gpay-green tabular-nums">{formatINR(loan.total_collected)}</p>
          <p className="text-[11px] text-slate-400">Principal: {formatINR(loan.principal_recovered)} · Fee: {formatINR(loan.charge_recovered)}</p>
        </div>
        <div className="rounded-3xl bg-white border border-gpay-border p-4 shadow-soft">
          <p className="text-xs text-slate-500">Remaining Balance</p>
          <p className="mt-1 text-xl font-bold text-gpay-blue tabular-nums">{formatINR(loan.total_outstanding)}</p>
        </div>
      </div>

      {/* Instalments Schedule */}
      <div className="rounded-3xl bg-white border border-gpay-border shadow-soft overflow-hidden">
        <div className="px-5 py-4 border-b border-gpay-border flex justify-between items-center">
          <h3 className="text-sm font-semibold text-slate-900">Repayment Schedule (v{loan.schedule_version})</h3>
          <span className="text-xs text-slate-500">{instalments.length} periods</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-2.5">#</th>
                <th className="px-4 py-2.5">Due Date</th>
                <th className="px-4 py-2.5 text-right">Due</th>
                <th className="px-4 py-2.5 text-right">Paid</th>
                <th className="px-4 py-2.5 text-right">Balance</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {instalments.map((inst: any) => {
                const paidEarly = inst.status === "paid" && inst.paid_at && inst.paid_at.slice(0, 10) < inst.due_date;
                const firstUnpaidId = instalments.find((x: any) => x.balance_due > 0)?.id;
                const isNext = inst.id === firstUnpaidId;
                return (
                  <tr key={inst.id} className={`hover:bg-slate-50/70 ${isNext ? "bg-gpay-blueSoft/25" : ""}`}>
                    <td className="px-4 py-2.5 font-semibold">
                      #{inst.instalment_number}
                      {isNext && <span className="ml-1.5 text-[10px] font-bold text-gpay-blue">NEXT</span>}
                    </td>
                    <td className="px-4 py-2.5">{formatDateIST(inst.due_date)}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums">{formatINR(inst.total_due)}</td>
                    <td className="px-4 py-2.5 text-right tabular-nums text-gpay-green">{formatINR(inst.amount_paid)}</td>
                    <td className="px-4 py-2.5 text-right font-semibold tabular-nums">{formatINR(inst.balance_due)}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={inst.status} />
                      {paidEarly && (
                        <span className="ml-1.5 rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-gpay-blue">
                          Paid Early
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {inst.balance_due > 0 && ["active", "overdue"].includes(loan.status) && (
                        <button
                          onClick={() => {
                            setPayInstId(inst.id);
                            setShowPay(true);
                          }}
                          className="rounded-full bg-gpay-blueSoft px-3 py-1 text-[11px] font-semibold text-gpay-blue"
                        >
                          Collect
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Payments */}
      <div className="rounded-3xl bg-white border border-gpay-border shadow-soft overflow-hidden">
        <div className="px-5 py-4 border-b border-gpay-border">
          <h3 className="text-sm font-semibold text-slate-900">Receipts & Payment History</h3>
        </div>
        {payments.length === 0 ? (
          <p className="p-5 text-xs text-slate-500">No payments recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {payments.map((p: any) => (
              <div key={p.id} className="px-5 py-3 flex items-center justify-between text-xs">
                <div>
                  <p className="font-mono font-semibold text-slate-900">{p.receipt_number}</p>
                  <p className="text-[11px] text-slate-500">{formatDateTimeIST(p.payment_date)} · {p.payment_method.toUpperCase()} {p.transaction_reference ? `(${p.transaction_reference})` : ""}</p>
                </div>
                <div className="flex items-center gap-4">
                  <span className="font-bold text-gpay-green tabular-nums">{formatINR(p.amount_received)}</span>
                  <button onClick={() => downloadProtectedFile(`/payments/${p.id}/receipt/download`, `${p.receipt_number}.pdf`)} className="text-gpay-blue font-semibold hover:underline">
                    PDF Receipt
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <RecordPaymentModal
        open={showPay}
        onClose={() => setShowPay(false)}
        onSuccess={load}
        initialLoanId={loan.id}
        initialInstalmentId={payInstId}
      />

      <Modal open={showResched} onClose={() => setShowResched(false)} title="Reschedule Remaining Balance">
        <form onSubmit={handleReschedule} className="space-y-3.5">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason *</label>
            <input required value={resched.reason} onChange={(e) => setResched({ ...resched, reason: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Unit</label>
              <select value={resched.repayment_unit} onChange={(e) => setResched({ ...resched, repayment_unit: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white">
                <option value="weeks">Weeks</option>
                <option value="days">Days</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Count</label>
              <input type="number" min="1" required value={resched.duration_count} onChange={(e) => setResched({ ...resched, duration_count: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Next Due</label>
              <input type="date" required value={resched.first_collection_date} onChange={(e) => setResched({ ...resched, first_collection_date: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowResched(false)} className="rounded-full border border-gpay-border px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-full bg-slate-900 px-5 py-2 text-sm font-semibold text-white">Update Schedule</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
