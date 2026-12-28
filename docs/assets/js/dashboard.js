(function () {
  const DASH = window.HCMC_DASH;
  const SITE = window.HCMC_DATA;
  if (!DASH || !SITE) return;

  // Property tuple indices:
  // 0:id, 1:addr, 2:dist_i, 3:is_front, 4:lat, 5:lon, 6:dt, 7:tien_m2,
  // 8:pred_m2, 9:pct_diff, 10:cbd_km, 11:cbd_min, 12:cbd_spd, 13:circuity,
  // 14:park400, 15:edu5m, 16:cho1k, 17:st1k, 18:hc1k, 19:cult1k
  const ALL_PROPS = DASH.props;
  const ALL_AMENS = DASH.amenities;
  const DISTS = DASH.districts;

  const fmt = (v, d = 1) =>
    v === null || v === undefined || Number.isNaN(v)
      ? "—"
      : Number(v).toLocaleString("vi-VN", { minimumFractionDigits: d, maximumFractionDigits: d });

  function median(arr) {
    if (!arr.length) return NaN;
    const s = [...arr].sort((a, b) => a - b);
    const m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }

  // State
  let filtered = ALL_PROPS;
  let activePage = "p1";
  let map = null;
  let propLayer = null;
  let amenLayers = {};
  let activeAmenGroups = new Set(["park"]); // Mặc định bật lớp Công viên cho nhẹ & trực quan
  let charts = {};
  let tableSort = { col: 9, asc: true };
  let tablePage = 1;
  const PAGE_SIZE = 20;

  // Populate District Slicer
  const selDist = document.getElementById("fDistrict");
  selDist.innerHTML =
    `<option value="ALL">Toàn TP.HCM (22 Quận/Huyện)</option>` +
    DISTS.map((d, i) => `<option value="${i}">${d}</option>`).join("");

  const selType = document.getElementById("fType");
  const selPark = document.getElementById("fPark");
  const selVal = document.getElementById("fVal");
  const selArea = document.getElementById("fArea");
  const searchBox = document.getElementById("screenerSearch");

  function priceColor(p) {
    if (p < 110) return "#16a34a";
    if (p < 200) return "#0284c7";
    if (p < 350) return "#ea580c";
    return "#b91c1c";
  }

  // -------------------------------------------------------
  // Init Leaflet Interactive Canvas Map (60 FPS for 7,114 pts)
  // -------------------------------------------------------
  function initMap() {
    map = L.map("hcmcMap", { preferCanvas: true }).setView([10.776, 106.695], 12);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    // CBD Marker
    L.circleMarker([10.7725, 106.698], {
      radius: 8,
      color: "#ffffff",
      weight: 2,
      fillColor: "#072c50",
      fillOpacity: 1,
    })
      .bindPopup("<strong>CBD Quận 1 — Chợ Bến Thành</strong><br>Tâm quy chiếu khoảng cách &amp; thời gian xe máy.")
      .addTo(map);

    propLayer = L.layerGroup().addTo(map);

    // Build amenity toggle chips
    const togglesEl = document.getElementById("amenityToggles");
    togglesEl.innerHTML = DASH.amenity_groups
      .map(
        (g, i) => `
      <label class="am-chip">
        <input type="checkbox" data-gi="${i}" ${activeAmenGroups.has(g.key) ? "checked" : ""} />
        <span class="am-dot" style="background:${g.color};"></span>
        ${g.label}
      </label>`
      )
      .join("");

    togglesEl.querySelectorAll("input[type=checkbox]").forEach((cb) => {
      cb.addEventListener("change", () => {
        const gi = parseInt(cb.dataset.gi, 10);
        const key = DASH.amenity_groups[gi].key;
        if (cb.checked) activeAmenGroups.add(key);
        else activeAmenGroups.delete(key);
        renderAmenitiesOnMap();
      });
    });

    DASH.amenity_groups.forEach((g) => {
      amenLayers[g.key] = L.layerGroup().addTo(map);
    });
  }

  function renderMapPoints() {
    if (!map || !propLayer) return;
    propLayer.clearLayers();
    const renderer = L.canvas({ padding: 0.5 });

    filtered.forEach((r) => {
      const col = priceColor(r[7]);
      const mk = L.circleMarker([r[4], r[5]], {
        renderer,
        radius: r[3] ? 4.2 : 3.2,
        color: "#ffffff",
        weight: 0.4,
        fillColor: col,
        fillOpacity: 0.78,
      });
      mk.bindPopup(`
        <div style="font-family:'Be Vietnam Pro',sans-serif;font-size:12px;line-height:1.45;min-width:225px;">
          <div style="font-weight:800;color:#0b4f8a;margin-bottom:3px;">${r[0]} · ${r[3] ? "Nhà mặt tiền" : "Nhà hẻm"}</div>
          <div style="color:#334155;margin-bottom:6px;">${r[1]}</div>
          <div>Giá chào: <strong>${fmt(r[7], 1)} tr/m²</strong> (${fmt(r[6], 0)} m²)</div>
          <div>Ước tính Hybrid: <strong>${fmt(r[8], 1)} tr/m²</strong> (${r[9] >= 0 ? "+" : ""}${fmt(r[9], 1)}%)</div>
          <div style="margin-top:4px;border-top:1px solid #e2e8f0;padding-top:4px;color:#475569;">
            Về CBD Q.1: <strong>${fmt(r[10], 1)} km</strong> · <strong>${fmt(r[11], 1)} phút</strong> (${fmt(r[12], 1)} km/h)<br/>
            CV ≤ 400m: <strong>${r[14] ? "Có" : "Không"}</strong> · GD 5p: <strong>${r[15]}</strong> · Chợ 1km: <strong>${r[16]}</strong>
          </div>
        </div>
      `);
      mk.addTo(propLayer);
    });

    // Zoom to district if a specific district is selected
    if (selDist.value !== "ALL" && filtered.length > 0) {
      const lats = filtered.map((r) => r[4]);
      const lons = filtered.map((r) => r[5]);
      map.fitBounds(
        [
          [Math.min(...lats), Math.min(...lons)],
          [Math.max(...lats), Math.max(...lons)],
        ],
        { padding: [25, 25], maxZoom: 14 }
      );
    }
    renderAmenitiesOnMap();
  }

  function renderAmenitiesOnMap() {
    if (!map) return;
    const distFilter = selDist.value === "ALL" ? -1 : parseInt(selDist.value, 10);
    const renderer = L.canvas({ padding: 0.5 });

    DASH.amenity_groups.forEach((g, gi) => {
      const layer = amenLayers[g.key];
      layer.clearLayers();
      if (!activeAmenGroups.has(g.key)) return;
      ALL_AMENS.forEach((a) => {
        if (a[1] !== gi) return;
        if (distFilter !== -1 && a[4] !== distFilter) return;
        L.circleMarker([a[2], a[3]], {
          renderer,
          radius: 4.5,
          color: "#0f172a",
          weight: 1.0,
          fillColor: g.color,
          fillOpacity: 0.92,
        })
          .bindPopup(`<strong>${a[0]}</strong><br/><span>${g.label}</span>`)
          .addTo(layer);
      });
    });
  }

  // -------------------------------------------------------
  // Filter Data & Update Live KPIs
  // -------------------------------------------------------
  function applyFilters() {
    const dv = selDist.value;
    const tv = selType.value;
    const pv = selPark.value;
    const vv = selVal.value;
    const av = selArea.value;

    filtered = ALL_PROPS.filter((r) => {
      if (dv !== "ALL" && r[2] !== parseInt(dv, 10)) return false;
      if (tv === "frontage" && r[3] !== 1) return false;
      if (tv === "alley" && r[3] !== 0) return false;
      if (pv === "yes" && r[14] !== 1) return false;
      if (pv === "no" && r[14] !== 0) return false;
      if (vv === "good" && r[9] > -15) return false;
      if (vv === "fair" && (r[9] <= -15 || r[9] >= 15)) return false;
      if (vv === "high" && r[9] < 15) return false;
      if (av === "small" && r[6] >= 60) return false;
      if (av === "mid" && (r[6] < 60 || r[6] > 120)) return false;
      if (av === "large" && r[6] <= 120) return false;
      return true;
    });

    tablePage = 1;
    updateKPIs();
    renderActivePage();
  }

  function updateKPIs() {
    const n = filtered.length;
    const nMt = filtered.filter((r) => r[3] === 1).length;
    const nHm = n - nMt;
    const medPrice = median(filtered.map((r) => r[7]));
    const medPred = median(filtered.map((r) => r[8]));
    const medDiff = median(filtered.map((r) => r[9]));
    const medMin = median(filtered.map((r) => r[11]));
    const medSpd = median(filtered.map((r) => r[12]));
    const pctPark = n ? (100 * filtered.filter((r) => r[14] === 1).length) / n : 0;

    document.getElementById("kpiCount").textContent = n.toLocaleString("vi-VN") + " căn";
    document.getElementById("kpiCountSub").textContent = `Mặt tiền: ${nMt.toLocaleString("vi-VN")} · Hẻm: ${nHm.toLocaleString("vi-VN")}`;
    document.getElementById("kpiPrice").textContent = n ? `${fmt(medPrice, 1)} tr/m²` : "—";
    document.getElementById("kpiPriceSub").textContent = n ? `Trung vị diện tích: ${fmt(median(filtered.map((r) => r[6])), 0)} m²` : "Không có dữ liệu";
    document.getElementById("kpiPred").textContent = n ? `${fmt(medPred, 1)} tr/m²` : "—";
    document.getElementById("kpiPredSub").textContent = n ? `Chênh lệch trung vị: ${medDiff >= 0 ? "+" : ""}${fmt(medDiff, 1)}%` : "—";
    document.getElementById("kpiCbd").textContent = n ? `${fmt(medMin, 1)} phút` : "—";
    document.getElementById("kpiCbdSub").textContent = n ? `Tốc độ tuyến: ${fmt(medSpd, 1)} km/h · Vòng vèo ${fmt(median(filtered.map((r) => r[13])), 2)}×` : "—";
    document.getElementById("kpiPark").textContent = n ? `${fmt(pctPark, 1)}%` : "—";
    document.getElementById("kpiParkSub").textContent = n ? `TB Giáo dục 5p: ${fmt(filtered.reduce((s, r) => s + r[15], 0) / n, 1)} · Chợ 1km: ${fmt(filtered.reduce((s, r) => s + r[16], 0) / n, 2)}` : "—";
  }

  function destroyChart(id) {
    if (charts[id]) {
      charts[id].destroy();
      delete charts[id];
    }
  }

  // -------------------------------------------------------
  // Page 1 Charts (District Comparison + Price Histogram)
  // -------------------------------------------------------
  function renderPage1() {
    renderMapPoints();
    setTimeout(() => map && map.invalidateSize(), 60);

    // Group filtered by district (Top 12)
    const byD = {};
    filtered.forEach((r) => {
      if (!byD[r[2]]) byD[r[2]] = { mt: [], hm: [], all: [] };
      byD[r[2]].all.push(r[7]);
      if (r[3]) byD[r[2]].mt.push(r[7]);
      else byD[r[2]].hm.push(r[7]);
    });
    const ranked = Object.entries(byD)
      .map(([di, obj]) => ({
        name: DISTS[di],
        medAll: median(obj.all),
        medMt: median(obj.mt),
        medHm: median(obj.hm),
      }))
      .sort((a, b) => b.medAll - a.medAll)
      .slice(0, 12);

    destroyChart("p1DistrictBar");
    charts.p1DistrictBar = new Chart(document.getElementById("p1DistrictBar"), {
      type: "bar",
      data: {
        labels: ranked.map((x) => x.name),
        datasets: [
          { label: "Nhà mặt tiền", data: ranked.map((x) => Number.isNaN(x.medMt) ? null : Number(x.medMt.toFixed(1))), backgroundColor: "#c2410c", borderRadius: 4 },
          { label: "Nhà hẻm", data: ranked.map((x) => Number.isNaN(x.medHm) ? null : Number(x.medHm.toFixed(1))), backgroundColor: "#0f766e", borderRadius: 4 },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { x: { title: { display: true, text: "Đơn giá trung vị (triệu/m²)" } } },
      },
    });

    // Price histogram
    const bins = [0, 80, 120, 160, 220, 300, 450, 9999];
    const lbls = ["<80", "80–120", "120–160", "160–220", "220–300", "300–450", ">450"];
    const cnts = new Array(lbls.length).fill(0);
    filtered.forEach((r) => {
      for (let i = 0; i < lbls.length; i++) {
        if (r[7] >= bins[i] && r[7] < bins[i + 1]) { cnts[i]++; break; }
      }
    });
    destroyChart("p1PriceHist");
    charts.p1PriceHist = new Chart(document.getElementById("p1PriceHist"), {
      type: "bar",
      data: {
        labels: lbls,
        datasets: [{ label: "Số căn", data: cnts, backgroundColor: "#0b4f8a", borderRadius: 5 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { title: { display: true, text: "Khung đơn giá (triệu/m²)" } },
          y: { title: { display: true, text: "Số lượng căn" } },
        },
      },
    });
  }

  // -------------------------------------------------------
  // Page 2 Charts (CBD Time vs Price Scatter + 6 Amenity Means + Circuity)
  // -------------------------------------------------------
  function renderPage2() {
    // Sample up to 1200 points for crisp scatter rendering
    const step = Math.max(1, Math.floor(filtered.length / 1200));
    const mtPts = [];
    const hmPts = [];
    for (let i = 0; i < filtered.length; i += step) {
      const r = filtered[i];
      if (r[11] > 55 || r[7] > 1200) continue;
      const pt = { x: r[11], y: r[7], lbl: `${r[0]} · ${DISTS[r[2]]}` };
      if (r[3]) mtPts.push(pt);
      else hmPts.push(pt);
    }

    destroyChart("p2CbdScatter");
    charts.p2CbdScatter = new Chart(document.getElementById("p2CbdScatter"), {
      type: "scatter",
      data: {
        datasets: [
          { label: "Nhà mặt tiền", data: mtPts, backgroundColor: "rgba(194,65,12,0.45)", pointRadius: 3 },
          { label: "Nhà hẻm", data: hmPts, backgroundColor: "rgba(15,118,110,0.45)", pointRadius: 2.6 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom" },
          tooltip: { callbacks: { label: (c) => ` ${c.raw.lbl}: ${c.raw.x} phút · ${c.raw.y} tr/m²` } },
        },
        scales: {
          x: { title: { display: true, text: "Thời gian xe máy khứ hồi về CBD Q.1 (phút)" } },
          y: { title: { display: true, text: "Đơn giá (triệu/m²)" } },
        },
      },
    });

    // Mean 6 amenities in current filter
    const n = Math.max(1, filtered.length);
    const means = [
      filtered.reduce((s, r) => s + r[15], 0) / n,
      filtered.reduce((s, r) => s + r[17], 0) / n,
      filtered.reduce((s, r) => s + r[18], 0) / n,
      filtered.reduce((s, r) => s + r[16], 0) / n,
      filtered.reduce((s, r) => s + r[19], 0) / n,
      filtered.reduce((s, r) => s + r[14], 0) / n,
    ];
    destroyChart("p2AmenBar");
    charts.p2AmenBar = new Chart(document.getElementById("p2AmenBar"), {
      type: "bar",
      data: {
        labels: ["Giáo dục (5p)", "Bán lẻ hiện đại (1km)", "Y tế (1km chim bay)", "Chợ truyền thống (1km)", "Văn hóa–DL (1km)", "Tỷ lệ có CV ≤400m"],
        datasets: [{ label: "Trung bình / căn", data: means.map((v) => Number(v.toFixed(2))), backgroundColor: ["#2563eb", "#0284c7", "#9333ea", "#dc2626", "#d97706", "#16a34a"], borderRadius: 6 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { title: { display: true, text: "Giá trị trung bình / căn nhà" } } },
      },
    });

    // Circuity by district (from SITE.districts)
    const circSorted = [...SITE.districts].sort((a, b) => b.cbd_circuity_trung_vi - a.cbd_circuity_trung_vi).slice(0, 14);
    destroyChart("p2CircuityBar");
    charts.p2CircuityBar = new Chart(document.getElementById("p2CircuityBar"), {
      type: "bar",
      data: {
        labels: circSorted.map((d) => d.quan_huyen),
        datasets: [{ label: "Trung vị hệ số đường vòng (d_xe máy / d_chim bay)", data: circSorted.map((d) => d.cbd_circuity_trung_vi), backgroundColor: "#0b4f8a", borderRadius: 5 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { min: 1.0, title: { display: true, text: "Hệ số vòng vèo (×)" } } },
      },
    });
  }

  // -------------------------------------------------------
  // Page 3 Charts (Simpson + Nonlinear + Interaction)
  // -------------------------------------------------------
  function renderPage3() {
    const ord = [...SITE.simpson].sort((a, b) => b.hybrid_toan_loi_pct - a.hybrid_toan_loi_pct);
    destroyChart("p3Simpson");
    charts.p3Simpson = new Chart(document.getElementById("p3Simpson"), {
      type: "bar",
      data: {
        labels: ord.map((r) => `${r.ten_tieng_viet} (${r.thuoc_do_hybrid})`),
        datasets: [{
          label: "% thay đổi đơn giá (M_Hybrid_HCMC_Main)",
          data: ord.map((r) => r.hybrid_toan_loi_pct),
          backgroundColor: ord.map((r) => (r.p_hc3 >= 0.05 ? "#94a3b8" : r.hybrid_toan_loi_pct > 0 ? "#0f766e" : "#b91c1c")),
          borderRadius: 6,
        }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { x: { min: -13, max: 13, title: { display: true, text: "% thay đổi đơn giá khi mật độ tăng gấp đôi" } } },
      },
    });

    const cho = SITE.nonlinear.filter((r) => r.nhom === "traditional_market").sort((a, b) => a.thu_tu - b.thu_tu);
    const st = SITE.nonlinear.filter((r) => r.nhom === "modern_retail").sort((a, b) => a.thu_tu - b.thu_tu);
    destroyChart("p3Nonlinear");
    charts.p3Nonlinear = new Chart(document.getElementById("p3Nonlinear"), {
      type: "line",
      data: {
        labels: cho.map((r) => r.vanh_dai),
        datasets: [
          { label: "Chợ truyền thống (216)", data: cho.map((r) => r.pct_effect), borderColor: "#b91c1c", borderWidth: 2.6, pointRadius: 4.5, tension: 0.2 },
          { label: "Bán lẻ hiện đại ST/TTTM (581)", data: st.map((r) => r.pct_effect), borderColor: "#0b4f8a", borderWidth: 2.6, pointRadius: 4.5, tension: 0.2 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { y: { title: { display: true, text: "% thay đổi đơn giá (so với 1,2–2 km)" } } },
      },
    });

    destroyChart("p3Interaction");
    charts.p3Interaction = new Chart(document.getElementById("p3Interaction"), {
      type: "bar",
      data: {
        labels: ord.map((r) => r.ten_tieng_viet),
        datasets: [
          { label: "Nhà mặt tiền (n=3.191)", data: ord.map((r) => r.hybrid_mat_tien_pct), backgroundColor: "#c2410c", borderRadius: 4 },
          { label: "Nhà hẻm (n=3.923)", data: ord.map((r) => r.hybrid_nha_hem_pct), backgroundColor: "#0f766e", borderRadius: 4 },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { x: { title: { display: true, text: "% thay đổi đơn giá" } } },
      },
    });
  }

  // -------------------------------------------------------
  // Page 4 (Actual vs Predicted Scatter + 7,114 Valuation Screener)
  // -------------------------------------------------------
  function renderPage4() {
    const step = Math.max(1, Math.floor(filtered.length / 1000));
    const mtPts = [];
    const hmPts = [];
    for (let i = 0; i < filtered.length; i += step) {
      const r = filtered[i];
      if (r[7] > 1200 || r[8] > 1200) continue;
      const pt = { x: r[8], y: r[7], lbl: `${r[0]} (${r[9] >= 0 ? "+" : ""}${r[9]}%)` };
      if (r[3]) mtPts.push(pt);
      else hmPts.push(pt);
    }

    destroyChart("p4ValScatter");
    charts.p4ValScatter = new Chart(document.getElementById("p4ValScatter"), {
      type: "scatter",
      data: {
        datasets: [
          { label: "Nhà mặt tiền", data: mtPts, backgroundColor: "rgba(194,65,12,0.45)", pointRadius: 3 },
          { label: "Nhà hẻm", data: hmPts, backgroundColor: "rgba(15,118,110,0.45)", pointRadius: 2.6 },
          {
            label: "Đường khớp chuẩn 1:1",
            type: "line",
            data: [{ x: 20, y: 20 }, { x: 1000, y: 1000 }],
            borderColor: "#0f172a",
            borderDash: [5, 5],
            borderWidth: 1.5,
            pointRadius: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom" },
          tooltip: { callbacks: { label: (c) => c.raw.lbl ? ` ${c.raw.lbl}: Ước tính ${c.raw.x} vs Chào ${c.raw.y} tr/m²` : "" } },
        },
        scales: {
          x: { type: "logarithmic", min: 20, max: 1100, title: { display: true, text: "Giá ước tính Hybrid HCMC (triệu/m²)" } },
          y: { type: "logarithmic", min: 20, max: 1100, title: { display: true, text: "Giá chào thực tế (triệu/m²)" } },
        },
      },
    });

    renderScreenerTable();
  }

  function renderScreenerTable() {
    const q = (searchBox.value || "").trim().toLowerCase();
    let rows = q
      ? filtered.filter((r) => r[0].toLowerCase().includes(q) || r[1].toLowerCase().includes(q) || DISTS[r[2]].toLowerCase().includes(q))
      : [...filtered];

    rows.sort((a, b) => {
      const va = a[tableSort.col];
      const vb = b[tableSort.col];
      if (typeof va === "string") return tableSort.asc ? va.localeCompare(vb, "vi") : vb.localeCompare(va, "vi");
      return tableSort.asc ? va - vb : vb - va;
    });

    const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
    if (tablePage > totalPages) tablePage = totalPages;
    const slice = rows.slice((tablePage - 1) * PAGE_SIZE, tablePage * PAGE_SIZE);

    const tbody = document.getElementById("screenerBody");
    tbody.innerHTML = slice
      .map((r) => {
        const cls = r[9] <= -15 ? "pill-good" : r[9] >= 20 ? "pill-high" : "pill-fair";
        return `
        <tr>
          <td class="mono">${r[0]}</td>
          <td><strong>${r[1]}</strong></td>
          <td>${r[3] ? "Mặt tiền" : "Hẻm"}</td>
          <td class="num">${fmt(r[6], 0)}</td>
          <td class="num"><strong>${fmt(r[7], 1)}</strong></td>
          <td class="num">${fmt(r[8], 1)}</td>
          <td class="num"><span class="pill ${cls}">${r[9] >= 0 ? "+" : ""}${fmt(r[9], 1)}%</span></td>
          <td class="num">${fmt(r[11], 1)} p</td>
          <td class="num">${r[14] ? "Có" : "—"}</td>
          <td><button class="btn-loc" data-lat="${r[4]}" data-lon="${r[5]}" data-id="${r[0]}">Bản đồ</button></td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll(".btn-loc").forEach((btn) => {
      btn.addEventListener("click", () => {
        switchPage("p1");
        const lat = parseFloat(btn.dataset.lat);
        const lon = parseFloat(btn.dataset.lon);
        setTimeout(() => {
          map.setView([lat, lon], 16);
          L.popup().setLatLng([lat, lon]).setContent(`<strong>${btn.dataset.id}</strong><br/>Vị trí sạch V2 đã chọn từ bảng tra cứu.`).openOn(map);
        }, 120);
      });
    });

    document.getElementById("pagerInfo").textContent = `Hiển thị ${rows.length ? (tablePage - 1) * PAGE_SIZE + 1 : 0}–${Math.min(tablePage * PAGE_SIZE, rows.length)} / ${rows.length.toLocaleString("vi-VN")} căn (Trang ${tablePage}/${totalPages})`;
    document.getElementById("prevPage").disabled = tablePage <= 1;
    document.getElementById("nextPage").disabled = tablePage >= totalPages;
  }

  function renderActivePage() {
    if (activePage === "p1") renderPage1();
    else if (activePage === "p2") renderPage2();
    else if (activePage === "p3") renderPage3();
    else if (activePage === "p4") renderPage4();
  }

  function switchPage(pid) {
    activePage = pid;
    document.querySelectorAll(".page-tab").forEach((t) => {
      const isAct = t.dataset.page === pid;
      t.classList.toggle("active", isAct);
      t.setAttribute("aria-selected", isAct ? "true" : "false");
    });
    document.querySelectorAll(".dash-page").forEach((p) => {
      p.classList.toggle("active", p.id === pid);
    });
    renderActivePage();
  }

  // Event Wiring
  document.querySelectorAll(".page-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchPage(btn.dataset.page));
  });

  [selDist, selType, selPark, selVal, selArea].forEach((el) => el.addEventListener("change", applyFilters));
  document.getElementById("btnResetFilters").addEventListener("click", () => {
    selDist.value = "ALL";
    selType.value = "ALL";
    selPark.value = "ALL";
    selVal.value = "ALL";
    selArea.value = "ALL";
    searchBox.value = "";
    applyFilters();
    if (map) map.setView([10.776, 106.695], 12);
  });

  searchBox.addEventListener("input", () => {
    tablePage = 1;
    renderScreenerTable();
  });

  document.querySelectorAll("table.bi-table th[data-col]").forEach((th) => {
    th.addEventListener("click", () => {
      const col = parseInt(th.dataset.col, 10);
      if (tableSort.col === col) tableSort.asc = !tableSort.asc;
      else tableSort = { col, asc: true };
      renderScreenerTable();
    });
  });

  document.getElementById("prevPage").addEventListener("click", () => { if (tablePage > 1) { tablePage--; renderScreenerTable(); } });
  document.getElementById("nextPage").addEventListener("click", () => { tablePage++; renderScreenerTable(); });

  // Boot
  initMap();
  applyFilters();
})();
