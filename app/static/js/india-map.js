/* India regional Y-haplogroup density on Leaflet.
   Uses circle markers at regional centroids sized/coloured by record density,
   fetched from /partials/region-density. Works fully offline (no GeoJSON needed). */
const REGION_CENTROIDS = {
  north:    [29.0, 77.5],
  south:    [12.5, 78.5],
  east:     [23.5, 86.0],
  west:     [21.5, 73.0],
  central:  [23.0, 80.0],
  northeast:[26.0, 93.0],
};

function tealShade(t) {
  // t in [0,1] -> dark steel to bright teal
  const lo = [30, 45, 69], hi = [0, 201, 167];
  const c = lo.map((v, i) => Math.round(v + (hi[i] - v) * t));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

async function initIndiaMap(containerId) {
  const el = document.getElementById(containerId);
  if (!el || typeof L === "undefined") return;
  const map = L.map(el, { zoomControl: false, attributionControl: false,
    dragging: true, scrollWheelZoom: false }).setView([22.5, 80.0], 4);
  // Dark canvas; no external tiles (privacy: nothing leaves the machine).
  el.style.background = "#0E1520";

  let data = {};
  try {
    const res = await fetch("/partials/region-density");
    data = await res.json();
  } catch (e) { data = {}; }

  const counts = Object.values(data).map((d) => d.count || 0);
  const max = Math.max(1, ...counts);
  Object.entries(REGION_CENTROIDS).forEach(([region, latlng]) => {
    const d = data[region] || { count: 0 };
    const t = (d.count || 0) / max;
    L.circleMarker(latlng, {
      radius: 14 + 22 * t, color: "#1E2D45", weight: 1,
      fillColor: tealShade(t), fillOpacity: 0.75,
    }).bindTooltip(`${region.toUpperCase()}: ${d.count || 0} records`,
      { permanent: false }).addTo(map);
  });
}
