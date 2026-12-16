import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet } from "lucide-react";
import { apiRequest, downloadProtectedFile } from "../api/client";
import { LoadingSpinner } from "../components/UI";
import { useToast } from "../context/ToastContext";

export function ReportsPage() {
  const { notify } = useToast();
  const [catalog, setCatalog] = useState<any[]>([]);
  const [selected, setSelected] = useState("daily_collection");
  const [report, setReport] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/reports/catalog").then(setCatalog).catch((e) => notify(e.message, "error"));
  }, []);

  useEffect(() => {
    setLoading(true);
    apiRequest(`/reports/${selected}`)
      .then(setReport)
      .catch((e) => notify(e.message, "error"))
      .finally(() => setLoading(false));
  }, [selected]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Reports & Exports</h1>
          <p className="text-xs text-slate-500">Live database reports ready to export as PDF or Excel.</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => downloadProtectedFile(`/reports/${selected}/export/pdf`, `nova8515_${selected}.pdf`)}
            className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
          >
            <Download className="w-3.5 h-3.5" /> PDF
          </button>
          <button
            onClick={() => downloadProtectedFile(`/reports/${selected}/export/excel`, `nova8515_${selected}.xlsx`)}
            className="inline-flex items-center gap-1.5 rounded-full bg-gpay-green px-4 py-2 text-xs font-semibold text-white"
          >
            <FileSpreadsheet className="w-3.5 h-3.5" /> Excel
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-3 space-y-1.5">
          {catalog.map((c) => (
            <button
              key={c.type}
              onClick={() => setSelected(c.type)}
              className={`w-full text-left rounded-2xl px-4 py-2.5 text-xs font-semibold transition-colors ${
                selected === c.type
                  ? "bg-gpay-blueSoft text-gpay-blue"
                  : "bg-white border border-gpay-border text-slate-700 hover:bg-slate-50"
              }`}
            >
              {c.title}
            </button>
          ))}
        </div>

        <div className="lg:col-span-9 rounded-3xl bg-white border border-gpay-border shadow-soft overflow-hidden">
          {loading ? (
            <LoadingSpinner />
          ) : report ? (
            <>
              <div className="px-5 py-4 border-b border-gpay-border flex justify-between items-center">
                <h3 className="text-sm font-semibold text-slate-900">{report.title}</h3>
                <span className="text-xs text-slate-500">{report.rows.length} rows</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-gpay-border uppercase text-slate-500">
                    <tr>
                      {report.headers.map((h: string) => (
                        <th key={h} className="px-4 py-3">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {report.rows.length === 0 ? (
                      <tr>
                        <td colSpan={report.headers.length} className="px-4 py-8 text-center text-slate-500">
                          No records found.
                        </td>
                      </tr>
                    ) : (
                      report.rows.map((row: any[], i: number) => (
                        <tr key={i}>
                          {row.map((cell, j) => (
                            <td key={j} className="px-4 py-2.5 tabular-nums">{String(cell)}</td>
                          ))}
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
