import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Lock, Mail, UserCheck } from "lucide-react";
import { NovaLogo } from "../components/NovaLogo";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export function LoginPage() {
  const { needsSetup, login, setupOwner } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [submitting, setSubmitting] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // First-run setup fields
  const [fullName, setFullName] = useState("");
  const [businessName, setBusinessName] = useState("Nova 8515");
  const [phone, setPhone] = useState("");
  const [openingCapital, setOpeningCapital] = useState("");

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await login(email, password);
      notify("Signed in", "success");
      navigate("/overview");
    } catch (err: any) {
      notify(err.message || "Sign-in failed", "error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSetup = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await setupOwner({
        full_name: fullName,
        business_name: businessName,
        email,
        phone,
        password,
        initial_capital: parseFloat(openingCapital || "0"),
      });
      notify("Your Nova 8515 workspace is ready!", "success");
      navigate("/overview");
    } catch (err: any) {
      notify(err.message || "Setup failed", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-gpay-canvas p-4">
      <div className="w-full max-w-md bg-white rounded-3xl border border-gpay-border shadow-lift p-8">
        <div className="flex items-center gap-3 mb-6">
          <NovaLogo size={44} />
          <div>
            <h1 className="text-lg font-bold text-slate-900">Nova 8515</h1>
            <p className="text-xs text-slate-500">A New Way to Move Money</p>
          </div>
        </div>

        {needsSetup ? (
          <form onSubmit={handleSetup} className="space-y-3.5">
            <div className="mb-2">
              <h2 className="text-base font-bold text-slate-900">Set up your Owner Workspace</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Create your private admin account and optional opening capital. No demo data is preloaded.
              </p>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Your Full Name *</label>
              <input required value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Business Name</label>
                <input required value={businessName} onChange={(e) => setBusinessName(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
                <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91..." className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Admin Email *</label>
              <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Password (min 8 chars) *</label>
              <input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Opening Business Capital (₹)</label>
              <input type="number" min="0" step="0.01" placeholder="e.g. 500000" value={openingCapital} onChange={(e) => setOpeningCapital(e.target.value)} className="w-full rounded-xl border border-gpay-border px-3.5 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full flex items-center justify-center gap-2 rounded-full bg-gpay-blue hover:bg-gpay-blueDark text-white py-2.5 text-sm font-semibold transition-colors"
            >
              <UserCheck className="w-4 h-4" />
              {submitting ? "Creating workspace..." : "Create Admin Account"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleLogin} className="space-y-4">
            <div className="mb-1">
              <h2 className="text-base font-bold text-slate-900">Admin Sign In</h2>
              <p className="text-xs text-slate-500 mt-0.5">Access your Nova 8515 finance operations.</p>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="w-full rounded-xl border border-gpay-border pl-10 pr-4 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input type="password" required value={password} onChange={(e) => setPassword(e.target.value)} className="w-full rounded-xl border border-gpay-border pl-10 pr-4 py-2.5 text-sm focus:border-gpay-blue focus:outline-none" />
              </div>
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="w-full flex items-center justify-center gap-2 rounded-full bg-gpay-blue hover:bg-gpay-blueDark text-white py-2.5 text-sm font-semibold transition-colors"
            >
              {submitting ? "Signing in..." : "Sign In"}
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
