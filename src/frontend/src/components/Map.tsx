import React, { useEffect, useRef } from "react";
import { MapContainer, TileLayer, useMap } from "react-leaflet";
import "leaflet.markercluster";
import L from "leaflet";
import type { Station } from "../api/client";

// --- Custom marker icons ---

function createCircleIcon(color: string): L.DivIcon {
  return L.divIcon({
    className: "",
    html: `<svg width="20" height="20" viewBox="0 0 20 20" xmlns="http://www.w3.org/2000/svg">
      <circle cx="10" cy="10" r="8" fill="${color}" stroke="white" stroke-width="2"/>
    </svg>`,
    iconSize: [20, 20],
    iconAnchor: [10, 10],
    popupAnchor: [0, -10],
  });
}

const AC_ICON = createCircleIcon("#22c55e");
const DC_ICON = createCircleIcon("#f97316");

// --- Marker cluster layer managed imperatively ---

interface ClusterLayerProps {
  stations: Station[];
  onSelect: (station: Station) => void;
}

const ClusterLayer: React.FC<ClusterLayerProps> = React.memo(
  ({ stations, onSelect }) => {
    const map = useMap();
    const clusterRef = useRef<L.MarkerClusterGroup | null>(null);

    useEffect(() => {
      // Create cluster group
      const cluster = L.markerClusterGroup({
        chunkedLoading: true,
        maxClusterRadius: 50,
        spiderfyOnMaxZoom: true,
        showCoverageOnHover: false,
      });

      clusterRef.current = cluster;

      // Create markers
      const markers = stations.map((station) => {
        const icon = station.charger_type === "DC" ? DC_ICON : AC_ICON;
        const marker = L.marker([station.lat, station.lng], { icon });

        marker.bindPopup(
          `<div style="min-width:150px">
            <strong>${station.name}</strong><br/>
            <span style="color:${station.charger_type === "DC" ? "#f97316" : "#22c55e"};font-weight:600">
              ${station.charger_type}
            </span> &middot; ${station.capacity_kw} kW<br/>
            <small>${station.operator}</small>
          </div>`
        );

        marker.on("click", () => {
          onSelect(station);
        });

        return marker;
      });

      cluster.addLayers(markers);
      map.addLayer(cluster);

      return () => {
        map.removeLayer(cluster);
      };
    }, [stations, onSelect, map]);

    return null;
  }
);

ClusterLayer.displayName = "ClusterLayer";

// --- Main Map component ---

interface MapProps {
  stations: Station[];
  onSelect: (station: Station) => void;
}

const StationMap: React.FC<MapProps> = React.memo(({ stations, onSelect }) => {
  return (
    <MapContainer
      center={[-25.5, 134.5]}
      zoom={4}
      className="leaflet-container"
      style={{ height: "100%", width: "100%" }}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ClusterLayer stations={stations} onSelect={onSelect} />
    </MapContainer>
  );
});

StationMap.displayName = "StationMap";

export default StationMap;
