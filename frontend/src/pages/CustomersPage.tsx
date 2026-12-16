import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { apiRequest } from "../api/client";
import { Avatar, EmptyState, LoadingSpinner, Modal, StatusBadge } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatINR } from "../utils/format";

const KYC_DOCS = [
  "Aadhaar Card",
  "PAN Card",
  "Driving Licence",
  "Bank Passbook",
  "Voter ID",
  "Passport",
];

export function CustomersPage() {
  const navigate = useNavigate();
  const { notify } = useToast();
  const [items, setItems] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [kycFilter, setKycFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [showAdd, setShowAdd] = useState(false);

  const [form, setForm] = useState({
    full_name: "",
    mobile_number: "",
    email: "",
    residential_address: "",
    occupation: "",
    monthly_income: "",
    emergency_contact_name: "",
    emergency_contact_phone: "",
    kyc_status: "verified",
    kyc_doc: "Aadhaar Card",
    kyc_notes: "Verified: Aadhaar Card",
  });

  const load = () => {
    setLoading(true);
    const params = new URLSearchParams({ page_size: "100" });
    if (search.trim()) params.set("search", search.trim());
    if (kycFilter) params.set("kyc_status", kycFilter);
    apiRequest(`/customers?${params.toString()}`)
      .then((res) => setItems(res.items || []))
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [kycFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await apiRequest("/customers", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          email: form.email || null,
          monthly_income: parseFloat(form.monthly_income || "0"),
        }),
      });
      notify(`Added ${created.full_name}`, "success");
      setShowAdd(false);
      navigate(`/customers/${created.id}`);
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Customers & KYC</h1>
          <p className="text-xs text-slate-500">Manage borrower profiles, identity documents, and loan histories.</p>
        </div>
        <button
          onClick={() => setShowAdd(true)}
          className="inline-flex items-center gap-2 rounded-full bg-gpay-blue hover:bg-gpay-blueDark text-white px-5 py-2.5 text-sm font-semibold"
        >
          <Plus className="w-4 h-4" /> Add Customer
        </button>
      </div>

      <div className="rounded-2xl bg-white border border-gpay-border p-3.5 shadow-soft flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            placeholder="Search by name, mobile or ID..."
            className="w-full rounded-full border border-gpay-border pl-9 pr-4 py-2 text-sm focus:border-gpay-blue focus:outline-none"
          />
        </div>
        <select value={kycFilter} onChange={(e) => setKycFilter(e.target.value)} className="rounded-full border border-gpay-border px-4 py-2 text-sm bg-white">
          <option value="">All KYC</option>
          <option value="verified">Verified</option>
          <option value="pending">Pending</option>
          <option value="documents_required">Docs Required</option>
        </select>
        <button onClick={load} className="rounded-full bg-slate-900 text-white px-4 py-2 text-sm font-semibold">Search</button>
      </div>

      {loading ? (
        <LoadingSpinner />
      ) : items.length === 0 ? (
        <EmptyState title="No customers yet" description="Add a customer to upload their KYC documents and issue an 85:15 loan." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {items.map((c) => (
            <button
              key={c.id}
              onClick={() => navigate(`/customers/${c.id}`)}
              className="text-left rounded-3xl bg-white border border-gpay-border p-4 shadow-soft hover:shadow-lift transition-shadow flex items-center justify-between gap-4"
            >
              <div className="flex items-center gap-3.5 min-w-0">
                <Avatar name={c.full_name} size="lg" />
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-bold text-slate-900 truncate">{c.full_name}</p>
                    <StatusBadge status={c.kyc_status} />
                  </div>
                  <p className="text-xs text-slate-500 mt-0.5">{c.mobile_number} · {c.customer_code}</p>
                  <p className="text-[11px] text-slate-400 mt-0.5">{c.active_loans_count} active loan(s)</p>
                </div>
              </div>
              <div className="text-right shrink-0">
                <p className="text-xs text-slate-500">Outstanding</p>
                <p className="text-sm font-bold text-slate-900 tabular-nums">{formatINR(c.total_outstanding)}</p>
              </div>
            </button>
          ))}
        </div>
      )}

      <Modal open={showAdd} onClose={() => setShowAdd(false)} title="Add Customer & KYC Details">
        <form onSubmit={handleCreate} className="space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="e.g. Varsha" className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Mobile Number *</label>
              <input required value={form.mobile_number} onChange={(e) => setForm({ ...form, mobile_number: e.target.value })} placeholder="+91..." className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Occupation</label>
              <input value={form.occupation} onChange={(e) => setForm({ ...form, occupation: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Monthly Income (₹)</label>
              <input type="number" min="0" value={form.monthly_income} onChange={(e) => setForm({ ...form, monthly_income: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">KYC Status</label>
              <select value={form.kyc_status} onChange={(e) => setForm({ ...form, kyc_status: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white">
                <option value="verified">Verified</option>
                <option value="pending">Pending</option>
                <option value="documents_required">Documents Required</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email (Optional)</label>
              <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Residential Address</label>
            <input value={form.residential_address} onChange={(e) => setForm({ ...form, residential_address: e.target.value })} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Verified ID Proof</label>
              <select
                value={form.kyc_doc}
                onChange={(e) => {
                  const doc = e.target.value;
                  setForm({
                    ...form,
                    kyc_doc: doc,
                    kyc_status: doc ? "verified" : "pending",
                    kyc_notes: doc ? `Verified: ${doc}` : "",
                  });
                }}
                className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm bg-white"
              >
                <option value="">Not verified yet (Pending)</option>
                {KYC_DOCS.map((d) => (
                  <option key={d} value={d}>{d} (Verified)</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Additional KYC Remark (Optional)</label>
              <input value={form.kyc_notes} onChange={(e) => setForm({ ...form, kyc_notes: e.target.value })} placeholder="Auto-filled on ID selection" className="w-full rounded-xl border border-gpay-border px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowAdd(false)} className="rounded-full border border-gpay-border px-4 py-2 text-sm">Cancel</button>
            <button type="submit" className="rounded-full bg-gpay-blue px-5 py-2 text-sm font-semibold text-white">Save Customer</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
