import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  CalendarClock,
  Landmark,
  LayoutGrid,
  LogOut,
  Menu,
  Search,
  Settings,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { formatDateIST, formatINR, statusPill } from "../utils/format";
import { NovaLogo } from "./NovaLogo";

const NAV_ITEMS = [
  { to: "/overview", label: "Overview", icon: <LayoutGrid className="w-[18px] h-[18px]" /> },
  { to: "/customers", label: "Customers", icon: <Users className="w-[18px] h-[18px]" /> },
  { to: "/loans", label: "Loans", icon: <Landmark className="w-[18px] h-[18px]" /> },
  { to: "/collections", label: "Collections", icon: <CalendarClock className="w-[18px] h-[18px]" /> },
  { to: "/capital", label: "Capital & Ledger", icon: <Wallet className="w-[18px] h-[18px]" /> },
  { to: "/reports", label: "Reports", icon: <BarChart3 className="w-[18px] h-[18px]" /> },
  { to: "/settings", label: "Settings", icon: <Settings className="w-[18px] h-[18px]" /> },
];

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const [alertsOpen, setAlertsOpen] = useState(false);
  const [alerts, setAlerts] = useState<{ urgent_count: number; items: any[] }>({ urgent_count: 0, items: [] });

  const [query, setQuery] = useState("");
  const [searchRes, setSearchRes] = useState<any | null>(null);

  useEffect(() => {
    apiRequest<{ urgent_count: number; items: any[] }>("/alerts/due-dates")
      .then(setAlerts)
      .catch(() => {});
  }, []);

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) {
      setSearchRes(null);
      return;
    }
    const t = setTimeout(() => {
      apiRequest(`/search?q=${encodeURIComponent(q)}`)
        .then(setSearchRes)
        .catch(() => setSearchRes(null));
    }, 220);
    return () => clearTimeout(t);
  }, [query]);

  const Rail = () => (
    <div className="flex h-full flex-col bg-white border-r border-gpay-border">
      <div className="px-5 py-5 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <NovaLogo size={38} />
          <div>
            <p className="text-sm font-bold text-slate-900 tracking-tight">{user?.business_name || "Nova 8515"}</p>
            <p className="text-[11px] text-slate-500">A New Way to Move Money</p>
          </div>
        </div>
        <button className="lg:hidden text-slate-400" onClick={() => setMobileOpen(false)}>
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-2 space-y-1">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-full px-4 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-gpay-blueSoft text-gpay-blue font-semibold"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`
            }
          >
            {item.icon}
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-gpay-border flex items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-slate-900 truncate">{user?.full_name}</p>
          <p className="text-[11px] text-slate-500 truncate">{user?.email}</p>
        </div>
        <button
          onClick={() => {
            logout();
            navigate("/login");
          }}
          title="Sign out"
          className="rounded-full p-2 text-slate-400 hover:bg-slate-100 hover:text-gpay-red"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-gpay-canvas">
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">
        <Rail />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 z-50 h-full">
            <Rail />
          </div>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 bg-white/95 backdrop-blur border-b border-gpay-border px-4 sm:px-6 py-3">
          <div className="flex items-center justify-between gap-4 max-w-6xl mx-auto">
            <div className="flex items-center gap-3 flex-1 max-w-lg relative">
              <button onClick={() => setMobileOpen(true)} className="lg:hidden rounded-full p-2 text-slate-600 hover:bg-slate-100">
                <Menu className="w-5 h-5" />
              </button>
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search people, phone, loan # or receipt..."
                  className="w-full rounded-full border border-gpay-border bg-gpay-canvas pl-10 pr-4 py-2 text-sm focus:bg-white focus:border-gpay-blue focus:outline-none"
                />
                {searchRes && (
                  <div className="absolute left-0 right-0 mt-2 rounded-2xl bg-white shadow-lift border border-gpay-border p-3 z-50 max-h-80 overflow-y-auto space-y-2">
                    {searchRes.customers?.map((c: any) => (
                      <button
                        key={`c-${c.id}`}
                        onClick={() => {
                          setQuery("");
                          setSearchRes(null);
                          navigate(`/customers/${c.id}`);
                        }}
                        className="w-full text-left px-3 py-2 rounded-xl hover:bg-slate-50 text-sm flex justify-between"
                      >
                        <span className="font-medium">{c.name}</span>
                        <span className="text-xs text-slate-500">{c.phone}</span>
                      </button>
                    ))}
                    {searchRes.loans?.map((l: any) => (
                      <button
                        key={`l-${l.id}`}
                        onClick={() => {
                          setQuery("");
                          setSearchRes(null);
                          navigate(`/loans/${l.id}`);
                        }}
                        className="w-full text-left px-3 py-2 rounded-xl hover:bg-slate-50 text-sm flex justify-between"
                      >
                        <span className="font-mono font-semibold text-gpay-blue">{l.loan_account_number}</span>
                        <span className="text-xs text-slate-500">{l.customer_name}</span>
                      </button>
                    ))}
                    {!searchRes.customers?.length && !searchRes.loans?.length && !searchRes.payments?.length && (
                      <p className="text-xs text-slate-500 px-2 py-1">No matching records.</p>
                    )}
                  </div>
                )}
              </div>
            </div>

            <div className="relative">
              <button
                onClick={() => setAlertsOpen(!alertsOpen)}
                className="relative rounded-full border border-gpay-border bg-white p-2.5 text-slate-600 hover:bg-slate-50"
                title="Due Date Alerts"
              >
                <Bell className="w-4 h-4" />
                {alerts.urgent_count > 0 && (
                  <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-gpay-red text-[10px] font-bold text-white flex items-center justify-center">
                    {alerts.urgent_count}
                  </span>
                )}
              </button>

              {alertsOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl bg-white shadow-lift border border-gpay-border p-4 z-50">
                  <div className="flex items-center justify-between mb-3">
                    <h4 className="text-sm font-semibold text-slate-900">Due Date Alerts</h4>
                    <button onClick={() => setAlertsOpen(false)} className="text-xs text-slate-400 hover:text-slate-700">
                      Close
                    </button>
                  </div>
                  <div className="space-y-2 max-h-80 overflow-y-auto">
                    {alerts.items.length === 0 ? (
                      <p className="text-xs text-slate-500 py-4 text-center">No upcoming due dates yet.</p>
                    ) : (
                      alerts.items.slice(0, 12).map((a) => (
                        <button
                          key={a.instalment_id}
                          onClick={() => {
                            setAlertsOpen(false);
                            navigate(`/loans/${a.loan_id}`);
                          }}
                          className="w-full text-left rounded-xl border border-slate-100 p-2.5 hover:bg-slate-50 flex items-center justify-between gap-2"
                        >
                          <div className="min-w-0">
                            <p className="text-xs font-semibold text-slate-900 truncate">
                              {a.customer_name} · #{a.instalment_number}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {a.loan_account_number} · {formatDateIST(a.due_date)}
                            </p>
                          </div>
                          <div className="text-right shrink-0">
                            <p className="text-xs font-bold tabular-nums">{formatINR(a.amount_due)}</p>
                            <span className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold ${statusPill(a.urgency)}`}>
                              {a.label}
                            </span>
                          </div>
                        </button>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
