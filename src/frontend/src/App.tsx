import { useCallback, useEffect, useState } from "react";
import StationMap from "./components/Map";
import StationPanel from "./components/StationPanel";
import FilterBar from "./components/FilterBar";
import type { Station, Stats } from "./api/client";
import { fetchStations, fetchStats } from "./api/client";

function App() {
  const [stations, setStations] = useState<Station[]>([]);
  const [selectedStationId, setSelectedStationId] = useState<number | null>(null);
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);

  // Filters
  const [filterState, setFilterState] = useState("");
  const [filterChargerType, setFilterChargerType] = useState("");

  // Load stats on mount
  useEffect(() => {
    fetchStats()
      .then((data) => setStats(data))
      .catch((err) => console.error("Failed to fetch stats:", err));
  }, []);

  // Load stations when filters change
  useEffect(() => {
    setLoading(true);
    const params: { state?: string; charger_type?: string } = {};
    if (filterState) params.state = filterState;
    if (filterChargerType) params.charger_type = filterChargerType;

    fetchStations(params)
      .then((data) => setStations(data))
      .catch((err) => {
        console.error("Failed to fetch stations:", err);
        setStations([]);
      })
      .finally(() => setLoading(false));
  }, [filterState, filterChargerType]);

  const handleSelectStation = useCallback((station: Station) => {
    setSelectedStationId(station.id);
  }, []);

  const handleClosePanel = useCallback(() => {
    setSelectedStationId(null);
  }, []);

  return (
    <>
      {/* Top Bar */}
      <div className="bg-slate-800 text-white px-4 py-3 flex items-center justify-between gap-4 flex-wrap z-[500]">
        <div className="flex items-center gap-4">
          <h1 className="text-lg font-bold tracking-tight whitespace-nowrap">
            Charge Up Australia
          </h1>
          {stats && (
            <div className="hidden sm:flex items-center gap-3 text-sm text-slate-300">
              <span>
                <span className="font-semibold text-white">{stats.total_stations}</span> stations
              </span>
              <span className="text-slate-500">|</span>
              <span>
                <span className="text-green-400 font-semibold">
                  {stats.by_charger_type["AC"] ?? 0}
                </span>{" "}
                AC
              </span>
              <span>
                <span className="text-orange-400 font-semibold">
                  {stats.by_charger_type["DC"] ?? 0}
                </span>{" "}
                DC
              </span>
            </div>
          )}
        </div>

        <FilterBar
          state={filterState}
          chargerType={filterChargerType}
          stationCount={stations.length}
          onStateChange={setFilterState}
          onChargerTypeChange={setFilterChargerType}
        />
      </div>

      {/* Map Area */}
      <div className="relative flex-1">
        {loading && stations.length === 0 && (
          <div className="absolute inset-0 z-[400] flex items-center justify-center bg-white/80">
            <p className="text-slate-500 text-lg">Loading stations...</p>
          </div>
        )}

        {!loading && stations.length === 0 && (
          <div className="absolute top-4 left-1/2 -translate-x-1/2 z-[400] bg-yellow-50 border border-yellow-200 text-yellow-800 px-4 py-2 rounded shadow-sm text-sm">
            No stations found. Try adjusting your filters or check that the API is running.
          </div>
        )}

        <StationMap stations={stations} onSelect={handleSelectStation} />

        {/* Station Detail Panel */}
        {selectedStationId !== null && (
          <StationPanel stationId={selectedStationId} onClose={handleClosePanel} />
        )}
      </div>
    </>
  );
}

export default App;
