import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowDownLeft, ArrowUpRight, Plus, Wallet } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiRequest } from "../api/client";
import { Avatar, LoadingSpinner } from "../components/UI";
import { formatDateIST, formatINR } from "../utils/format";

export function OverviewPage() {
  const navigate = useNavigate();
  const [summary, setSummary] = useState<any>(null);
  const [customers, setCustomers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([apiRequest("/dashboard/summary"), apiRequest("/customers?page_size=10")])
      .then(([dash, cust]) => {
        setSummary(dash);
        setCustomers(cust.items || []);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner />;
  if (!summary) return null;

  const { kpis, alerts, charts } = summary;

  return (
    <div className="space-y-6">
      {/* Hero Google Pay-style Balance & Quick Actions Card */}
      <div className="rounded-3xl bg-white border border-gpay-border p-6 shadow-soft">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Available Cash in Hand</p>
            <p className="mt-1 text-3xl sm:text-4xl font-bold text-slate-900 tabular-nums">
              {formatINR(kpis.available_capital)}
            </p>
            <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-600">
              <span>Total Capital: <b className="text-slate-900">{formatINR(kpis.total_business_capital)}</b></span>
              <span>Deployed (85%): <b className="text-slate-900">{formatINR(kpis.capital_currently_deployed)}</b></span>
              <span>15% Fee Earned: <b className="text-gpay-green">{formatINR(kpis.financing_income_collected)}</b></span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button
              onClick={() => navigate("/loans?issue=1")}
              className="inline-flex items-center gap-2 rounded-full bg-gpay-blue hover:bg-gpay-blueDark text-white px-5 py-2.5 text-sm font-semibold transition-colors"
            >
              <Plus className="w-4 h-4" /> Issue 85:15 Loan
            </button>
            <button
              onClick={() => navigate("/collections?record=1")}
              className="inline-flex items-center gap-2 rounded-full bg-gpay-blueSoft hover:bg-blue-100 text-gpay-blue px-5 py-2.5 text-sm font-semibold transition-colors"
            >
              <ArrowDownLeft className="w-4 h-4" /> Record Payment
            </button>
            <button
              onClick={() => navigate("/capital")}
              className="inline-flex items-center gap-2 rounded-full border border-gpay-border bg-white hover:bg-slate-50 text-slate-700 px-4 py-2.5 text-sm font-semibold"
            >
              <Wallet className="w-4 h-4" /> Add Capital
            </button>
          </div>
        </div>

        {/* Clean 4-Metric Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mt-6 pt-5 border-t border-gpay-border">
          <div>
            <p className="text-xs text-slate-500">Outstanding Total</p>
            <p className="mt-0.5 text-lg font-bold text-slate-900 tabular-nums">{formatINR(kpis.total_outstanding)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Today's Collections</p>
            <p className="mt-0.5 text-lg font-bold text-gpay-green tabular-nums">{formatINR(kpis.today_collections)}</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Active / Closed Loans</p>
            <p className="mt-0.5 text-lg font-bold text-slate-900">{kpis.active_loans} Active · {kpis.closed_loans} Closed</p>
          </div>
          <div>
            <p className="text-xs text-slate-500">Overdue Accounts</p>
            <p className={`mt-0.5 text-lg font-bold ${kpis.overdue_count > 0 ? "text-gpay-red" : "text-slate-900"}`}>
              {kpis.overdue_count} Overdue
            </p>
          </div>
        </div>
      </div>

      {/* People (Google Pay style horizontal contact bubbles) */}
      <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-slate-900">People</h3>
          <button onClick={() => navigate("/customers")} className="text-xs font-semibold text-gpay-blue hover:underline">
            View all ({kpis.customers_count})
          </button>
        </div>
        {customers.length === 0 ? (
          <p className="text-xs text-slate-500 py-2">
            No customers yet. Click <b>Issue 85:15 Loan</b> or go to <b>Customers</b> to add your first borrower.
          </p>
        ) : (
          <div className="flex items-center gap-5 overflow-x-auto pb-1">
            {customers.map((c) => (
              <button
                key={c.id}
                onClick={() => navigate(`/customers/${c.id}`)}
                className="flex flex-col items-center gap-1.5 min-w-[68px] group"
              >
                <Avatar name={c.full_name} size="lg" />
                <span className="text-xs font-medium text-slate-700 group-hover:text-gpay-blue truncate max-w-[72px]">
                  {c.full_name.split(" ")[0]}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Due Alerts & Cash Flow Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-900">Upcoming & Overdue Dues</h3>
            <button onClick={() => navigate("/collections")} className="text-xs font-semibold text-gpay-blue hover:underline">
              Open Collections
            </button>
          </div>
          {alerts.overdue.length === 0 && alerts.upcoming.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">All caught up — no dues in the next 7 days.</p>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto">
              {alerts.overdue.map((a: any) => (
                <button
                  key={`od-${a.instalment_id}`}
                  onClick={() => navigate(`/loans/${a.loan_id}`)}
                  className="w-full text-left rounded-2xl bg-gpay-redSoft/50 border border-rose-100 p-3 flex items-center justify-between gap-3 hover:bg-gpay-redSoft"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <Avatar name={a.customer_name} size="sm" />
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-900 truncate">{a.customer_name}</p>
                      <p className="text-[11px] text-gpay-red font-medium">{a.days_overdue}d overdue · {a.loan_account_number}</p>
                    </div>
                  </div>
                  <span className="text-xs font-bold text-slate-900 tabular-nums shrink-0">{formatINR(a.amount_due)}</span>
                </button>
              ))}
              {alerts.upcoming.map((a: any) => (
                <button
                  key={`up-${a.instalment_id}`}
                  onClick={() => navigate(`/loans/${a.loan_id}`)}
                  className="w-full text-left rounded-2xl border border-slate-100 p-3 flex items-center justify-between gap-3 hover:bg-slate-50"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <Avatar name={a.customer_name} size="sm" />
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-900 truncate">{a.customer_name}</p>
                      <p className="text-[11px] text-slate-500">Due {formatDateIST(a.due_date)} · #{a.instalment_number}</p>
                    </div>
                  </div>
                  <span className="text-xs font-bold text-slate-900 tabular-nums shrink-0">{formatINR(a.amount_due)}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-900">14-Day Cash Flow (Collected vs Disbursed)</h3>
            <span className="inline-flex items-center gap-1 text-xs text-slate-500">
              <ArrowUpRight className="w-3.5 h-3.5" /> Live DB
            </span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={charts.daily_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E7EB" />
                <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(v: any) => formatINR(v)} />
                <Area type="monotone" dataKey="collected" name="Collected" stroke="#0F9D58" fill="#E6F4EA" strokeWidth={2} />
                <Area type="monotone" dataKey="disbursed" name="85% Disbursed" stroke="#1A73E8" fill="#E8F0FE" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
