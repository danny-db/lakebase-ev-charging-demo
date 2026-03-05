import React from "react";

interface FilterBarProps {
  state: string;
  chargerType: string;
  stationCount: number;
  onStateChange: (value: string) => void;
  onChargerTypeChange: (value: string) => void;
}

const STATES = ["All States", "NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT"];
const CHARGER_TYPES = ["All Types", "AC", "DC"];

const FilterBar: React.FC<FilterBarProps> = ({
  state,
  chargerType,
  stationCount,
  onStateChange,
  onChargerTypeChange,
}) => {
  return (
    <div className="flex items-center gap-4">
      <select
        value={state}
        onChange={(e) => onStateChange(e.target.value)}
        className="rounded bg-slate-700 px-3 py-1.5 text-sm text-white border border-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        {STATES.map((s) => (
          <option key={s} value={s === "All States" ? "" : s}>
            {s}
          </option>
        ))}
      </select>

      <select
        value={chargerType}
        onChange={(e) => onChargerTypeChange(e.target.value)}
        className="rounded bg-slate-700 px-3 py-1.5 text-sm text-white border border-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500"
      >
        {CHARGER_TYPES.map((t) => (
          <option key={t} value={t === "All Types" ? "" : t}>
            {t}
          </option>
        ))}
      </select>

      <span className="text-sm text-slate-300">
        Showing <span className="font-semibold text-white">{stationCount}</span> stations
      </span>
    </div>
  );
};

export default FilterBar;
