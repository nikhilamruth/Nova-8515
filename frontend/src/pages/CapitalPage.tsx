import React, { useEffect, useState } from "react";
import { Plus, Receipt } from "lucide-react";
import { apiRequest } from "../api/client";
import { LoadingSpinner, Modal } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatDateTimeIST, formatINR } from "../utils/format";

export function CapitalPage() {
  const { notify } = useToast();
  const [summary, setSummary] = useState<any>(null);
  const [ledger, setLedger] = useState<any[]>([]);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [showCap, setShowCap] = useState(false);
  const [capForm, setCapForm] = useState({ category: "capital_addition", amount: "", description: "" });

  const [showExp, setShowExp] = useState(false);
  const [expForm, setExpForm] = useState({
    category: "Operations",
    amount: "",
    expense_date: new Date().toISOString().slice(0, 10),
    description: "",
    payment_method: "upi",
  });

  const load = () => {
    setLoading(true);
    Promise.all([apiRequest("/capital/summary"), apiRequest("/capital/ledger"), apiRequest("/capital/expenses")])
      .then(([s, l, e]) => {
        setSummary(s);
        setLedger(l.items || []);
        setExpenses(e || []);
      })
      .catch((err) => notify(err.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCapital = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/capital/entries", {
        method: "POST",
        body: JSON.stringify({ ...capForm, amount: parseFloat(capForm.amount) }),
      });
      notify("Capital entry recorded", "success");
      setShowCap(false);
      setCapForm({ category: "capital_addition", amount: "", description: "" });
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleExpense = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/capital/expenses", {
        method: "POST",
        body: JSON.stringify({ ...expForm, amount: parseFloat(expForm.amount) }),
      });
      notify("Expense recorded", "success");
      setShowExp(false);
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!summary) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Capital & Cash Flow Ledger</h1>
          <p className="text-xs text-slate-500">Principal recovered is recycled cleanly; 15% fees are tracked separately as income.</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => setShowCap(true)} className="inline-flex items-center gap-1.5 rounded-full bg-gpay-blue px-4 py-2 text-xs font-semibold text-white">
            <Plus className="w-3.5 h-3.5" /> Add Capital
          </button>
          <button onClick={() => setShowExp(true)} className="inline-flex items-center gap-1.5 rounded-full border border-gpay-border bg-white px-4 py-2 text-xs font-semibold text-slate-700">
            <Receipt className="w-3.5 h-3.5" /> Add Expense
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
          <p className="text-xs text-slate-500">Total Capital</p>
          <p className="mt-1 text-xl font-bold tabular-nums">{formatINR(summary.total_business_capital)}</p>
        </div>
        <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
          <p className="text-xs text-slate-500">Available Cash</p>
          <p className="mt-1 text-xl font-bold text-gpay-blue tabular-nums">{formatINR(summary.available_capital)}</p>
        </div>
        <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
          <p className="text-xs text-slate-500">Principal Recovered</p>
          <p className="mt-1 text-xl font-bold tabular-nums">{formatINR(summary.principal_recovered)}</p>
        </div>
        <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
          <p className="text-xs text-slate-500">Net Income (15% Fees - Exp)</p>
          <p className={`mt-1 text-xl font-bold tabular-nums ${summary.net_income >= 0 ? "text-gpay-green" : "text-gpay-red"}`}>
            {formatINR(summary.net_income)}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-3xl bg-white border border-gpay-border shadow-soft overflow-hidden">
          <div className="px-5 py-4 border-b border-gpay-border">
            <h3 className="text-sm font-semibold text-slate-900">Financial Ledger</h3>
          </div>
          {ledger.length === 0 ? (
            <p className="p-8 text-center text-xs text-slate-500">No transactions yet. Add opening capital to get started.</p>
          ) : (
            <div className="divide-y divide-slate-100 max-h-[460px] overflow-y-auto">
              {ledger.map((t) => (
                <div key={t.id} className="px-5 py-3 flex items-center justify-between gap-3 text-xs">
                  <div>
                    <p className="font-semibold text-slate-900">{t.description}</p>
                    <p className="text-[11px] text-slate-500">{t.transaction_code} · {formatDateTimeIST(t.transaction_date)}</p>
                  </div>
                  <span className={`font-bold tabular-nums shrink-0 ${t.direction === "inflow" ? "text-gpay-green" : "text-gpay-red"}`}>
                    {t.direction === "inflow" ? "+" : "-"}{formatINR(t.amount)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft h-fit">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Operating Expenses</h3>
          {expenses.length === 0 ? (
            <p className="text-xs text-slate-500">No expenses recorded.</p>
          ) : (
            <div className="space-y-2.5">
              {expenses.map((e) => (
                <div key={e.id} className="rounded-2xl bg-slate-50 p-3 text-xs">
                  <div className="flex justify-between font-semibold">
                    <span>{e.category}</span>
                    <span className="text-gpay-red tabular-nums">{formatINR(e.amount)}</span>
                  </div>
                  <p className="text-slate-600 mt-0.5">{e.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <Modal open={showCap} onClose={() => setShowCap(false)} title="Capital Entry">
        <form onSubmit={handleCapital} className="space-y-4">
          <select value={capForm.category} onChange={(e) => setCapForm({ ...capForm, category: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white">
            <option value="capital_addition">Add Capital</option>
            <option value="capital_initial">Opening Capital</option>
            <option value="capital_withdrawal">Withdraw Capital</option>
          </select>
          <input type="number" step="0.01" min="1" required placeholder="Amount (₹) *" value={capForm.amount} onChange={(e) => setCapForm({ ...capForm, amount: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          <input required placeholder="Description *" value={capForm.description} onChange={(e) => setCapForm({ ...capForm, description: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCap(false)} className="rounded-full border border-gpay-border px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-full bg-gpay-blue px-5 py-2 text-sm font-semibold text-white">Save</button>
          </div>
        </form>
      </Modal>

      <Modal open={showExp} onClose={() => setShowExp(false)} title="Record Expense">
        <form onSubmit={handleExpense} className="space-y-3.5">
          <input required placeholder="Category *" value={expForm.category} onChange={(e) => setExpForm({ ...expForm, category: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          <div className="grid grid-cols-2 gap-3">
            <input type="number" step="0.01" min="1" required placeholder="Amount (₹) *" value={expForm.amount} onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            <input type="date" required value={expForm.expense_date} onChange={(e) => setExpForm({ ...expForm, expense_date: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          </div>
          <input required placeholder="Description *" value={expForm.description} onChange={(e) => setExpForm({ ...expForm, description: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowExp(false)} className="rounded-full border border-gpay-border px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-full bg-gpay-blue px-5 py-2 text-sm font-semibold text-white">Save Expense</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
