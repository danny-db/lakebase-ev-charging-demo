import React, { useEffect, useState } from "react";
import type { StationDetail, CreateReport, Report } from "../api/client";
import { fetchStation, submitReport } from "../api/client";

interface StationPanelProps {
  stationId: number;
  onClose: () => void;
}

const STATUS_COLORS: Record<string, string> = {
  available: "bg-green-500",
  in_use: "bg-blue-500",
  offline: "bg-red-500",
  maintenance: "bg-yellow-500",
};

const REPORT_TYPES = [
  { value: "broken", label: "Broken" },
  { value: "offline", label: "Offline" },
  { value: "wrong_info", label: "Wrong Info" },
  { value: "billing_issue", label: "Billing Issue" },
  { value: "other", label: "Other" },
];

const StationPanel: React.FC<StationPanelProps> = ({ stationId, onClose }) => {
  const [detail, setDetail] = useState<StationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [successMsg, setSuccessMsg] = useState("");

  // Report form state
  const [reporterName, setReporterName] = useState("");
  const [reportType, setReportType] = useState("broken");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState(3);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setLoading(true);
    fetchStation(stationId)
      .then((data) => setDetail(data))
      .catch((err) => console.error("Failed to fetch station detail:", err))
      .finally(() => setLoading(false));
  }, [stationId]);

  const handleSubmitReport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reporterName.trim() || !description.trim()) return;

    setSubmitting(true);
    try {
      const data: CreateReport = {
        station_id: stationId,
        reporter_name: reporterName.trim(),
        report_type: reportType,
        description: description.trim(),
        severity,
      };
      const newReport = await submitReport(data);

      // Add the new report to the detail
      if (detail) {
        setDetail({
          ...detail,
          reports: [newReport, ...detail.reports],
        });
      }

      // Reset form
      setReporterName("");
      setDescription("");
      setReportType("broken");
      setSeverity(3);

      // Show success
      setSuccessMsg("Report submitted successfully!");
      setTimeout(() => setSuccessMsg(""), 3000);
    } catch (err) {
      console.error("Failed to submit report:", err);
    } finally {
      setSubmitting(false);
    }
  };

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString("en-AU", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="fixed top-0 right-0 h-full w-[400px] bg-white shadow-2xl z-[1000] flex flex-col overflow-hidden">
      {/* Header */}
      <div className="flex items-start justify-between p-4 bg-slate-50 border-b">
        <div className="flex-1 min-w-0">
          {loading ? (
            <div className="text-slate-400">Loading...</div>
          ) : detail ? (
            <>
              <h2 className="text-lg font-bold text-slate-800 truncate">
                {detail.station.name}
              </h2>
              <p className="text-sm text-slate-500 mt-0.5">
                {detail.station.address}, {detail.station.suburb}
              </p>
            </>
          ) : (
            <div className="text-slate-400">Station not found</div>
          )}
        </div>
        <button
          onClick={onClose}
          className="ml-2 p-1 rounded hover:bg-slate-200 text-slate-500 hover:text-slate-800 transition-colors"
          aria-label="Close panel"
        >
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
            <path
              d="M6 6l8 8M14 6l-8 8"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-5">
        {loading && (
          <p className="text-center text-slate-400 py-8">Loading station details...</p>
        )}

        {!loading && detail && (
          <>
            {/* Station Info */}
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <span
                  className={`inline-block px-2 py-0.5 rounded text-xs font-semibold text-white ${
                    detail.station.charger_type === "DC" ? "bg-orange-500" : "bg-green-500"
                  }`}
                >
                  {detail.station.charger_type}
                </span>
                <span className="text-sm text-slate-600">
                  {detail.station.capacity_kw} kW &middot; {detail.station.num_connectors} connectors
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 text-sm">
                <div>
                  <span className="text-slate-400">Operator</span>
                  <p className="font-medium text-slate-700">{detail.station.operator}</p>
                </div>
                <div>
                  <span className="text-slate-400">State</span>
                  <p className="font-medium text-slate-700">
                    {detail.station.state} {detail.station.postcode}
                  </p>
                </div>
                <div>
                  <span className="text-slate-400">Cost</span>
                  <p className="font-medium text-slate-700">
                    {detail.station.is_free ? "Free" : detail.station.usage_cost}
                  </p>
                </div>
              </div>

              {/* Status badge */}
              {detail.status && (
                <div className="flex items-center gap-2 mt-2">
                  <span
                    className={`inline-block w-2.5 h-2.5 rounded-full ${
                      STATUS_COLORS[detail.status.status] || "bg-gray-400"
                    }`}
                  />
                  <span className="text-sm font-medium text-slate-700 capitalize">
                    {detail.status.status.replace("_", " ")}
                  </span>
                  <span className="text-xs text-slate-400">
                    &middot; {formatDate(detail.status.last_updated)}
                  </span>
                </div>
              )}
            </div>

            {/* Recent Reports */}
            <div>
              <h3 className="text-sm font-semibold text-slate-700 mb-2">
                Recent Reports ({detail.reports.length})
              </h3>
              {detail.reports.length === 0 ? (
                <p className="text-sm text-slate-400">No reports yet.</p>
              ) : (
                <div className="space-y-2 max-h-48 overflow-y-auto">
                  {detail.reports.map((report: Report) => (
                    <div
                      key={report.id}
                      className="bg-slate-50 rounded p-2 text-sm border border-slate-100"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-slate-700 capitalize">
                          {report.report_type.replace("_", " ")}
                        </span>
                        <span className="text-xs text-slate-400">
                          Severity: {report.severity}/5
                        </span>
                      </div>
                      <p className="text-slate-600 mt-0.5">{report.description}</p>
                      <p className="text-xs text-slate-400 mt-1">
                        {report.reporter_name} &middot; {formatDate(report.created_at)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Report Form */}
            <div>
              <h3 className="text-sm font-semibold text-slate-700 mb-2">
                Report an Issue
              </h3>

              {successMsg && (
                <div className="bg-green-50 text-green-700 text-sm px-3 py-2 rounded mb-2 border border-green-200">
                  {successMsg}
                </div>
              )}

              <form onSubmit={handleSubmitReport} className="space-y-3">
                <input
                  type="text"
                  placeholder="Your name"
                  value={reporterName}
                  onChange={(e) => setReporterName(e.target.value)}
                  required
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                />

                <select
                  value={reportType}
                  onChange={(e) => setReportType(e.target.value)}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  {REPORT_TYPES.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>

                <textarea
                  placeholder="Describe the issue..."
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  required
                  rows={3}
                  className="w-full rounded border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
                />

                <div>
                  <label className="text-xs text-slate-500 block mb-1">
                    Severity
                  </label>
                  <div className="flex gap-3">
                    {[1, 2, 3, 4, 5].map((val) => (
                      <label key={val} className="flex items-center gap-1 text-sm cursor-pointer">
                        <input
                          type="radio"
                          name="severity"
                          value={val}
                          checked={severity === val}
                          onChange={() => setSeverity(val)}
                          className="accent-blue-600"
                        />
                        {val}
                      </label>
                    ))}
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full bg-blue-600 text-white text-sm font-medium py-2 rounded hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  {submitting ? "Submitting..." : "Submit Report"}
                </button>
              </form>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default StationPanel;
