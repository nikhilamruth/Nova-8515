import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Calculator, Plus, Search } from "lucide-react";
import { apiRequest } from "../api/client";
import { Avatar, EmptyState, LoadingSpinner, Modal, StatusBadge } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatDateIST, formatINR } from "../utils/format";

const KYC_DOCS = [
  "Aadhaar Card",
  "PAN Card",
  "Driving Licence",
  "Bank Passbook",
  "Voter ID",
  "Passport",
];

export function LoansPage() {
  const navigate = useNavigate();
  const { notify } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();

  const [loans, setLoans] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [availableCash, setAvailableCash] = useState<number>(0);
  const [statusFilter, setStatusFilter] = useState("");
  const [unitFilter, setUnitFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [showIssue, setShowIssue] = useState(searchParams.get("issue") === "1");
  const [customerMode, setCustomerMode] = useState<"existing" | "new">("existing");
  const [selectedCustId, setSelectedCustId] = useState(searchParams.get("customer_id") || "");

  // Inline new customer fields (Varsha flow!)
  const [newCust, setNewCust] = useState({
    full_name: "",
    mobile_number: "",
    residential_address: "",
    occupation: "",
    kyc_status: "verified",
    kyc_doc: "Aadhaar Card",
    kyc_notes: "Verified: Aadhaar Card",
  });
  const [kycFile, setKycFile] = useState<File | null>(null);

  // 85:15 Loan Terms (auto-computes total days/weeks from instalment amounts)
  const todayStr = new Date().toISOString().slice(0, 10);
  const [loanForm, setLoanForm] = useState({
    requested_amount: "50000",
    upfront_deduction_percent: "15",
    repayment_unit: "days",
    disbursement_date: todayStr,
    first_collection_date: new Date(Date.now() + 86400000).toISOString().slice(0, 10),
    first_instalment_amount: "500",
    subsequent_instalment_amount: "500",
    grace_period_days: "0",
    disbursement_method: "cash",
    disbursement_reference: "",
    purpose: "",
  });
  const [preview, setPreview] = useState<any>(null);

  const loadData = () => {
    setLoading(true);
    const params = new URLSearchParams({ page_size: "100" });
    if (statusFilter) params.set("status_filter", statusFilter);
    if (unitFilter) params.set("repayment_unit", unitFilter);
    if (search.trim()) params.set("search", search.trim());

    Promise.all([
      apiRequest(`/loans?${params.toString()}`),
      apiRequest("/customers?page_size=200"),
      apiRequest("/capital/summary"),
    ])
      .then(([lRes, cRes, capRes]) => {
        setLoans(lRes.items || []);
        setCustomers(cRes.items || []);
        setAvailableCash(capRes.deployable_capital || 0);
        if ((cRes.items || []).length === 0) setCustomerMode("new");
      })
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadData();
  }, [statusFilter, unitFilter]);

  const runPreview = async () => {
    try {
      const firstInst = parseFloat(loanForm.first_instalment_amount || loanForm.subsequent_instalment_amount || "0");
      const subInst = parseFloat(loanForm.subsequent_instalment_amount || loanForm.first_instalment_amount || "0");
      const body: any = {
        requested_amount: parseFloat(loanForm.requested_amount || "0"),
        upfront_deduction_percent: parseFloat(loanForm.upfront_deduction_percent || "15"),
        repayment_unit: loanForm.repayment_unit,
        disbursement_date: loanForm.disbursement_date,
        first_collection_date: loanForm.first_collection_date || null,
        first_instalment_amount: firstInst,
        subsequent_instalment_amount: subInst,
      };

      const res = await apiRequest("/loans/preview", { method: "POST", body: JSON.stringify(body) });
      setPreview(res);
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleIssueLoan = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      let customerId = Number(selectedCustId);
      if (customerMode === "new") {
        const created = await apiRequest("/customers", {
          method: "POST",
          body: JSON.stringify(newCust),
        });
        customerId = created.id;
        if (kycFile) {
          const fd = new FormData();
          fd.append("document_type", "identity_proof");
          fd.append("file", kycFile);
          await apiRequest(`/customers/${customerId}/documents`, { method: "POST", body: fd });
        }
      }
      if (!customerId) {
        notify("Please select or add a customer", "error");
        return;
      }

      const firstInst = parseFloat(loanForm.first_instalment_amount || loanForm.subsequent_instalment_amount || "0");
      const subInst = parseFloat(loanForm.subsequent_instalment_amount || loanForm.first_instalment_amount || "0");
      if (!firstInst || firstInst <= 0 || !subInst || subInst <= 0) {
        notify("Please enter instalment amount(s) to calculate the schedule", "error");
        return;
      }

      const payload: any = {
        customer_id: customerId,
        requested_amount: parseFloat(loanForm.requested_amount),
        upfront_deduction_percent: parseFloat(loanForm.upfront_deduction_percent || "15"),
        repayment_unit: loanForm.repayment_unit,
        disbursement_date: loanForm.disbursement_date,
        first_collection_date: loanForm.first_collection_date || null,
        first_instalment_amount: firstInst,
        subsequent_instalment_amount: subInst,
        grace_period_days: parseInt(loanForm.grace_period_days || "0", 10),
        disbursement_method: loanForm.disbursement_method,
        disbursement_reference: loanForm.disbursement_reference,
        purpose: loanForm.purpose,
      };

      const res = await apiRequest("/loans", { method: "POST", body: JSON.stringify(payload) });
      notify(`Loan ${res.loan_account_number} issued!`, "success");
      setShowIssue(false);
      setSearchParams({});
      navigate(`/loans/${res.id}`);
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const nominal = parseFloat(loanForm.requested_amount || "0");
  const pct = parseFloat(loanForm.upfront_deduction_percent || "15");
  const upfrontAmt = (nominal * pct) / 100;
  const cashGiven = nominal - upfrontAmt;

  // Auto-calculate total days or weeks from instalment amounts
  const firstInstVal = parseFloat(loanForm.first_instalment_amount || loanForm.subsequent_instalment_amount || "0");
  const subInstVal = parseFloat(loanForm.subsequent_instalment_amount || loanForm.first_instalment_amount || "0");
  let autoDuration = 0;
  if (nominal > 0 && firstInstVal > 0 && subInstVal > 0) {
    autoDuration = firstInstVal >= nominal ? 1 : 1 + Math.ceil((nominal - firstInstVal) / subInstVal);
  }
  let autoCompletionStr = "";
  if (autoDuration > 0 && loanForm.first_collection_date) {
    const start = new Date(loanForm.first_collection_date);
    const step = loanForm.repayment_unit === "days" ? 1 : 7;
    start.setDate(start.getDate() + (autoDuration - 1) * step);
    autoCompletionStr = start.toISOString().slice(0, 10);
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Loans (85:15 Direct Model)</h1>
          <p className="text-xs text-slate-500">Issue loans in Days or Weeks with automatic 85% payout & 15% upfront fee calculation.</p>
        </div>
        <button
          onClick={() => setShowIssue(true)}
          className="inline-flex items-center gap-2 rounded-full bg-gpay-blue hover:bg-gpay-blueDark text-white px-5 py-2.5 text-sm font-semibold"
        >
          <Plus className="w-4 h-4" /> Issue 85:15 Loan
        </button>
      </div>

      <div className="rounded-2xl bg-white border border-gpay-border p-3.5 shadow-soft flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && loadData()}
            placeholder="Search loan #, customer name, phone..."
            className="w-full rounded-full border border-gpay-border pl-9 pr-4 py-2 text-sm focus:border-gpay-blue focus:outline-none"
          />
        </div>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-full border border-gpay-border px-4 py-2 text-sm bg-white">
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="overdue">Overdue</option>
          <option value="closure_eligible">Ready to Close</option>
          <option value="closed">Closed</option>
        </select>
        <select value={unitFilter} onChange={(e) => setUnitFilter(e.target.value)} className="rounded-full border border-gpay-border px-4 py-2 text-sm bg-white">
          <option value="">Days & Weeks</option>
          <option value="days">Daily (Days)</option>
          <option value="weeks">Weekly (Weeks)</option>
        </select>
        <button onClick={loadData} className="rounded-full bg-slate-900 text-white px-4 py-2 text-sm font-semibold">Filter</button>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : loans.length === 0 ? (
        <EmptyState
          title="No loans issued yet"
          description="Click 'Issue 85:15 Loan' to enter a borrower's details, disbursement date, and daily/weekly repayment plan."
        />
      ) : (
        <div className="space-y-3">
          {loans.map((l) => (
            <button
              key={l.id}
              onClick={() => navigate(`/loans/${l.id}`)}
              className="w-full text-left rounded-3xl bg-white border border-gpay-border p-4 sm:p-5 shadow-soft hover:shadow-lift transition-shadow flex flex-col sm:flex-row sm:items-center justify-between gap-4"
            >
              <div className="flex items-center gap-3.5">
                <Avatar name={l.customer_name} />
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-slate-900">{l.customer_name}</span>
                    <span className="font-mono text-xs text-gpay-blue font-semibold">{l.loan_account_number}</span>
                    <StatusBadge status={l.status} />
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {l.paid_instalments_count ?? 0}/{l.total_instalments_count ?? l.duration_count} Paid ·{" "}
                    {l.next_instalment
                      ? `Next #${l.next_instalment.instalment_number}: ${formatINR(l.next_instalment.balance_due)} (${formatDateIST(l.next_instalment.due_date)})`
                      : `Completes ${formatDateIST(l.completion_date)}`}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-6 text-right">
                <div>
                  <p className="text-[11px] text-slate-500">85% Given</p>
                  <p className="text-sm font-semibold tabular-nums">{formatINR(l.actual_disbursed_amount)}</p>
                </div>
                <div>
                  <p className="text-[11px] text-slate-500">Collected</p>
                  <p className="text-sm font-semibold text-gpay-green tabular-nums">{formatINR(l.total_collected)}</p>
                </div>
                <div>
                  <p className="text-[11px] text-slate-500">Remaining</p>
                  <p className="text-sm font-bold text-slate-900 tabular-nums">{formatINR(l.total_outstanding)}</p>
                </div>
              </div>
            </button>
          ))}
        </div>
      )}

      {/* Direct Admin Issue 85:15 Loan Modal */}
      <Modal open={showIssue} onClose={() => setShowIssue(false)} title="Issue New 85:15 Loan" maxWidth="max-w-3xl">
        <form onSubmit={handleIssueLoan} className="space-y-5">
          <div className="rounded-2xl bg-slate-50 border border-gpay-border px-4 py-2.5 flex items-center justify-between text-xs">
            <span className="text-slate-600">Deployable Cash Available:</span>
            <span className="font-bold text-slate-900 tabular-nums">{formatINR(availableCash)}</span>
          </div>

          {/* Step 1: Customer Selection or Inline Creation */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">1. Borrower & KYC</h4>
              <div className="flex rounded-full bg-slate-100 p-0.5 text-xs">
                <button type="button" onClick={() => setCustomerMode("existing")} className={`px-3 py-1 rounded-full font-semibold ${customerMode === "existing" ? "bg-white shadow-sm" : "text-slate-500"}`}>
                  Existing Customer
                </button>
                <button type="button" onClick={() => setCustomerMode("new")} className={`px-3 py-1 rounded-full font-semibold ${customerMode === "new" ? "bg-white shadow-sm" : "text-slate-500"}`}>
                  New Customer + KYC
                </button>
              </div>
            </div>

            {customerMode === "existing" ? (
              <select
                required
                value={selectedCustId}
                onChange={(e) => setSelectedCustId(e.target.value)}
                className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm bg-white"
              >
                <option value="">Select borrower...</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.full_name} ({c.mobile_number}) — KYC: {c.kyc_status}
                  </option>
                ))}
              </select>
            ) : (
              <div className="rounded-2xl border border-gpay-border p-4 space-y-3 bg-slate-50/60">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input required placeholder="Full Name (e.g. Varsha) *" value={newCust.full_name} onChange={(e) => setNewCust({ ...newCust, full_name: e.target.value })} className="rounded-xl border border-gpay-border bg-white px-3 py-2 text-sm" />
                  <input required placeholder="Mobile Number *" value={newCust.mobile_number} onChange={(e) => setNewCust({ ...newCust, mobile_number: e.target.value })} className="rounded-xl border border-gpay-border bg-white px-3 py-2 text-sm" />
                  <input placeholder="Residential Address" value={newCust.residential_address} onChange={(e) => setNewCust({ ...newCust, residential_address: e.target.value })} className="rounded-xl border border-gpay-border bg-white px-3 py-2 text-sm" />
                  <input placeholder="Occupation" value={newCust.occupation} onChange={(e) => setNewCust({ ...newCust, occupation: e.target.value })} className="rounded-xl border border-gpay-border bg-white px-3 py-2 text-sm" />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
                  <select
                    value={newCust.kyc_doc}
                    onChange={(e) => {
                      const doc = e.target.value;
                      setNewCust({
                        ...newCust,
                        kyc_doc: doc,
                        kyc_status: doc ? "verified" : "pending",
                        kyc_notes: doc ? `Verified: ${doc}` : "",
                      });
                    }}
                    className="rounded-xl border border-gpay-border bg-white px-3 py-2 text-sm"
                  >
                    <option value="">ID Proof: Not verified yet</option>
                    {KYC_DOCS.map((d) => (
                      <option key={d} value={d}>Verified ID: {d}</option>
                    ))}
                  </select>
                  <input type="file" accept=".pdf,.png,.jpg,.jpeg" onChange={(e) => setKycFile(e.target.files?.[0] || null)} className="text-xs text-slate-600" />
                </div>
              </div>
            )}
          </div>

          {/* Step 2: 85:15 Loan Amount & Schedule in Days/Weeks */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">2. Loan Amount & Schedule (Days / Weeks)</h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Loan Amount (₹) *</label>
                <input type="number" required min="100" step="0.01" value={loanForm.requested_amount} onChange={(e) => setLoanForm({ ...loanForm, requested_amount: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Upfront Fee (%)</label>
                <input type="number" step="0.01" min="0" max="99" value={loanForm.upfront_deduction_percent} onChange={(e) => setLoanForm({ ...loanForm, upfront_deduction_percent: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Schedule Type</label>
                <select
                  value={loanForm.repayment_unit}
                  onChange={(e) => {
                    const u = e.target.value;
                    const d = new Date(loanForm.disbursement_date);
                    d.setDate(d.getDate() + (u === "days" ? 1 : 7));
                    setLoanForm({
                      ...loanForm,
                      repayment_unit: u,
                      first_collection_date: d.toISOString().slice(0, 10),
                      first_instalment_amount: u === "days" ? "500" : "3500",
                      subsequent_instalment_amount: u === "days" ? "500" : "3500",
                    });
                  }}
                  className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white"
                >
                  <option value="days">Daily (Days)</option>
                  <option value="weeks">Weekly (Weeks)</option>
                </select>
              </div>
            </div>

            {/* Live 85:15 & Auto-Duration Summary Strip */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 rounded-2xl bg-gpay-blueSoft/60 p-3.5 text-center">
              <div>
                <p className="text-[11px] text-slate-600">85% Cash Given</p>
                <p className="text-base font-bold text-gpay-blue tabular-nums">{formatINR(cashGiven)}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-600">15% Upfront Deducted</p>
                <p className="text-base font-bold text-slate-900 tabular-nums">{formatINR(upfrontAmt)}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-600">Total to Repay</p>
                <p className="text-base font-bold text-gpay-green tabular-nums">{formatINR(nominal)}</p>
              </div>
              <div>
                <p className="text-[11px] text-slate-600">Auto Duration</p>
                <p className="text-base font-bold text-slate-900 tabular-nums">
                  {autoDuration > 0 ? `${autoDuration} ${loanForm.repayment_unit === "days" ? "Days" : "Weeks"}` : "—"}
                </p>
                {autoCompletionStr && (
                  <p className="text-[10px] text-slate-500">Ends {formatDateIST(autoCompletionStr)}</p>
                )}
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Date Given *</label>
                <input type="date" required value={loanForm.disbursement_date} onChange={(e) => setLoanForm({ ...loanForm, disbursement_date: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">First Collection Date</label>
                <input type="date" value={loanForm.first_collection_date} onChange={(e) => setLoanForm({ ...loanForm, first_collection_date: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">1st Instalment (₹) *</label>
                <input type="number" step="0.01" min="1" required placeholder="e.g. 500" value={loanForm.first_instalment_amount} onChange={(e) => setLoanForm({ ...loanForm, first_instalment_amount: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Next Instalments (₹) *</label>
                <input type="number" step="0.01" min="1" required placeholder="e.g. 500" value={loanForm.subsequent_instalment_amount} onChange={(e) => setLoanForm({ ...loanForm, subsequent_instalment_amount: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <select value={loanForm.disbursement_method} onChange={(e) => setLoanForm({ ...loanForm, disbursement_method: e.target.value })} className="rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white">
                <option value="cash">Given in Cash</option>
                <option value="upi">Sent via UPI</option>
                <option value="bank_transfer">Bank Transfer</option>
              </select>
              <input placeholder="UPI / Bank Ref (optional)" value={loanForm.disbursement_reference} onChange={(e) => setLoanForm({ ...loanForm, disbursement_reference: e.target.value })} className="rounded-xl border border-gpay-border px-3 py-2 text-sm" />
              <input placeholder="Purpose (optional)" value={loanForm.purpose} onChange={(e) => setLoanForm({ ...loanForm, purpose: e.target.value })} className="rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>

            <div className="flex items-center justify-between pt-1">
              <button type="button" onClick={runPreview} className="inline-flex items-center gap-1.5 text-xs font-semibold text-gpay-blue hover:underline">
                <Calculator className="w-3.5 h-3.5" /> Preview Exact Dates & Completion Date
              </button>
              {preview && (
                <span className="text-xs font-semibold text-slate-700">
                  Completes on: <b className="text-gpay-green">{formatDateIST(preview.completion_date)}</b> ({preview.schedule.length} instalments)
                </span>
              )}
            </div>

            {preview && (
              <div className="max-h-40 overflow-y-auto rounded-2xl border border-gpay-border">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 text-slate-500 sticky top-0">
                    <tr>
                      <th className="px-3 py-1.5">#</th>
                      <th className="px-3 py-1.5">Due Date</th>
                      <th className="px-3 py-1.5 text-right">Amount Due</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {preview.schedule.map((r: any) => (
                      <tr key={r.instalment_number}>
                        <td className="px-3 py-1.5">{r.instalment_number}</td>
                        <td className="px-3 py-1.5">{formatDateIST(r.due_date)}</td>
                        <td className="px-3 py-1.5 text-right font-semibold tabular-nums">{formatINR(r.total_due)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-gpay-border">
            <button type="button" onClick={() => setShowIssue(false)} className="rounded-full border border-gpay-border px-5 py-2 text-sm font-medium">Cancel</button>
            <button type="submit" className="rounded-full bg-gpay-blue hover:bg-gpay-blueDark px-6 py-2 text-sm font-semibold text-white">
              Issue Loan & Generate Schedule
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
