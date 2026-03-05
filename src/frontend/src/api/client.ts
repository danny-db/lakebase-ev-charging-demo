// --- Type Interfaces ---

export interface Station {
  id: number;
  name: string;
  address: string;
  suburb: string;
  state: string;
  postcode: string;
  lat: number;
  lng: number;
  operator: string;
  charger_type: string;
  capacity_kw: number;
  num_connectors: number;
  is_free: boolean;
  usage_cost: string;
  distance_m?: number;
}

export interface Report {
  id: number;
  station_id: number;
  station_name?: string;
  reporter_name: string;
  report_type: string;
  description: string;
  severity: number;
  created_at: string;
}

export interface StationStatus {
  station_id: number;
  status: string;
  last_updated: string;
  updated_by: string;
}

export interface StationDetail {
  station: Station;
  reports: Report[];
  status: StationStatus | null;
}

export interface CreateReport {
  station_id: number;
  reporter_name: string;
  report_type: string;
  description: string;
  severity: number;
}

export interface Stats {
  total_stations: number;
  by_state: Record<string, number>;
  by_charger_type: Record<string, number>;
  total_reports: number;
  recent_reports: Report[];
}

// --- API Functions ---

const BASE = "/api";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text}`);
  }
  return res.json();
}

export async function fetchStations(params?: {
  state?: string;
  charger_type?: string;
  operator?: string;
}): Promise<Station[]> {
  const searchParams = new URLSearchParams();
  if (params?.state) searchParams.set("state", params.state);
  if (params?.charger_type) searchParams.set("charger_type", params.charger_type);
  if (params?.operator) searchParams.set("operator", params.operator);

  const qs = searchParams.toString();
  const url = `${BASE}/stations${qs ? `?${qs}` : ""}`;
  return request<Station[]>(url);
}

export async function fetchNearbyStations(
  lat: number,
  lng: number,
  radiusKm?: number
): Promise<Station[]> {
  const searchParams = new URLSearchParams({
    lat: lat.toString(),
    lng: lng.toString(),
  });
  if (radiusKm !== undefined) searchParams.set("radius_km", radiusKm.toString());
  return request<Station[]>(`${BASE}/stations/nearby?${searchParams}`);
}

export async function fetchStation(id: number): Promise<StationDetail> {
  return request<StationDetail>(`${BASE}/stations/${id}`);
}

export async function submitReport(data: CreateReport): Promise<Report> {
  return request<Report>(`${BASE}/reports`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export async function fetchStats(): Promise<Stats> {
  return request<Stats>(`${BASE}/stats`);
}
