(function () {
  "use strict";

  const DASH = window.HCMC_DASH;
  const SITE = window.HCMC_DATA;
  if (!DASH || !SITE) return;

  // Property tuple schema:
  // 0:id, 1:addr, 2:dist_i, 3:is_front, 4:lat, 5:lon, 6:dt, 7:tien_m2,
  // 8:pred_m2, 9:pct_diff, 10:cbd_km, 11:cbd_min, 12:cbd_spd, 13:circuity,
  // 14:park400, 15:edu5m, 16:cho1k, 17:st1k, 18:hc1k, 19:cult1k,
  // 20:tong_gia_tr, 21:so_tang, 22:so_pn, 23:walk_park_m, 24:cbd_asym_m
  const ALL_PROPS = DASH.props || [];
  const ALL_AMENS = DASH.amenities || [];
  const DISTS = DASH.districts || [];
  const DIST_GEOJSON = DASH.district_geojson || { type: "FeatureCollection", features: [] };

  // Distinct vibrant colors for multi-district boundary comparison
  const DIST_COLORS = [
    "#2563eb", "#e0562b", "#0f766e", "#7c3aed", "#d97706", "#db2777",
    "#0284c7", "#16a34a", "#dc2626", "#4f46e5", "#ca8a04", "#0891b2",
    "#9333ea", "#ea580c", "#059669", "#be123c", "#1d4ed8", "#b45309",
    "#0d9488", "#6d28d9", "#c2410c", "#15803d"
  ];

  const AMEN_META = {
    park: { label: "Công viên", color: "#16a34a" },
    education: { label: "Giáo dục", color: "#2563eb" },
    traditional_market: { label: "Chợ truyền thống", color: "#dc2626" },
    modern_retail: { label: "Bán lẻ hiện đại (ST/TTTM)", color: "#0284c7" },
    healthcare: { label: "Y tế (BV & TYT)", color: "#9333ea" },
    culture_tourism: { label: "Văn hóa – Du lịch", color: "#d97706" },
  };

  // Pre-count listings per district for sidebar badges
  const DIST_TOTAL_COUNTS = new Array(DISTS.length).fill(0);
  ALL_PROPS.forEach((r) => {
    DIST_TOTAL_COUNTS[r[2]]++;
  });

  // Formatting utilities
  function fmt(v, d = 1) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "--";
    return Number(v).toLocaleString("vi-VN", {
      minimumFractionDigits: d,
      maximumFractionDigits: d,
    });
  }

  function fmtSigned(v, d = 1, suffix = "%") {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "--";
    const n = Number(v);
    return `${n >= 0 ? "+" : ""}${fmt(n, d)}${suffix}`;
  }

  function median(arr) {
    if (!arr || !arr.length) return NaN;
    const s = [...arr].sort((a, b) => a - b);
    const m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }

  function pricePointColor(p) {
    if (p < 110) return "#16a34a";
    if (p < 200) return "#0284c7";
    if (p < 350) return "#f59e0b";
    return "#dc2626";
  }

  function hexMedianColor(p) {
    if (p < 100) return "#22c55e";
    if (p < 150) return "#14b8a6";
    if (p < 220) return "#0284c7";
    if (p < 320) return "#f97316";
    return "#dc2626";
  }

  // Chart.js Global Defaults (Bond CRM Aesthetic)
  if (window.Chart) {
    window.Chart.defaults.font.family = '"Be Vietnam Pro", "Plus Jakarta Sans", sans-serif';
    window.Chart.defaults.color = "#6f757e";
    window.Chart.defaults.plugins.tooltip.backgroundColor = "#111315";
    window.Chart.defaults.plugins.tooltip.titleColor = "#ffffff";
    window.Chart.defaults.plugins.tooltip.bodyColor = "#e5e7eb";
    window.Chart.defaults.plugins.tooltip.padding = 10;
    window.Chart.defaults.plugins.tooltip.cornerRadius = 10;
  }

  // Application State
  const state = {
    activePage: "p1",
    selectedDists: new Set(), // Empty = All 22 districts ("Toàn TP.HCM")
    distSearchQuery: "",
    selectedType: "ALL", // 'ALL' | 'frontage' | 'alley'
    activeAmenities: new Set(["park"]),
    mapMode: "points", // 'points' | 'density' | 'hexmedian'
    activeCurves: new Set(["park", "traditional_market", "modern_retail"]),
    segRadii: {
      park: "hybrid",
      education: "hybrid",
      traditional_market: "hybrid",
      modern_retail: "hybrid",
      healthcare: "hybrid",
      culture_tourism: "hybrid",
    },
    filtered: ALL_PROPS,
    charts: {},
    cbdAnimRaf: null,
    mapEngine: null, // 'maplibre' | 'leaflet'
    mlMap: null,
    mlReady: false,
    mlDistMarkers: [],
    lfMap: null,
    lfLayers: {},
  };

  function destroyChart(key) {
    if (state.charts[key]) {
      state.charts[key].destroy();
      delete state.charts[key];
    }
  }

  // =========================================================
  // SPATIAL HEXBIN GENERATOR (~480m radius hexagons for Median Price Map)
  // =========================================================
  function buildSpatialHexbins(props, radiusM = 480) {
    const lat0 = 10.776;
    const lon0 = 106.695;
    const mPerLat = 110600.0;
    const mPerLon = 111320.0 * Math.cos((lat0 * Math.PI) / 180.0);
    const SQRT3 = Math.sqrt(3);

    const bins = new Map();

    props.forEach((r) => {
      const x = (r[5] - lon0) * mPerLon;
      const y = (r[4] - lat0) * mPerLat;

      // Pointy-top pixel-to-axial hex conversion
      const qf = ((SQRT3 / 3) * x - (1 / 3) * y) / radiusM;
      const rf = ((2 / 3) * y) / radiusM;
      const sf = -qf - rf;

      let qi = Math.round(qf);
      let ri = Math.round(rf);
      let si = Math.round(sf);
      const qDiff = Math.abs(qi - qf);
      const rDiff = Math.abs(ri - rf);
      const sDiff = Math.abs(si - sf);
      if (qDiff > rDiff && qDiff > sDiff) qi = -ri - si;
      else if (rDiff > sDiff) ri = -qi - si;

      const key = `${qi}:${ri}`;
      let cell = bins.get(key);
      if (!cell) {
        cell = { qi, ri, prices: [], preds: [], mt: 0 };
        bins.set(key, cell);
      }
      cell.prices.push(r[7]);
      cell.preds.push(r[8]);
      if (r[3] === 1) cell.mt++;
    });

    const features = [];
    const drawR = radiusM * 0.96; // subtle crisp gap between cells
    bins.forEach((cell) => {
      const cx = radiusM * SQRT3 * (cell.qi + cell.ri / 2);
      const cy = radiusM * 1.5 * cell.ri;
      const ring = [];
      for (let k = 0; k < 6; k++) {
        const angle = (Math.PI / 180) * (60 * k - 30);
        const vx = cx + drawR * Math.cos(angle);
        const vy = cy + drawR * Math.sin(angle);
        ring.push([
          Number((lon0 + vx / mPerLon).toFixed(5)),
          Number((lat0 + vy / mPerLat).toFixed(5)),
        ]);
      }
      ring.push(ring[0]);

      const medP = median(cell.prices);
      const medPred = median(cell.preds);
      features.push({
        type: "Feature",
        properties: {
          count: cell.prices.length,
          medPrice: Number(medP.toFixed(1)),
          medPred: Number(medPred.toFixed(1)),
          mtCount: cell.mt,
          color: hexMedianColor(medP),
          cLon: Number((lon0 + cx / mPerLon).toFixed(5)),
          cLat: Number((lat0 + cy / mPerLat).toFixed(5)),
        },
        geometry: {
          type: "Polygon",
          coordinates: [ring],
        },
      });
    });

    return { type: "FeatureCollection", features };
  }

  // =========================================================
  // EXACT FRISCH-WAUGH-LOVELL (FWL) OLS SOLVER IN JAVASCRIPT
  // =========================================================
  function solveLinearSystem(A, b) {
    const n = b.length;
    const M = A.map((row, i) => [...row, b[i]]);
    for (let col = 0; col < n; col++) {
      let maxRow = col;
      for (let r = col + 1; r < n; r++) {
        if (Math.abs(M[r][col]) > Math.abs(M[maxRow][col])) maxRow = r;
      }
      [M[col], M[maxRow]] = [M[maxRow], M[col]];
      const pivot = M[col][col];
      if (Math.abs(pivot) < 1e-12) continue;
      for (let j = col; j <= n; j++) M[col][j] /= pivot;
      for (let r = 0; r < n; r++) {
        if (r === col) continue;
        const factor = M[r][col];
        for (let j = col; j <= n; j++) M[r][j] -= factor * M[col][j];
      }
    }
    return M.map((row) => row[n]);
  }

  function invertMatrix(A) {
    const n = A.length;
    const M = A.map((row, i) => {
      const id = new Array(n).fill(0);
      id[i] = 1;
      return [...row, ...id];
    });
    for (let col = 0; col < n; col++) {
      let maxRow = col;
      for (let r = col + 1; r < n; r++) {
        if (Math.abs(M[r][col]) > Math.abs(M[maxRow][col])) maxRow = r;
      }
      [M[col], M[maxRow]] = [M[maxRow], M[col]];
      const pivot = M[col][col];
      if (Math.abs(pivot) < 1e-12) continue;
      for (let j = col; j < 2 * n; j++) M[col][j] /= pivot;
      for (let r = 0; r < n; r++) {
        if (r === col) continue;
        const factor = M[r][col];
        for (let j = col; j < 2 * n; j++) M[r][j] -= factor * M[col][j];
      }
    }
    return M.map((row) => row.slice(n));
  }

  function normalTwoSidedP(z) {
    const az = Math.abs(z);
    // Abramowitz & Stegun 7.1.26 erfc approximation
    const t = 1 / (1 + 0.2316419 * az);
    const d = 0.3989422804014327 * Math.exp((-az * az) / 2);
    const prob =
      d *
      t *
      (0.31938153 +
        t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return Math.min(1, Math.max(0, 2 * prob));
  }

  function solveSegmentOLS(segKey, radiiMap) {
    const fwl = SITE.segment_fwl;
    if (!fwl) return null;
    const mat = fwl[segKey];
    const cmap = fwl.col_map;
    const amenOrder = fwl.amenities.map((a) => a.key);
    const idxs = [0, 1, ...amenOrder.map((k) => cmap[k][radiiMap[k] || "hybrid"])];

    const k = idxs.length;
    const subXtX = Array.from({ length: k }, (_, i) =>
      Array.from({ length: k }, (__, j) => mat.XtX[idxs[i]][idxs[j]])
    );
    const subXty = idxs.map((i) => mat.Xty[i]);

    const beta = solveLinearSystem(subXtX, subXty);
    const invXtX = invertMatrix(subXtX);

    let bXty = 0;
    for (let i = 0; i < k; i++) bXty += beta[i] * subXty[i];
    const rss = Math.max(1e-9, mat.yty - bXty);
    const dfResid = mat.n_obs - mat.rank_z - k;
    const s2 = rss / dfResid;
    const r2 = 1 - rss / mat.tss;

    const se = invXtX.map((row, i) => Math.sqrt(Math.max(0, row[i] * s2)));
    const ln2 = Math.log(2);

    const results = {};
    const keys = ["cbd_km", "cbd_spd", ...amenOrder];
    keys.forEach((name, i) => {
      const mult = i === 1 ? 1.0 : ln2;
      const b = beta[i];
      const s = se[i];
      results[name] = {
        beta: b,
        se: s,
        pct: (Math.exp(b * mult) - 1) * 100,
        ciLo: (Math.exp((b - 1.96 * s) * mult) - 1) * 100,
        ciHi: (Math.exp((b + 1.96 * s) * mult) - 1) * 100,
        p: normalTwoSidedP(b / (s || 1e-9)),
      };
    });

    return { r2, n: mat.n_obs, vars: results };
  }

  // =========================================================
  // SIDEBAR FILTER RENDERING (Districts + Type + Amenities)
  // =========================================================
  function renderDistrictChecklist() {
    const listEl = document.getElementById("districtCheckList");
    if (!listEl) return;
    const q = state.distSearchQuery.trim().toLowerCase();

    // Sort districts by listing count descending so busiest districts sit on top
    const indices = DISTS.map((name, i) => ({ i, name, cnt: DIST_TOTAL_COUNTS[i] })).sort(
      (a, b) => b.cnt - a.cnt
    );

    const visible = q
      ? indices.filter((d) => d.name.toLowerCase().includes(q))
      : indices;

    listEl.innerHTML = visible
      .map((d) => {
        const isChecked = state.selectedDists.has(d.i);
        const col = DIST_COLORS[d.i % DIST_COLORS.length];
        return `<label class="dist-row ${isChecked ? "checked" : ""}">
          <span class="dist-row-left">
            <input type="checkbox" data-dist-i="${d.i}" ${isChecked ? "checked" : ""} />
            <i class="dist-swatch" style="background:${col};opacity:${isChecked || state.selectedDists.size === 0 ? 1 : 0.35};"></i>
            <span class="dist-name" title="${d.name}">${d.name}</span>
          </span>
          <span class="dist-cnt">${d.cnt}</span>
        </label>`;
      })
      .join("");

    listEl.querySelectorAll("input[data-dist-i]").forEach((cb) => {
      cb.addEventListener("change", () => {
        const di = parseInt(cb.getAttribute("data-dist-i"), 10);
        if (cb.checked) state.selectedDists.add(di);
        else state.selectedDists.delete(di);
        if (state.selectedDists.size === DISTS.length) {
          // Selecting all 22 is equivalent to Whole HCMC
          state.selectedDists.clear();
        }
        renderDistrictChecklist();
        applyFilters(true);
      });
    });

    const badge = document.getElementById("distCountBadge");
    if (badge) {
      const selCount = state.selectedDists.size;
      badge.textContent = selCount === 0 ? "Toàn TP (22)" : `Đã chọn ${selCount}`;
      badge.classList.toggle("filtered", selCount > 0);
    }
  }

  function renderAmenityChecklist() {
    const host = document.getElementById("amenityCheckList");
    if (!host) return;
    host.innerHTML = DASH.amenity_groups
      .map((g, gi) => {
        const checked = state.activeAmenities.has(g.key);
        const col = (AMEN_META[g.key] && AMEN_META[g.key].color) || g.color;
        return `<label class="amen-row">
          <span class="amen-row-left">
            <input type="checkbox" data-amen-gi="${gi}" ${checked ? "checked" : ""} />
            <i class="amen-dot" style="background:${col};"></i>
            <span class="dist-name">${g.label}</span>
          </span>
        </label>`;
      })
      .join("");

    host.querySelectorAll("input[data-amen-gi]").forEach((cb) => {
      cb.addEventListener("change", () => {
        const gi = parseInt(cb.getAttribute("data-amen-gi"), 10);
        const key = DASH.amenity_groups[gi].key;
        if (cb.checked) state.activeAmenities.add(key);
        else state.activeAmenities.delete(key);
        updateAmenToggleBtnLabel();
        syncMapLayers(false);
      });
    });
    updateAmenToggleBtnLabel();
  }

  function updateAmenToggleBtnLabel() {
    const btn = document.getElementById("btnToggleAllAmen");
    if (!btn) return;
    btn.textContent =
      state.activeAmenities.size === DASH.amenity_groups.length ? "Tắt hết" : "Bật hết";
  }

  function renderSelectedDistrictChips() {
    const bar = document.getElementById("selectedDistrictChips");
    if (!bar) return;
    if (state.selectedDists.size === 0) {
      bar.hidden = true;
      bar.innerHTML = "";
      return;
    }
    bar.hidden = false;
    const sorted = Array.from(state.selectedDists).sort((a, b) => a - b);
    bar.innerHTML = sorted
      .map((di) => {
        const col = DIST_COLORS[di % DIST_COLORS.length];
        return `<span class="dist-tag-chip" style="border-color:${col};background:${col}14;">
          <i class="dist-swatch" style="background:${col};"></i>
          <span>${DISTS[di]}</span>
          <button class="dist-tag-remove" type="button" data-rm-dist="${di}" title="Bỏ quận này">×</button>
        </span>`;
      })
      .join("");

    bar.querySelectorAll("button[data-rm-dist]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const di = parseInt(btn.getAttribute("data-rm-dist"), 10);
        state.selectedDists.delete(di);
        renderDistrictChecklist();
        applyFilters(true);
      });
    });
  }

  // =========================================================
  // MAP ENGINE: MAPLIBRE WEBGL + LEAFLET FALLBACK FOR FILE://
  // =========================================================
  function canUseMapLibre() {
    if (!window.maplibregl) return false;
    try {
      const blob = new Blob(["self.onmessage=function(){}"], { type: "application/javascript" });
      const url = URL.createObjectURL(blob);
      const w = new Worker(url);
      w.terminate();
      URL.revokeObjectURL(url);
      const c = document.createElement("canvas");
      return Boolean(c.getContext("webgl") || c.getContext("experimental-webgl"));
    } catch (_e) {
      return false;
    }
  }

  function initMap() {
    if (canUseMapLibre()) {
      state.mapEngine = "maplibre";
      const map = new window.maplibregl.Map({
        container: "hcmcMap",
        style: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
        center: [106.695, 10.776],
        zoom: 11.2,
        attributionControl: true,
      });
      map.addControl(new window.maplibregl.NavigationControl({ showCompass: false }), "top-right");
      state.mlMap = map;

      map.on("load", () => {
        state.mlReady = true;
        setupMapLibreSourcesAndLayers();
        syncMapLayers(false);
      });

      map.on("error", (ev) => {
        if (!state.mlReady && ev && ev.error) {
          try {
            map.remove();
          } catch (_err) {}
          state.mlMap = null;
          initLeafletFallback();
        }
      });
    } else {
      initLeafletFallback();
    }
  }

  function initLeafletFallback() {
    if (!window.L) return;
    state.mapEngine = "leaflet";
    document.getElementById("hcmcMap").innerHTML = "";
    const lmap = window.L.map("hcmcMap", { preferCanvas: true }).setView([10.776, 106.695], 11);
    window.L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO",
      subdomains: "abcd",
      maxZoom: 19,
    }).addTo(lmap);

    state.lfLayers.districts = window.L.layerGroup().addTo(lmap);
    state.lfLayers.hexbins = window.L.layerGroup().addTo(lmap);
    state.lfLayers.points = window.L.layerGroup().addTo(lmap);
    state.lfLayers.amens = window.L.layerGroup().addTo(lmap);

    window.L.circleMarker([10.7725, 106.698], {
      radius: 7,
      color: "#ffffff",
      weight: 2,
      fillColor: "#111315",
      fillOpacity: 1,
    })
      .bindPopup("<strong>CBD Quận 1 — Chợ Bến Thành</strong>")
      .addTo(lmap);

    state.lfMap = lmap;
    syncMapLayers(false);
  }

  function buildPropPopup(r) {
    return `<div style="font-size:12.5px;line-height:1.5;min-width:225px;">
      <div style="font-weight:800;color:#111315;margin-bottom:2px;">${r[0]} · ${r[3] ? "Nhà mặt tiền" : "Nhà hẻm"}</div>
      <div style="color:#6f757e;font-size:11.8px;margin-bottom:6px;">${r[1]} (${DISTS[r[2]]})</div>
      <div>Giá chào: <strong>${fmt(r[7], 1)} tr/m²</strong> (${fmt(r[6], 0)} m²)</div>
      <div>Dự đoán Hybrid: <strong>${fmt(r[8], 1)} tr/m²</strong> (<strong style="color:${r[9] < 15 ? "#0f766e" : "#dc2626"};">${fmtSigned(r[9], 1)}</strong>)</div>
      <div style="margin-top:5px;padding-top:5px;border-top:1px solid rgba(17,19,21,0.08);font-size:11.5px;color:#3c4047;">
        Về CBD Q.1: <strong>${fmt(r[11], 1)} phút</strong> (${fmt(r[10], 1)} km)<br/>
        CV ≤ 400m: <strong>${r[14] ? "Có" : "Không"}</strong> · GD 5p: <strong>${r[15]}</strong> · Chợ 1km: <strong>${r[16]}</strong>
      </div>
    </div>`;
  }

  function setupMapLibreSourcesAndLayers() {
    const map = state.mlMap;
    if (!map) return;

    // 1. District Polygons Source (Base outlines + Selected highlighted fills & borders)
    map.addSource("districts-src", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
    map.addLayer({
      id: "districts-fill",
      type: "fill",
      source: "districts-src",
      paint: {
        "fill-color": ["get", "color"],
        "fill-opacity": ["case", ["==", ["get", "selected"], 1], 0.14, 0.0],
      },
    });
    map.addLayer({
      id: "districts-line",
      type: "line",
      source: "districts-src",
      paint: {
        "line-color": ["case", ["==", ["get", "selected"], 1], ["get", "color"], "rgba(17,19,21,0.18)"],
        "line-width": ["case", ["==", ["get", "selected"], 1], 2.6, 0.9],
      },
    });

    // 2. Spatial Hexbin Median Price Layer (~480m translucent honeycomb)
    map.addSource("hexbin-src", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
    map.addLayer({
      id: "hexbin-fill",
      type: "fill",
      source: "hexbin-src",
      layout: { visibility: "none" },
      paint: {
        "fill-color": ["get", "color"],
        "fill-opacity": 0.56,
      },
    });
    map.addLayer({
      id: "hexbin-line",
      type: "line",
      source: "hexbin-src",
      layout: { visibility: "none" },
      paint: {
        "line-color": "rgba(255,255,255,0.75)",
        "line-width": 0.9,
      },
    });

    // 3. Properties Source (shared by Heatmap Density & Individual Points)
    map.addSource("props-src", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });

    // Mode 2: Multi-Spectral Listing Density Heatmap (zoom-invariant peak calibration across z=9.5..15)
    map.addLayer({
      id: "props-heatmap",
      type: "heatmap",
      source: "props-src",
      layout: { visibility: "none" },
      paint: {
        "heatmap-weight": ["get", "hweight"],
        "heatmap-intensity": [
          "interpolate",
          ["exponential", 1.8],
          ["zoom"],
          9.5, 0.25,
          11.2, 0.58,
          13.0, 2.35,
          14.8, 6.2
        ],
        "heatmap-radius": [
          "interpolate",
          ["linear"],
          ["zoom"],
          9.5, 7,
          11.2, 15.5,
          13.0, 25,
          14.8, 36
        ],
        "heatmap-opacity": 0.82,
        "heatmap-color": [
          "interpolate",
          ["linear"],
          ["heatmap-density"],
          0, "rgba(37, 99, 235, 0)",
          0.05, "rgba(59, 130, 246, 0.34)",
          0.16, "rgba(6, 182, 212, 0.52)",
          0.30, "rgba(16, 185, 129, 0.64)",
          0.46, "rgba(163, 230, 53, 0.74)",
          0.62, "rgba(250, 204, 21, 0.82)",
          0.78, "rgba(249, 115, 22, 0.88)",
          0.91, "rgba(225, 29, 72, 0.93)",
          1.0, "rgba(127, 29, 29, 0.97)"
        ],
      },
    });

    // Mode 1: Individual Property Dots (scaled gently so they don't blot out the basemap at overview zoom)
    map.addLayer({
      id: "props-points",
      type: "circle",
      source: "props-src",
      paint: {
        "circle-radius": [
          "interpolate",
          ["linear"],
          ["zoom"],
          10, ["case", ["==", ["get", "front"], 1], 2.3, 1.8],
          12.5, ["case", ["==", ["get", "front"], 1], 3.5, 2.7],
          15, ["case", ["==", ["get", "front"], 1], 6.4, 5.0]
        ],
        "circle-color": ["get", "color"],
        "circle-opacity": 0.74,
        "circle-stroke-width": 0.45,
        "circle-stroke-color": "#ffffff",
      },
    });

    // 4. Amenities Layer
    map.addSource("amens-src", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
    map.addLayer({
      id: "amens-points",
      type: "circle",
      source: "amens-src",
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, 3.6, 14, 5.8],
        "circle-color": ["get", "color"],
        "circle-stroke-width": 1.2,
        "circle-stroke-color": "#111315",
        "circle-opacity": 0.94,
      },
    });

    // 5. CBD Marker (Chợ Bến Thành)
    map.addSource("cbd-src", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: [
          {
            type: "Feature",
            properties: {},
            geometry: { type: "Point", coordinates: [106.698, 10.7725] },
          },
        ],
      },
    });
    map.addLayer({
      id: "cbd-marker",
      type: "circle",
      source: "cbd-src",
      paint: {
        "circle-radius": 7.5,
        "circle-color": "#111315",
        "circle-stroke-width": 2.5,
        "circle-stroke-color": "#c8f169",
      },
    });

    // Click Popups
    map.on("click", "props-points", (e) => {
      if (state.mapMode !== "points" || !e.features || !e.features.length) return;
      const idx = e.features[0].properties.idx;
      const r = ALL_PROPS[idx];
      if (!r) return;
      new window.maplibregl.Popup({ closeButton: true, maxWidth: "300px" })
        .setLngLat([r[5], r[4]])
        .setHTML(buildPropPopup(r))
        .addTo(map);
    });

    map.on("click", "hexbin-fill", (e) => {
      if (state.mapMode !== "hexmedian" || !e.features || !e.features.length) return;
      const p = e.features[0].properties;
      new window.maplibregl.Popup({ closeButton: true, maxWidth: "280px" })
        .setLngLat(e.lngLat)
        .setHTML(
          `<div style="font-size:12.5px;line-height:1.5;">
            <div style="font-weight:800;color:#111315;margin-bottom:3px;">Ô lưới khu vực (~500 m)</div>
            <div>Đơn giá chào trung vị: <strong>${fmt(p.medPrice, 1)} tr/m²</strong></div>
            <div>Định giá Hybrid trung vị: <strong>${fmt(p.medPred, 1)} tr/m²</strong></div>
            <div style="color:#6f757e;margin-top:3px;">Số lượng: <strong>${p.count} căn</strong> (${p.mtCount} mặt tiền)</div>
          </div>`
        )
        .addTo(map);
    });

    map.on("click", "amens-points", (e) => {
      if (!e.features || !e.features.length) return;
      const p = e.features[0].properties;
      new window.maplibregl.Popup({ closeButton: true })
        .setLngLat(e.lngLat)
        .setHTML(`<div style="font-size:12.5px;"><strong>${p.name}</strong><div style="color:#6f757e;">${p.group}</div></div>`)
        .addTo(map);
    });

    ["props-points", "hexbin-fill", "amens-points"].forEach((lid) => {
      map.on("mouseenter", lid, () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", lid, () => {
        map.getCanvas().style.cursor = "";
      });
    });
  }

  function updateMapLegend() {
    const el = document.getElementById("mapLegendBar");
    if (!el) return;

    if (state.mapMode === "points") {
      el.innerHTML = `
        <strong>Đơn giá từng căn:</strong>
        <span class="leg-item"><i class="leg-swatch round" style="background:#16a34a;"></i> &lt; 110 tr/m²</span>
        <span class="leg-item"><i class="leg-swatch round" style="background:#0284c7;"></i> 110–200 tr/m²</span>
        <span class="leg-item"><i class="leg-swatch round" style="background:#f59e0b;"></i> 200–350 tr/m²</span>
        <span class="leg-item"><i class="leg-swatch round" style="background:#dc2626;"></i> &gt; 350 tr/m²</span>
        <span class="leg-item"><i class="leg-swatch round" style="background:#111315;border:2px solid #c8f169;"></i> Tâm CBD Q.1</span>
      `;
    } else if (state.mapMode === "density") {
      el.innerHTML = `
        <strong>Phổ nhiệt mật độ tin rao:</strong>
        <span class="leg-item">Thưa <i class="leg-gradient" style="background:linear-gradient(90deg, #3b82f6, #06b6d4, #10b981, #a3e635, #facc15, #f97316, #e11d48, #7f1d1d);"></i> Rất dày</span>
        <span style="color:#6f757e;">(Xanh dương → Ngọc → Lục → Vàng → Cam → Đỏ thẫm tại tâm nóng)</span>
        <span class="leg-item"><i class="leg-swatch round" style="background:#111315;border:2px solid #c8f169;"></i> Tâm CBD Q.1</span>
      `;
    } else {
      el.innerHTML = `
        <strong>Trung vị giá ô lục giác (~500 m, bấm ô để xem chi tiết):</strong>
        <span class="leg-item"><i class="leg-swatch" style="background:#22c55e;"></i> &lt; 100 tr/m²</span>
        <span class="leg-item"><i class="leg-swatch" style="background:#14b8a6;"></i> 100–150</span>
        <span class="leg-item"><i class="leg-swatch" style="background:#0284c7;"></i> 150–220</span>
        <span class="leg-item"><i class="leg-swatch" style="background:#f97316;"></i> 220–320</span>
        <span class="leg-item"><i class="leg-swatch" style="background:#dc2626;"></i> &gt; 320 tr/m²</span>
        <span class="leg-item"><i class="leg-swatch round" style="background:#111315;border:2px solid #c8f169;"></i> Tâm CBD Q.1</span>
      `;
    }
  }

  function syncMapLayers(fitSelection = false) {
    updateMapLegend();
    renderSelectedDistrictChips();
    const hasDistFilter = state.selectedDists.size > 0;

    // Prepare District Polygon features with active highlight flags & colors
    const distFeatures = (DIST_GEOJSON.features || []).map((f) => {
      const di = f.properties.dist_i;
      const isSel = hasDistFilter && state.selectedDists.has(di);
      const col = DIST_COLORS[di % DIST_COLORS.length];
      return {
        type: "Feature",
        properties: {
          ...f.properties,
          selected: isSel ? 1 : 0,
          color: col,
        },
        geometry: f.geometry,
      };
    });

    const labelFeatures = distFeatures
      .filter((f) => f.properties.selected === 1)
      .map((f) => ({
        type: "Feature",
        properties: {
          name: f.properties.quan_huyen,
          color: f.properties.color,
        },
        geometry: {
          type: "Point",
          coordinates: [f.properties.c_lon, f.properties.c_lat],
        },
      }));

    const hexCollection =
      state.mapMode === "hexmedian"
        ? buildSpatialHexbins(state.filtered, 480)
        : { type: "FeatureCollection", features: [] };

    if (state.mapEngine === "maplibre" && state.mlMap && state.mlReady) {
      const map = state.mlMap;

      map.getSource("districts-src").setData({
        type: "FeatureCollection",
        features: distFeatures,
      });

      // Render crisp HTML pill labels for selected districts (100% Vietnamese diacritic safe)
      state.mlDistMarkers.forEach((m) => m.remove());
      state.mlDistMarkers = [];
      labelFeatures.forEach((lf) => {
        const el = document.createElement("div");
        el.style.cssText = `background:rgba(255,255,255,0.92);border:1.5px solid ${lf.properties.color};color:${lf.properties.color};font-family:"Plus Jakarta Sans","Be Vietnam Pro",sans-serif;font-size:11px;font-weight:800;padding:2px 8px;border-radius:999px;box-shadow:0 2px 6px rgba(0,0,0,0.12);pointer-events:none;white-space:nowrap;`;
        el.textContent = lf.properties.name;
        const mk = new window.maplibregl.Marker({ element: el, anchor: "center" })
          .setLngLat(lf.geometry.coordinates)
          .addTo(map);
        state.mlDistMarkers.push(mk);
      });

      const idxMap = new Map();
      ALL_PROPS.forEach((p, idx) => idxMap.set(p[0], idx));

      // Auto-calibrate heatmap point weight so full-city (7,114) hits full blue->green->yellow->orange->ruby spectrum at default zoom 11.2
      const nCur = Math.max(40, state.filtered.length);
      const heatWeight = Math.min(0.42, Math.max(0.085, 0.102 * Math.pow(7114 / nCur, 0.42)));

      map.getSource("props-src").setData({
        type: "FeatureCollection",
        features: state.filtered.map((r) => ({
          type: "Feature",
          properties: {
            idx: idxMap.get(r[0]),
            front: r[3],
            color: pricePointColor(r[7]),
            hweight: heatWeight,
          },
          geometry: { type: "Point", coordinates: [r[5], r[4]] },
        })),
      });

      map.getSource("hexbin-src").setData(hexCollection);

      // Toggle visibility of the 3 map modes cleanly
      map.setLayoutProperty(
        "props-points",
        "visibility",
        state.mapMode === "points" ? "visible" : "none"
      );
      map.setLayoutProperty(
        "props-heatmap",
        "visibility",
        state.mapMode === "density" ? "visible" : "none"
      );
      map.setLayoutProperty(
        "hexbin-fill",
        "visibility",
        state.mapMode === "hexmedian" ? "visible" : "none"
      );
      map.setLayoutProperty(
        "hexbin-line",
        "visibility",
        state.mapMode === "hexmedian" ? "visible" : "none"
      );

      // Amenities filtered by selected districts (if any) & active checkboxes
      const amenFeats = [];
      ALL_AMENS.forEach((a) => {
        const g = DASH.amenity_groups[a[1]];
        if (!g || !state.activeAmenities.has(g.key)) return;
        if (hasDistFilter && !state.selectedDists.has(a[4])) return;
        amenFeats.push({
          type: "Feature",
          properties: {
            name: a[0],
            group: g.label,
            color: (AMEN_META[g.key] && AMEN_META[g.key].color) || g.color,
          },
          geometry: { type: "Point", coordinates: [a[3], a[2]] },
        });
      });
      map.getSource("amens-src").setData({
        type: "FeatureCollection",
        features: amenFeats,
      });

      if (fitSelection) {
        fitMapToActiveSelection(distFeatures);
      }
    } else if (state.mapEngine === "leaflet" && state.lfMap) {
      const L = window.L;
      const renderer = L.canvas({ padding: 0.5 });
      state.lfLayers.districts.clearLayers();
      state.lfLayers.hexbins.clearLayers();
      state.lfLayers.points.clearLayers();
      state.lfLayers.amens.clearLayers();

      distFeatures.forEach((f) => {
        const isSel = f.properties.selected === 1;
        L.geoJSON(f, {
          style: {
            color: isSel ? f.properties.color : "rgba(17,19,21,0.18)",
            weight: isSel ? 2.5 : 0.9,
            fillColor: f.properties.color,
            fillOpacity: isSel ? 0.14 : 0.0,
          },
        }).addTo(state.lfLayers.districts);
      });

      if (state.mapMode === "points") {
        state.filtered.forEach((r) => {
          L.circleMarker([r[4], r[5]], {
            renderer,
            radius: r[3] ? 3.5 : 2.7,
            color: "#ffffff",
            weight: 0.4,
            fillColor: pricePointColor(r[7]),
            fillOpacity: 0.74,
          })
            .bindPopup(buildPropPopup(r))
            .addTo(state.lfLayers.points);
        });
      } else if (state.mapMode === "density") {
        const densBins = buildSpatialHexbins(state.filtered, 380);
        const maxCnt = Math.max(1, ...densBins.features.map((f) => f.properties.count));
        densBins.features.forEach((f) => {
          const ratio = Math.min(1, f.properties.count / (maxCnt * 0.78));
          const col =
            ratio < 0.14
              ? "#3b82f6"
              : ratio < 0.28
              ? "#06b6d4"
              : ratio < 0.44
              ? "#10b981"
              : ratio < 0.60
              ? "#a3e635"
              : ratio < 0.76
              ? "#facc15"
              : ratio < 0.90
              ? "#f97316"
              : "#dc2626";
          L.geoJSON(f, {
            style: {
              color: "transparent",
              weight: 0,
              fillColor: col,
              fillOpacity: 0.28 + ratio * 0.52,
            },
          })
            .bindPopup(`<strong>Mật độ ô (~380 m):</strong> ${f.properties.count} tin rao`)
            .addTo(state.lfLayers.hexbins);
        });
      } else {
        hexCollection.features.forEach((f) => {
          const p = f.properties;
          L.geoJSON(f, {
            style: {
              color: "rgba(255,255,255,0.75)",
              weight: 0.9,
              fillColor: p.color,
              fillOpacity: 0.56,
            },
          })
            .bindPopup(
              `<strong>Ô khu vực (~500 m)</strong><br/>Trung vị giá chào: <b>${fmt(p.medPrice, 1)} tr/m²</b><br/>Số lượng: ${p.count} căn`
            )
            .addTo(state.lfLayers.hexbins);
        });
      }

      ALL_AMENS.forEach((a) => {
        const g = DASH.amenity_groups[a[1]];
        if (!g || !state.activeAmenities.has(g.key)) return;
        if (hasDistFilter && !state.selectedDists.has(a[4])) return;
        L.circleMarker([a[2], a[3]], {
          renderer,
          radius: 4.3,
          color: "#111315",
          weight: 1.0,
          fillColor: (AMEN_META[g.key] && AMEN_META[g.key].color) || g.color,
          fillOpacity: 0.92,
        })
          .bindPopup(`<strong>${a[0]}</strong><br/>${g.label}`)
          .addTo(state.lfLayers.amens);
      });

      if (fitSelection) {
        fitMapToActiveSelection(distFeatures);
      }
    }
  }

  function fitMapToActiveSelection(distFeatures) {
    if (state.selectedDists.size === 0) {
      if (state.mapEngine === "maplibre" && state.mlMap && state.mlReady) {
        state.mlMap.flyTo({ center: [106.695, 10.776], zoom: 11.2, duration: 550 });
      } else if (state.mapEngine === "leaflet" && state.lfMap) {
        state.lfMap.setView([10.776, 106.695], 11);
      }
      return;
    }

    let minLon = 999, minLat = 999, maxLon = -999, maxLat = -999;
    const selPolys = distFeatures.filter((f) => f.properties.selected === 1);
    selPolys.forEach((f) => {
      const coords =
        f.geometry.type === "Polygon"
          ? [f.geometry.coordinates]
          : f.geometry.coordinates;
      coords.forEach((poly) => {
        poly[0].forEach(([lon, lat]) => {
          if (lon < minLon) minLon = lon;
          if (lon > maxLon) maxLon = lon;
          if (lat < minLat) minLat = lat;
          if (lat > maxLat) maxLat = lat;
        });
      });
    });

    if (minLon > maxLon && state.filtered.length) {
      state.filtered.forEach((r) => {
        if (r[5] < minLon) minLon = r[5];
        if (r[5] > maxLon) maxLon = r[5];
        if (r[4] < minLat) minLat = r[4];
        if (r[4] > maxLat) maxLat = r[4];
      });
    }
    if (minLon > maxLon) return;

    if (state.mapEngine === "maplibre" && state.mlMap && state.mlReady) {
      state.mlMap.fitBounds(
        [
          [minLon, minLat],
          [maxLon, maxLat],
        ],
        { padding: 38, maxZoom: 14.2, duration: 600 }
      );
    } else if (state.mapEngine === "leaflet" && state.lfMap) {
      state.lfMap.fitBounds(
        [
          [minLat, minLon],
          [maxLat, maxLon],
        ],
        { padding: [30, 30], maxZoom: 14 }
      );
    }
  }

  // =========================================================
  // FILTERING & KPI / SUMMARY UPDATES
  // =========================================================
  function applyFilters(fitMap = false) {
    const hasDist = state.selectedDists.size > 0;
    const tv = state.selectedType;

    state.filtered = ALL_PROPS.filter((r) => {
      if (hasDist && !state.selectedDists.has(r[2])) return false;
      if (tv === "frontage" && r[3] !== 1) return false;
      if (tv === "alley" && r[3] !== 0) return false;
      return true;
    });

    updateFilterStatusChrome();
    updatePage1KPIs();
    updatePage2InlineSummary();

    if (state.activePage === "p1") {
      renderPage1(fitMap);
    } else {
      // On Page 2, ONLY the CBD Travel-Time Scatter depends on District & Type filters.
      // Do NOT re-render or re-animate the 2 global econometric charts when filters change!
      renderPage2CbdScatter();
    }
  }

  function updateFilterStatusChrome() {
    const hasDist = state.selectedDists.size > 0;
    const hasType = state.selectedType !== "ALL";
    const anyFilter = hasDist || hasType;

    const distTxt = !hasDist
      ? "Toàn TP.HCM (22 quận, huyện)"
      : state.selectedDists.size <= 2
      ? Array.from(state.selectedDists)
          .map((i) => DISTS[i])
          .join(", ")
      : `${state.selectedDists.size} quận, huyện đã chọn`;

    const typeTxt =
      state.selectedType === "frontage"
        ? "Nhà mặt tiền"
        : state.selectedType === "alley"
        ? "Nhà hẻm"
        : "Tất cả loại hình";

    const pill = document.getElementById("activeFilterSummaryPill");
    if (pill) pill.textContent = `${distTxt} · ${typeTxt}`;

    const topReset = document.getElementById("btnTopReset");
    if (topReset) topReset.hidden = !anyFilter;

    const miniReset = document.getElementById("btnResetAll");
    if (miniReset) miniReset.classList.toggle("has-active", anyFilter);

    const intro = document.getElementById("p1IntroSub");
    if (intro) {
      const medP = median(state.filtered.map((r) => r[7]));
      intro.innerHTML = `${distTxt} · ${typeTxt} · <strong>${state.filtered.length.toLocaleString("vi-VN")} căn</strong> (trung vị <strong>${state.filtered.length ? fmt(medP, 1) + " tr/m²" : "--"}</strong>)`;
    }
  }

  // Mini SVG Sparkline Helpers for the 3 Bond CRM KPI Cards
  function drawBarSparkline(svgId, values, highlightIdx = -1) {
    const svg = document.getElementById(svgId);
    if (!svg || !values.length) return;
    const maxV = Math.max(1, ...values);
    const w = 84;
    const h = 28;
    const gap = 3;
    const bw = (w - gap * (values.length - 1)) / values.length;
    svg.innerHTML = values
      .map((v, i) => {
        const bh = Math.max(3, Math.round((v / maxV) * (h - 4)));
        const x = (i * (bw + gap)).toFixed(1);
        const y = h - bh;
        const fill = i === highlightIdx ? "#84cc16" : "#111315";
        const op = i === highlightIdx ? "1" : "0.22";
        return `<rect x="${x}" y="${y}" width="${bw.toFixed(1)}" height="${bh}" rx="2" fill="${fill}" fill-opacity="${op}" />`;
      })
      .join("");
  }

  function drawLineSparkline(svgId, values) {
    const svg = document.getElementById(svgId);
    if (!svg || values.length < 2) return;
    const maxV = Math.max(1, ...values);
    const minV = Math.min(...values);
    const span = Math.max(1, maxV - minV);
    const w = 84;
    const h = 28;
    const pts = values.map((v, i) => {
      const x = (i / (values.length - 1)) * (w - 4) + 2;
      const y = h - 4 - ((v - minV) / span) * (h - 8);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const areaPts = `2,${h - 2} ${pts.join(" ")} ${w - 2},${h - 2}`;
    svg.innerHTML = `
      <polygon points="${areaPts}" fill="#c8f169" fill-opacity="0.45" />
      <polyline points="${pts.join(" ")}" fill="none" stroke="#111315" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
    `;
  }

  function updatePage1KPIs() {
    const arr = state.filtered;
    const n = arr.length;
    const nMt = arr.filter((r) => r[3] === 1).length;
    const nHm = n - nMt;
    const pctMt = n ? (100 * nMt) / n : 0;

    // KPI 1: Tổng số căn
    document.getElementById("kpi1Val").textContent = `${n.toLocaleString("vi-VN")} căn`;
    document.getElementById("kpi1Badge").textContent = n
      ? state.selectedType === "alley"
        ? "100% Nhà hẻm"
        : `${fmt(pctMt, 1)}% Mặt tiền`
      : "0 căn";
    document.getElementById("kpi1Sub").textContent = `Mặt tiền: ${nMt.toLocaleString("vi-VN")} · Hẻm: ${nHm.toLocaleString("vi-VN")}`;
    drawBarSparkline("kpi1Spark", [nHm, nMt], nMt >= nHm ? 1 : 0);

    // KPI 2: Đơn giá chào trung vị
    const medPrice = median(arr.map((r) => r[7]));
    const medPred = median(arr.map((r) => r[8]));
    const medArea = median(arr.map((r) => r[6]));
    const medMt = median(arr.filter((r) => r[3] === 1).map((r) => r[7]));
    const medHm = median(arr.filter((r) => r[3] === 0).map((r) => r[7]));

    document.getElementById("kpi2Val").textContent = n ? `${fmt(medPrice, 1)} tr/m²` : "--";
    document.getElementById("kpi2Badge").textContent =
      !Number.isNaN(medMt) && !Number.isNaN(medHm) && medHm > 0
        ? `MT gấp ${fmt(medMt / medHm, 2)}× Hẻm`
        : n
        ? `Dự đoán: ${fmt(medPred, 1)}`
        : "--";
    document.getElementById("kpi2Sub").textContent = n
      ? `Trung vị DT: ${fmt(medArea, 0)} m² · Mô hình: ${fmt(medPred, 1)} tr/m²`
      : "Không có dữ liệu khớp";

    const bins = [0, 80, 120, 160, 220, 300, 450, 99999];
    const histCounts = new Array(7).fill(0);
    arr.forEach((r) => {
      for (let i = 0; i < 7; i++) {
        if (r[7] >= bins[i] && r[7] < bins[i + 1]) {
          histCounts[i]++;
          break;
        }
      }
    });
    drawLineSparkline("kpi2Spark", histCounts);

    // KPI 3: Quận có nhiều căn rao giá hợp lý nhất (pct_diff < +15%: gồm Giá tốt <= -15% & Sát giá -15%..+15%)
    const byD = new Map();
    arr.forEach((r) => {
      let g = byD.get(r[2]);
      if (!g) {
        g = { di: r[2], total: 0, reasonable: 0, bargain: 0 };
        byD.set(r[2], g);
      }
      g.total++;
      if (r[9] < 15) g.reasonable++;
      if (r[9] <= -15) g.bargain++;
    });

    const rankedFair = Array.from(byD.values()).sort(
      (a, b) => b.reasonable - a.reasonable || b.reasonable / b.total - a.reasonable / a.total
    );

    if (rankedFair.length > 0) {
      const top = rankedFair[0];
      const sharePct = (100 * top.reasonable) / Math.max(1, top.total);
      document.getElementById("kpi3Val").textContent = DISTS[top.di];
      document.getElementById("kpi3Badge").textContent = `${top.reasonable.toLocaleString("vi-VN")} căn hợp lý`;
      document.getElementById("kpi3Sub").textContent = `Chiếm ${fmt(sharePct, 1)}% quận (${top.bargain.toLocaleString("vi-VN")} căn thấp ≥ 15%)`;
      const top5Counts = rankedFair.slice(0, 6).map((x) => x.reasonable);
      drawBarSparkline("kpi3Spark", top5Counts, 0);
    } else {
      document.getElementById("kpi3Val").textContent = "--";
      document.getElementById("kpi3Badge").textContent = "--";
      document.getElementById("kpi3Sub").textContent = "Chưa có dữ liệu";
    }
  }

  function updatePage2InlineSummary() {
    const n = state.filtered.length;
    const medP = median(state.filtered.map((r) => r[7]));
    const cEl = document.getElementById("p2InlineCount");
    const mEl = document.getElementById("p2InlineMedian");
    if (cEl) cEl.textContent = `${n.toLocaleString("vi-VN")} căn`;
    if (mEl) mEl.textContent = n ? `${fmt(medP, 1)} tr/m²` : "--";
  }

  // =========================================================
  // PAGE 1 RENDERING: MAP + 2 RESTYLED CLASSIC CHARTS
  // =========================================================
  function renderPage1(fitMap = false) {
    syncMapLayers(fitMap);
    if (state.mapEngine === "maplibre" && state.mlMap) {
      setTimeout(() => state.mlMap.resize(), 50);
    } else if (state.mapEngine === "leaflet" && state.lfMap) {
      setTimeout(() => state.lfMap.invalidateSize(), 50);
    }

    // Chart 1: Đơn giá trung vị Mặt tiền vs Nhà hẻm (Top Quận hoặc các Quận đã chọn)
    const byD = {};
    state.filtered.forEach((r) => {
      if (!byD[r[2]]) byD[r[2]] = { mt: [], hm: [], all: [] };
      byD[r[2]].all.push(r[7]);
      if (r[3] === 1) byD[r[2]].mt.push(r[7]);
      else byD[r[2]].hm.push(r[7]);
    });

    const maxBars = state.selectedDists.size > 0 ? Math.min(22, state.selectedDists.size) : 12;
    const ranked = Object.entries(byD)
      .map(([di, obj]) => ({
        name: DISTS[di],
        medAll: median(obj.all),
        medMt: median(obj.mt),
        medHm: median(obj.hm),
      }))
      .sort((a, b) => b.medAll - a.medAll)
      .slice(0, Math.max(1, maxBars));

    const barSub = document.getElementById("p1BarSub");
    if (barSub) {
      barSub.textContent =
        state.selectedDists.size > 0
          ? `So sánh ${ranked.length} quận, huyện đang lọc (triệu/m²)`
          : "Top 12 quận có đơn giá trung vị cao nhất (triệu/m²)";
    }

    destroyChart("p1DistrictBar");
    state.charts.p1DistrictBar = new window.Chart(document.getElementById("p1DistrictBar"), {
      type: "bar",
      data: {
        labels: ranked.map((x) => x.name),
        datasets: [
          {
            label: "Nhà mặt tiền",
            data: ranked.map((x) => (Number.isNaN(x.medMt) ? null : Number(x.medMt.toFixed(1)))),
            backgroundColor: "#e0562b",
            borderRadius: 5,
            barPercentage: 0.78,
          },
          {
            label: "Nhà hẻm",
            data: ranked.map((x) => (Number.isNaN(x.medHm) ? null : Number(x.medHm.toFixed(1)))),
            backgroundColor: "#0f766e",
            borderRadius: 5,
            barPercentage: 0.78,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: { usePointStyle: true, pointStyle: "rectRounded", boxWidth: 10, padding: 14 },
          },
          tooltip: {
            callbacks: {
              label: (c) => ` ${c.dataset.label}: ${fmt(c.raw, 1)} tr/m²`,
            },
          },
        },
        scales: {
          x: {
            grid: { color: "rgba(17,19,21,0.06)" },
            title: { display: true, text: "Đơn giá chào trung vị (triệu/m²)", font: { size: 11.5, weight: "600" } },
          },
          y: {
            grid: { display: false },
            ticks: { autoSkip: false, color: "#111315", font: { size: 10.5, weight: "600" } },
          },
        },
      },
    });

    // Chart 2: Phân bố khung đơn giá (Bond CRM Pitch-Black + Electric Lime peak bar)
    const bins = [0, 80, 120, 160, 220, 300, 450, 99999];
    const lbls = ["<80", "80–120", "120–160", "160–220", "220–300", "300–450", ">450"];
    const cnts = new Array(lbls.length).fill(0);
    state.filtered.forEach((r) => {
      for (let i = 0; i < lbls.length; i++) {
        if (r[7] >= bins[i] && r[7] < bins[i + 1]) {
          cnts[i]++;
          break;
        }
      }
    });
    const peakVal = Math.max(0, ...cnts);
    const barColors = cnts.map((v) => (v === peakVal && peakVal > 0 ? "#a3e635" : "#16181b"));

    destroyChart("p1PriceHist");
    state.charts.p1PriceHist = new window.Chart(document.getElementById("p1PriceHist"), {
      type: "bar",
      data: {
        labels: lbls,
        datasets: [
          {
            label: "Số lượng căn",
            data: cnts,
            backgroundColor: barColors,
            borderRadius: 7,
            borderSkipped: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (c) => ` ${Number(c.raw).toLocaleString("vi-VN")} căn`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: "#111315", font: { size: 11.5, weight: "600" } },
          },
          y: {
            grid: { color: "rgba(17,19,21,0.06)" },
            ticks: { font: { size: 11 } },
          },
        },
      },
    });
  }

  // =========================================================
  // PAGE 2 RENDERING: CBD SCATTER + 6 DISTANCE CURVES + SEGMENT INTERACTION
  // =========================================================
  function initPage2Controls() {
    // 1. Multi-select chips for the 6-Amenity Distance Curves
    const chipBar = document.getElementById("curveAmenityChips");
    if (chipBar) {
      const order = [
        "park",
        "traditional_market",
        "modern_retail",
        "education",
        "healthcare",
        "culture_tourism",
      ];
      chipBar.innerHTML = order
        .map((k) => {
          const m = AMEN_META[k];
          const isAct = state.activeCurves.has(k);
          return `<button class="curve-chip ${isAct ? "active" : ""}" type="button" data-ckey="${k}">
            <i class="amen-dot" style="background:${m.color};"></i>
            <span>${m.label}</span>
          </button>`;
        })
        .join("");

      chipBar.querySelectorAll(".curve-chip").forEach((btn) => {
        btn.addEventListener("click", () => {
          const k = btn.getAttribute("data-ckey");
          if (state.activeCurves.has(k)) {
            if (state.activeCurves.size > 1) state.activeCurves.delete(k);
          } else {
            state.activeCurves.add(k);
          }
          syncCurveChipsUI();
          renderPage2NonlinearCurves();
        });
      });
    }

    const btnAllCurves = document.getElementById("btnCurveToggleAll");
    if (btnAllCurves) {
      btnAllCurves.addEventListener("click", () => {
        const allKeys = Object.keys(AMEN_META);
        if (state.activeCurves.size === allKeys.length) {
          state.activeCurves = new Set(["park", "traditional_market", "modern_retail"]);
        } else {
          state.activeCurves = new Set(allKeys);
        }
        syncCurveChipsUI();
        renderPage2NonlinearCurves();
      });
    }

    // 2. Per-Amenity Radius Dropdowns for Segment Interaction Chart
    const radBar = document.getElementById("perAmenityRadiusBar");
    const fwl = SITE.segment_fwl;
    if (radBar && fwl) {
      const shortAmenName = {
        modern_retail: "Siêu thị & TTTM",
        traditional_market: "Chợ truyền thống",
        culture_tourism: "Văn hóa – DL",
      };
      radBar.innerHTML = fwl.amenities
        .map((a) => {
          const col = (AMEN_META[a.key] && AMEN_META[a.key].color) || "#111315";
          const dispLbl = shortAmenName[a.key] || a.label;
          const opts = Object.entries(a.radii_labels)
            .map(([rk, rlbl]) => `<option value="${rk}">${rlbl}</option>`)
            .join("");
          return `<div class="rad-ctrl">
            <label for="rad_${a.key}">
              <i class="amen-dot" style="background:${col};"></i>
              <span title="${a.label}">${dispLbl}</span>
            </label>
            <select id="rad_${a.key}" data-rad-amen="${a.key}">${opts}</select>
          </div>`;
        })
        .join("");

      radBar.querySelectorAll("select[data-rad-amen]").forEach((sel) => {
        sel.addEventListener("change", () => {
          const k = sel.getAttribute("data-rad-amen");
          state.segRadii[k] = sel.value;
          syncGlobalPresetHighlight();
          renderPage2SegmentInteraction();
        });
      });
    }

    // Global radius preset buttons
    document.querySelectorAll("#segRadiusPresets .mode-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        const preset = btn.getAttribute("data-rpreset");
        Object.keys(state.segRadii).forEach((k) => {
          state.segRadii[k] = preset;
          const sel = document.getElementById(`rad_${k}`);
          if (sel) sel.value = preset;
        });
        syncGlobalPresetHighlight();
        renderPage2SegmentInteraction();
      });
    });

    syncCurveChipsUI();
  }

  function syncCurveChipsUI() {
    document.querySelectorAll("#curveAmenityChips .curve-chip").forEach((btn) => {
      btn.classList.toggle("active", state.activeCurves.has(btn.getAttribute("data-ckey")));
    });
    const btnAll = document.getElementById("btnCurveToggleAll");
    if (btnAll) {
      btnAll.textContent =
        state.activeCurves.size === Object.keys(AMEN_META).length
          ? "Thu gọn 3 nhóm chính"
          : "Bật cả 6 nhóm";
    }
  }

  function syncGlobalPresetHighlight() {
    const vals = Object.values(state.segRadii);
    const uniform = vals.every((v) => v === vals[0]) ? vals[0] : null;
    document.querySelectorAll("#segRadiusPresets .mode-pill").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-rpreset") === uniform);
    });
  }

  function renderPage2(forceAll = false) {
    renderPage2CbdScatter();
    if (forceAll || !state.charts.p2NonlinearCurve) {
      renderPage2NonlinearCurves();
    }
    if (forceAll || !state.charts.p2InteractionChart) {
      renderPage2SegmentInteraction();
    }
  }

  function renderPage2CbdScatter() {
    if (state.cbdAnimRaf) {
      cancelAnimationFrame(state.cbdAnimRaf);
      state.cbdAnimRaf = null;
    }

    const valid = state.filtered.filter((r) => r[11] > 0 && r[11] <= 55 && r[7] <= 1050);
    const step = Math.max(1, Math.floor(valid.length / 1200));
    const mtPts = [];
    const hmPts = [];

    // Deterministic pseudo-random birth delay [0..430ms] so each dot materializes randomly in place
    let seed = 1337;
    function nextRand() {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    }

    for (let i = 0; i < valid.length; i += step) {
      const r = valid[i];
      const pt = {
        x: r[11],
        y: r[7],
        lbl: `${r[0]} · ${DISTS[r[2]]}`,
        t0: Math.floor(nextRand() * 430),
      };
      if (r[3] === 1) mtPts.push(pt);
      else hmPts.push(pt);
    }

    // Binned median decay curves so trend is crisp above the point cloud
    const edges = [0, 6, 10, 14, 18, 24, 32, 42, 55];
    function makeTrend(isFront) {
      const sub = valid.filter((r) => r[3] === isFront);
      const line = [];
      for (let b = 0; b < edges.length - 1; b++) {
        const bin = sub.filter((r) => r[11] >= edges[b] && r[11] < edges[b + 1]);
        if (bin.length >= 6) {
          line.push({
            x: Number(median(bin.map((r) => r[11])).toFixed(1)),
            y: Number(median(bin.map((r) => r[7])).toFixed(1)),
          });
        }
      }
      return line;
    }

    const datasets = [];
    if (state.selectedType !== "alley") {
      datasets.push({
        type: "line",
        isTrendLine: true,
        label: "Xu hướng trung vị Mặt tiền",
        data: makeTrend(1),
        borderColor: "#c23b16",
        backgroundColor: "#c23b16",
        pointBackgroundColor: "#ffffff",
        pointBorderColor: "#c23b16",
        pointBorderWidth: 2.2,
        borderWidth: 2.6,
        pointRadius: 4,
        tension: 0.28,
        order: 1,
      });
      datasets.push({
        type: "scatter",
        isScatterCloud: true,
        baseColor: [224, 86, 43],
        baseAlpha: 0.38,
        baseRadius: 2.8,
        label: "Nhà mặt tiền",
        data: mtPts,
        backgroundColor: "rgba(224, 86, 43, 0.38)",
        pointRadius: 2.8,
        order: 3,
      });
    }
    if (state.selectedType !== "frontage") {
      datasets.push({
        type: "line",
        isTrendLine: true,
        label: "Xu hướng trung vị Nhà hẻm",
        data: makeTrend(0),
        borderColor: "#0b5c56",
        backgroundColor: "#0b5c56",
        pointBackgroundColor: "#ffffff",
        pointBorderColor: "#0b5c56",
        pointBorderWidth: 2.2,
        borderWidth: 2.6,
        pointRadius: 4,
        tension: 0.28,
        order: 2,
      });
      datasets.push({
        type: "scatter",
        isScatterCloud: true,
        baseColor: [15, 118, 110],
        baseAlpha: 0.35,
        baseRadius: 2.5,
        label: "Nhà hẻm",
        data: hmPts,
        backgroundColor: "rgba(15, 118, 110, 0.35)",
        pointRadius: 2.5,
        order: 4,
      });
    }

    const reducedMotion =
      window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    // Two-stage choreography state:
    // Stage 1 (0..590ms): Individual scatter points pop in randomly in place
    // Stage 2 (500..1120ms): Trend nodes pop sequentially & curved line connects them left-to-right
    const choreo = {
      active: !reducedMotion,
      startTs: 0,
      elapsed: reducedMotion ? 9999 : 0,
      totalMs: 1140,
    };

    function easeOutBack(u) {
      const c1 = 1.70158;
      const c3 = c1 + 1;
      return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
    }

    function easeInOutCubic(u) {
      return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
    }

    const cbdChoreoPlugin = {
      id: "cbdRandomDotsThenLine",
      beforeDatasetDraw(chart, args) {
        if (!choreo.active) return true;
        const ds = chart.data.datasets[args.index];
        const { ctx, chartArea } = chart;

        if (ds.isScatterCloud) {
          // Custom draw randomly materializing dots in place (suppress default Chart.js draw during choreo)
          const meta = args.meta;
          const [cr, cg, cb] = ds.baseColor;
          const targetR = ds.baseRadius;
          const targetA = ds.baseAlpha;
          const popDur = 165;

          ctx.save();
          for (let i = 0; i < meta.data.length; i++) {
            const raw = ds.data[i];
            const el = meta.data[i];
            if (!raw || !el) continue;
            const dt = choreo.elapsed - (raw.t0 || 0);
            if (dt <= 0) continue;
            const u = Math.min(1, dt / popDur);
            const r = targetR * (u < 1 ? Math.max(0, easeOutBack(u)) : 1);
            const alpha = targetA * Math.min(1, u * 1.25);
            ctx.beginPath();
            ctx.arc(el.x, el.y, r, 0, Math.PI * 2);
            ctx.fillStyle = `rgba(${cr}, ${cg}, ${cb}, ${alpha.toFixed(3)})`;
            ctx.fill();
          }
          ctx.restore();
          return false; // Skip default draw while choreo is active
        }

        if (ds.isTrendLine) {
          const lineStart = 490;
          const lineDur = 610;
          if (choreo.elapsed <= lineStart) {
            return false; // Wait until random dots have materialized
          }
          const meta = args.meta;
          const pts = meta.data || [];
          if (!pts.length) return false;

          const u = Math.min(1, (choreo.elapsed - lineStart) / lineDur);
          const p = easeInOutCubic(u);
          const minX = pts[0].x;
          const maxX = pts[pts.length - 1].x;
          const curMaxX = minX + (maxX - minX) * p;

          // Clip horizontally from left node to curMaxX so the spline curve draws & connects nodes progressively
          ctx.save();
          choreo._clipped = true;
          ctx.beginPath();
          ctx.rect(
            chartArea.left - 8,
            chartArea.top - 12,
            Math.max(0, curMaxX - (chartArea.left - 8) + 6),
            chartArea.height + 24
          );
          ctx.clip();
          // Let Chart.js draw the spline & nodes inside our progressive clip rect
          return true;
        }
        return true;
      },
      afterDatasetDraw(chart) {
        if (choreo._clipped) {
          chart.ctx.restore();
          choreo._clipped = false;
        }
      },
    };

    destroyChart("p2CbdScatter");
    const chartInstance = new window.Chart(document.getElementById("p2CbdScatter"), {
      type: "scatter",
      plugins: [cbdChoreoPlugin],
      data: { datasets },
      options: {
        animation: false, // Driven cleanly by our 2-stage random-dot + progressive-line choreography
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: {
              usePointStyle: true,
              boxWidth: 9,
              filter: (item) => !item.text.startsWith("Xu hướng"),
            },
          },
          tooltip: {
            callbacks: {
              label: (c) =>
                c.raw.lbl
                  ? ` ${c.raw.lbl}: ${fmt(c.raw.x, 1)} phút · ${fmt(c.raw.y, 1)} tr/m²`
                  : ` ${c.dataset.label}: ${fmt(c.raw.x, 1)} phút · ${fmt(c.raw.y, 1)} tr/m²`,
            },
          },
        },
        scales: {
          x: {
            grid: { color: "rgba(17,19,21,0.06)" },
            title: { display: true, text: "Thời gian xe máy về Chợ Bến Thành — Quận 1 (phút)", font: { size: 11.5, weight: "600" } },
          },
          y: {
            grid: { color: "rgba(17,19,21,0.06)" },
            title: { display: true, text: "Đơn giá chào (triệu/m²)", font: { size: 11.5, weight: "600" } },
          },
        },
      },
    });
    state.charts.p2CbdScatter = chartInstance;

    if (choreo.active) {
      function tick(ts) {
        if (state.charts.p2CbdScatter !== chartInstance) return;
        if (!choreo.startTs) choreo.startTs = ts;
        choreo.elapsed = ts - choreo.startTs;
        if (choreo.elapsed >= choreo.totalMs) {
          choreo.active = false;
          state.cbdAnimRaf = null;
          chartInstance.draw();
          return;
        }
        chartInstance.draw();
        state.cbdAnimRaf = requestAnimationFrame(tick);
      }
      state.cbdAnimRaf = requestAnimationFrame(tick);
    }
  }

  function renderPage2NonlinearCurves() {
    const rows = SITE.nonlinear_6g || [];
    const bandLabels = ["0–250 m", "250–500 m", "500–800 m", "800–1.200 m", "1.200–2.000 m", "> 2.000 m"];
    const datasets = [];

    Object.keys(AMEN_META).forEach((key) => {
      if (!state.activeCurves.has(key)) return;
      const meta = AMEN_META[key];
      const sub = rows.filter((r) => r.nhom === key).sort((a, b) => a.thu_tu - b.thu_tu);
      if (!sub.length) return;

      datasets.push({
        label: meta.label,
        data: sub.map((r) => r.pct_effect),
        rawRows: sub,
        borderColor: meta.color,
        backgroundColor: meta.color + "1c",
        borderWidth: 2.6,
        pointRadius: 4.5,
        pointHoverRadius: 6.5,
        pointBackgroundColor: "#ffffff",
        pointBorderColor: meta.color,
        pointBorderWidth: 2.2,
        tension: 0.25,
      });
    });

    destroyChart("p2NonlinearCurve");
    state.charts.p2NonlinearCurve = new window.Chart(document.getElementById("p2NonlinearCurve"), {
      type: "line",
      data: {
        labels: bandLabels,
        datasets,
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            position: "bottom",
            labels: { usePointStyle: true, boxWidth: 9, padding: 14 },
          },
          tooltip: {
            callbacks: {
              label: (c) => {
                const row = c.dataset.rawRows && c.dataset.rawRows[c.dataIndex];
                if (row && row.is_ref) return ` ${c.dataset.label}: 0,0% (Mốc so sánh)`;
                return ` ${c.dataset.label}: ${fmtSigned(c.raw, 1)}`;
              },
            },
          },
        },
        scales: {
          x: {
            grid: { color: "rgba(17,19,21,0.05)" },
            ticks: { autoSkip: false, color: "#111315", maxRotation: 0, minRotation: 0, font: { size: 10.5, weight: "600" } },
          },
          y: {
            grid: {
              color: (ctx) => (ctx.tick && ctx.tick.value === 0 ? "rgba(17,19,21,0.38)" : "rgba(17,19,21,0.06)"),
              lineWidth: (ctx) => (ctx.tick && ctx.tick.value === 0 ? 1.6 : 1),
            },
            ticks: { callback: (v) => `${v > 0 ? "+" : ""}${v}%` },
          },
        },
      },
    });
  }

  function renderPage2SegmentInteraction() {
    const fwl = SITE.segment_fwl;
    if (!fwl) return;

    const mtRes = solveSegmentOLS("frontage", state.segRadii);
    const hmRes = solveSegmentOLS("alley", state.segRadii);
    if (!mtRes || !hmRes) return;

    const amenList = fwl.amenities;
    const shortAxisName = {
      modern_retail: "Siêu thị & TTTM",
      traditional_market: "Chợ truyền thống",
      culture_tourism: "Văn hóa – DL",
    };
    const labels = amenList.map((a) => {
      const rKey = state.segRadii[a.key] || "hybrid";
      const rShort = (a.radii_labels[rKey] || "")
        .replace(" (Hybrid)", "")
        .replace("Xe máy ", "")
        .replace("Chim bay ", "")
        .replace("5 phút xe máy", "5p xe máy");
      return `${shortAxisName[a.key] || a.label} (${rShort})`;
    });

    const mtData = amenList.map((a) => Number(mtRes.vars[a.key].pct.toFixed(2)));
    const hmData = amenList.map((a) => Number(hmRes.vars[a.key].pct.toFixed(2)));

    const subEl = document.getElementById("p2InteractionSub");
    if (subEl) {
      const cbdMt = mtRes.vars.cbd_km.pct;
      const cbdHm = hmRes.vars.cbd_km.pct;
      subEl.innerHTML = `Ước lượng đa biến trực tiếp: <strong>R² Mặt tiền = ${fmt(mtRes.r2 * 100, 2)}%</strong> · <strong>R² Nhà hẻm = ${fmt(hmRes.r2 * 100, 2)}%</strong> · Độ co giãn cự ly CBD Q.1: Mặt tiền <strong>${fmtSigned(cbdMt, 1)}</strong> vs Nhà hẻm <strong>${fmtSigned(cbdHm, 1)}</strong>`;
    }

    // Custom inline plugin to draw crisp numeric % labels directly on/above every bar
    const barDirectValuePlugin = {
      id: "barDirectValueLabels",
      afterDatasetsDraw(chart) {
        const { ctx } = chart;
        ctx.save();
        ctx.font = '700 11px "Plus Jakarta Sans", "Be Vietnam Pro", sans-serif';
        ctx.textAlign = "center";
        chart.data.datasets.forEach((ds, di) => {
          const meta = chart.getDatasetMeta(di);
          if (meta.hidden) return;
          ctx.fillStyle = di === 0 ? "#c23b16" : "#0b5c56";
          meta.data.forEach((bar, idx) => {
            const val = ds.data[idx];
            if (val === null || val === undefined) return;
            const txt = fmtSigned(val, 1);
            const yPos = val >= 0 ? bar.y - 6 : bar.y + 13;
            ctx.fillText(txt, bar.x, yPos);
          });
        });
        ctx.restore();
      },
    };

    destroyChart("p2InteractionChart");
    state.charts.p2InteractionChart = new window.Chart(document.getElementById("p2InteractionChart"), {
      type: "bar",
      plugins: [barDirectValuePlugin],
      data: {
        labels,
        datasets: [
          {
            label: "Nhà mặt tiền (n = 3.191)",
            data: mtData,
            backgroundColor: "#e0562b",
            borderRadius: 6,
            barPercentage: 0.76,
          },
          {
            label: "Nhà hẻm (n = 3.923)",
            data: hmData,
            backgroundColor: "#0f766e",
            borderRadius: 6,
            barPercentage: 0.76,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            position: "bottom",
            labels: { usePointStyle: true, pointStyle: "rectRounded", boxWidth: 10, padding: 12 },
          },
          tooltip: {
            callbacks: {
              label: (c) => ` ${c.dataset.label}: ${fmtSigned(c.raw, 1)}`,
            },
          },
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { color: "#111315", maxRotation: 0, minRotation: 0, font: { size: 11, weight: "600" } },
          },
          y: {
            grace: "22%",
            grid: {
              color: (ctx) => (ctx.tick && ctx.tick.value === 0 ? "rgba(17,19,21,0.4)" : "rgba(17,19,21,0.06)"),
              lineWidth: (ctx) => (ctx.tick && ctx.tick.value === 0 ? 1.6 : 1),
            },
            ticks: { callback: (v) => `${v > 0 ? "+" : ""}${v}%` },
          },
        },
      },
    });
  }

  // =========================================================
  // NAVIGATION & UI EVENT WIRING
  // =========================================================
  function switchPage(pageId) {
    state.activePage = pageId;
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-page") === pageId);
    });
    document.querySelectorAll(".dash-page").forEach((sec) => {
      sec.classList.toggle("active", sec.id === pageId);
    });

    const topName = document.getElementById("topbarPageName");
    if (topName) {
      topName.textContent = pageId === "p1" ? "Tổng quan thị trường" : "Phân tích tiện ích";
    }

    // Point 6: Hide map amenity filter block on Page 2 so Page 2 filter only has District & Type
    const amenBlock = document.getElementById("sidebarAmenityBlock");
    if (amenBlock) {
      amenBlock.hidden = pageId !== "p1";
    }

    if (pageId === "p1") renderPage1(false);
    else renderPage2();
  }

  function resetAllFilters() {
    state.selectedDists.clear();
    state.distSearchQuery = "";
    state.selectedType = "ALL";
    const sInput = document.getElementById("distSearchInput");
    if (sInput) sInput.value = "";
    document.querySelectorAll("#typeSegGroup .seg-pill").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-type") === "ALL");
    });
    renderDistrictChecklist();
    applyFilters(true);
  }

  function bindEvents() {
    // Sidebar Page Switcher
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchPage(btn.getAttribute("data-page")));
    });

    // Type Segmented Pills
    document.querySelectorAll("#typeSegGroup .seg-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#typeSegGroup .seg-pill").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.selectedType = btn.getAttribute("data-type");
        applyFilters(false);
      });
    });

    // District Search & Quick Actions
    const searchEl = document.getElementById("distSearchInput");
    if (searchEl) {
      searchEl.addEventListener("input", () => {
        state.distSearchQuery = searchEl.value || "";
        renderDistrictChecklist();
      });
    }

    document.getElementById("btnSelectAllDist").addEventListener("click", () => {
      state.selectedDists.clear();
      renderDistrictChecklist();
      applyFilters(true);
    });

    document.getElementById("btnClearDist").addEventListener("click", () => {
      state.selectedDists.clear();
      renderDistrictChecklist();
      applyFilters(true);
    });

    document.getElementById("btnResetAll").addEventListener("click", resetAllFilters);
    document.getElementById("btnTopReset").addEventListener("click", resetAllFilters);

    // Toggle all amenities
    document.getElementById("btnToggleAllAmen").addEventListener("click", () => {
      if (state.activeAmenities.size === DASH.amenity_groups.length) {
        state.activeAmenities.clear();
      } else {
        DASH.amenity_groups.forEach((g) => state.activeAmenities.add(g.key));
      }
      renderAmenityChecklist();
      syncMapLayers(false);
    });

    // 3 Map Mode Pills
    document.querySelectorAll("#mapModeBar .mode-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("#mapModeBar .mode-pill").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.mapMode = btn.getAttribute("data-mapmode");
        syncMapLayers(false);
      });
    });

    // Resize map cleanly whenever the browser window crosses responsive breakpoints
    let resizeTimer = null;
    window.addEventListener("resize", () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(() => {
        if (state.mapEngine === "maplibre" && state.mlMap) {
          state.mlMap.resize();
        } else if (state.mapEngine === "leaflet" && state.lfMap) {
          state.lfMap.invalidateSize();
        }
      }, 140);
    });
  }

  // Boot
  renderDistrictChecklist();
  renderAmenityChecklist();
  initPage2Controls();
  bindEvents();
  initMap();
  applyFilters(false);
})();
