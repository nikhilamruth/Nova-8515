import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Download, Plus, Trash2, Upload } from "lucide-react";
import { apiRequest, downloadProtectedFile } from "../api/client";
import { Avatar, LoadingSpinner, Modal, StatusBadge } from "../components/UI";
import { useToast } from "../context/ToastContext";
import { formatDateIST, formatDateTimeIST, formatINR } from "../utils/format";

export function CustomerProfilePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { notify } = useToast();

  const [profile, setProfile] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [docType, setDocType] = useState("identity_proof");
  const [docMask, setDocMask] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [noteText, setNoteText] = useState("");
  const [showDelete, setShowDelete] = useState(false);

  const load = () => {
    setLoading(true);
    apiRequest(`/customers/${id}`)
      .then(setProfile)
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [id]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docFile) return;
    const fd = new FormData();
    fd.append("document_type", docType);
    fd.append("document_number_masked", docMask);
    fd.append("file", docFile);
    try {
      await apiRequest(`/customers/${id}/documents`, { method: "POST", body: fd });
      notify("Document uploaded", "success");
      setDocFile(null);
      setDocMask("");
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleKycToggle = async (newStatus: string) => {
    try {
      await apiRequest(`/customers/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ kyc_status: newStatus }),
      });
      notify(`KYC status set to ${newStatus}`, "success");
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteText.trim()) return;
    try {
      await apiRequest(`/customers/${id}/notes`, {
        method: "POST",
        body: JSON.stringify({ note_type: "internal_note", channel: "in_person", content: noteText }),
      });
      setNoteText("");
      load();
    } catch (err: any) {
      notify(err.message, "error");
    }
  };

  if (loading) return <LoadingSpinner />;
  if (!profile) return null;

  const { customer, documents, notes, loans, payments, outstanding_balance } = profile;

  return (
    <div className="space-y-6">
      <button onClick={() => navigate("/customers")} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Customers
      </button>

      <div className="rounded-3xl bg-white border border-gpay-border p-6 shadow-soft flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Avatar name={customer.full_name} size="lg" />
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl font-bold text-slate-900">{customer.full_name}</h1>
              <StatusBadge status={customer.kyc_status} />
            </div>
            <p className="text-xs text-slate-500 mt-0.5">{customer.customer_code} · {customer.mobile_number} · {customer.residential_address || "No address"}</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={customer.kyc_status}
            onChange={(e) => handleKycToggle(e.target.value)}
            className="rounded-full border border-gpay-border px-3.5 py-2 text-xs font-semibold bg-white"
          >
            <option value="verified">KYC: Verified</option>
            <option value="pending">KYC: Pending</option>
            <option value="documents_required">KYC: Docs Required</option>
            <option value="rejected">KYC: Rejected</option>
          </select>
          <button
            onClick={() => navigate(`/loans?issue=1&customer_id=${customer.id}`)}
            className="inline-flex items-center gap-1.5 rounded-full bg-gpay-blue px-4 py-2 text-xs font-semibold text-white"
          >
            <Plus className="w-3.5 h-3.5" /> Issue 85:15 Loan
          </button>
          <button
            onClick={() => setShowDelete(true)}
            title="Delete customer"
            className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-gpay-red hover:bg-gpay-redSoft"
          >
            <Trash2 className="w-3.5 h-3.5" /> Delete
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Documents & Notes */}
        <div className="space-y-6">
          <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Identity & KYC Documents</h3>
            <form onSubmit={handleUpload} className="space-y-2.5 mb-4 pb-4 border-b border-gpay-border">
              <select value={docType} onChange={(e) => setDocType(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3 py-2 text-xs bg-white">
                <option value="identity_proof">Identity Proof (Aadhaar / PAN)</option>
                <option value="address_proof">Address Proof</option>
                <option value="photograph">Photograph</option>
                <option value="other">Other Document</option>
              </select>
              <input value={docMask} onChange={(e) => setDocMask(e.target.value)} placeholder="Masked ID Ref (e.g. XXXX-1234)" className="w-full rounded-xl border border-gpay-border px-3 py-2 text-xs" />
              <input type="file" accept=".pdf,.png,.jpg,.jpeg,.webp" onChange={(e) => setDocFile(e.target.files?.[0] || null)} className="w-full text-xs" />
              <button type="submit" className="w-full inline-flex items-center justify-center gap-1.5 rounded-full bg-slate-900 text-white py-2 text-xs font-semibold">
                <Upload className="w-3.5 h-3.5" /> Upload Document
              </button>
            </form>
            <div className="space-y-2">
              {documents.length === 0 && <p className="text-xs text-slate-400">No documents uploaded.</p>}
              {documents.map((d: any) => (
                <div key={d.id} className="flex items-center justify-between rounded-2xl bg-slate-50 px-3 py-2.5 text-xs">
                  <div className="min-w-0">
                    <p className="font-semibold text-slate-800 truncate">{d.original_filename}</p>
                    <p className="text-[11px] text-slate-500">{d.document_type.replace("_", " ")} {d.document_number_masked ? `· ${d.document_number_masked}` : ""}</p>
                  </div>
                  <button onClick={() => downloadProtectedFile(`/customers/${id}/documents/${d.id}/download`, d.original_filename)} className="p-1.5 text-gpay-blue hover:bg-gpay-blueSoft rounded-full">
                    <Download className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Notes & Follow-Ups</h3>
            <form onSubmit={handleAddNote} className="flex gap-2 mb-3">
              <input value={noteText} onChange={(e) => setNoteText(e.target.value)} placeholder="Add private note..." className="flex-1 rounded-full border border-gpay-border px-3.5 py-1.5 text-xs" />
              <button type="submit" className="rounded-full bg-gpay-blue text-white px-4 py-1.5 text-xs font-semibold">Add</button>
            </form>
            <div className="space-y-2">
              {notes.map((n: any) => (
                <div key={n.id} className="rounded-2xl bg-slate-50 p-3 text-xs">
                  <p className="text-slate-800">{n.content}</p>
                  <p className="text-[10px] text-slate-400 mt-1">{formatDateTimeIST(n.created_at)}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Loans & Payments */}
        <div className="lg:col-span-2 space-y-6">
          <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-900">Loans</h3>
              <span className="text-xs font-semibold text-slate-600">Total Outstanding: {formatINR(outstanding_balance)}</span>
            </div>
            {loans.length === 0 ? (
              <p className="text-xs text-slate-500">No loans issued yet.</p>
            ) : (
              <div className="space-y-2.5">
                {loans.map((l: any) => (
                  <button
                    key={l.id}
                    onClick={() => navigate(`/loans/${l.id}`)}
                    className="w-full text-left rounded-2xl border border-gpay-border p-4 hover:bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-gpay-blue">{l.loan_account_number}</span>
                        <StatusBadge status={l.status} />
                      </div>
                      <p className="text-xs text-slate-500 mt-1">
                        85% Cash Given: <b>{formatINR(l.actual_disbursed_amount)}</b> · {l.duration_count} {l.repayment_unit} · Ends {formatDateIST(l.completion_date)}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-xs text-slate-500">Balance</p>
                      <p className="text-sm font-bold tabular-nums">{formatINR(l.total_outstanding)}</p>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-3xl bg-white border border-gpay-border p-5 shadow-soft">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">Payments History</h3>
            {payments.length === 0 ? (
              <p className="text-xs text-slate-500">No payments recorded yet.</p>
            ) : (
              <div className="space-y-2">
                {payments.map((p: any) => (
                  <div key={p.id} className="flex items-center justify-between rounded-2xl border border-slate-100 px-4 py-2.5 text-xs">
                    <div>
                      <p className="font-mono font-semibold text-slate-900">{p.receipt_number}</p>
                      <p className="text-[11px] text-slate-500">{formatDateTimeIST(p.payment_date)} · {p.payment_method.toUpperCase()}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-gpay-green tabular-nums">{formatINR(p.amount_received)}</span>
                      <button onClick={() => downloadProtectedFile(`/payments/${p.id}/receipt/download`, `${p.receipt_number}.pdf`)} className="text-gpay-blue font-semibold hover:underline">
                        Receipt
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <Modal open={showDelete} onClose={() => setShowDelete(false)} title={`Delete ${customer.full_name}?`}>
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            This will permanently remove <b>{customer.full_name}</b> ({customer.customer_code}) and any uploaded documents.
            Customers with existing loan or payment history cannot be deleted to preserve your financial audit trail.
          </p>
          <div className="flex justify-end gap-2">
            <button onClick={() => setShowDelete(false)} className="rounded-full border border-gpay-border px-4 py-2 text-sm">
              Cancel
            </button>
            <button
              onClick={async () => {
                try {
                  await apiRequest(`/customers/${id}`, { method: "DELETE" });
                  notify("Customer deleted", "success");
                  navigate("/customers");
                } catch (err: any) {
                  notify(err.message, "error");
                  setShowDelete(false);
                }
              }}
              className="rounded-full bg-gpay-red px-5 py-2 text-sm font-semibold text-white"
            >
              Confirm Delete
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
