(function () {
  const D = window.HCMC_DATA;
  if (!D) return;

  let districtChart = null;
  let simpsonChart = null;
  let nonlinearChart = null;

  const fmt = (v, dec = 1) =>
    v === null || v === undefined || Number.isNaN(v)
      ? "—"
      : Number(v).toLocaleString("vi-VN", { minimumFractionDigits: dec, maximumFractionDigits: dec });

  // Đồng bộ thẩm mỹ Chart.js với Dashboard Bond CRM
  if (window.Chart) {
    window.Chart.defaults.font.family = '"Be Vietnam Pro", "Plus Jakarta Sans", sans-serif';
    window.Chart.defaults.color = "#6f757e";
    window.Chart.defaults.plugins.tooltip.backgroundColor = "#111315";
    window.Chart.defaults.plugins.tooltip.titleColor = "#ffffff";
    window.Chart.defaults.plugins.tooltip.bodyColor = "#e5e7eb";
    window.Chart.defaults.plugins.tooltip.padding = 10;
    window.Chart.defaults.plugins.tooltip.cornerRadius = 10;
  }

  // -------------------------------------------------------
  // 1. District Market Explorer (Chart.js + Sortable Table)
  // -------------------------------------------------------
  const districtMetrics = {
    gia_trung_vi_thuc_te_tr_m2: { label: "Đơn giá thực tế trung vị (triệu/m²)", color: "#16181b", topColor: "#a3e635", dec: 1 },
    cbd_thoi_gian_trung_vi_phut: { label: "Thời gian xe máy về CBD Q.1 (phút)", color: "#e0562b", topColor: "#16181b", dec: 1 },
    cbd_toc_do_trung_vi_kmh: { label: "Tốc độ tuyến trung bình về CBD Q.1 (km/h)", color: "#0f766e", topColor: "#a3e635", dec: 1 },
    pct_nha_co_cong_vien_400m: { label: "% căn có Công viên trong ≤ 400 m đi bộ", color: "#16a34a", topColor: "#a3e635", dec: 1 },
  };

  function renderDistrictSection(metricKey = "gia_trung_vi_thuc_te_tr_m2") {
    const meta = districtMetrics[metricKey];
    const sorted = [...D.districts].sort((a, b) => (b[metricKey] || 0) - (a[metricKey] || 0));

    const ctx = document.getElementById("districtChart").getContext("2d");
    if (districtChart) districtChart.destroy();
    districtChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels: sorted.map((r) => r.quan_huyen),
        datasets: [
          {
            label: meta.label,
            data: sorted.map((r) => r[metricKey]),
            backgroundColor: sorted.map((_, idx) => (idx === 0 ? meta.topColor : meta.color)),
            borderRadius: 6,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (c) => ` ${fmt(c.raw, meta.dec)}`,
            },
          },
        },
        scales: {
          x: { grid: { color: "rgba(17,19,21,0.06)" }, title: { display: true, text: meta.label, font: { weight: "600" } } },
          y: { grid: { display: false }, ticks: { autoSkip: false, color: "#111315", font: { size: 11, weight: "600" } } },
        },
      },
    });

    const tbody = document.getElementById("districtTableBody");
    tbody.innerHTML = sorted
      .map(
        (r) => `
      <tr>
        <td><strong>${r.quan_huyen}</strong></td>
        <td class="num">${r.n_core_v2.toLocaleString("vi-VN")}</td>
        <td class="num"><strong>${fmt(r.gia_trung_vi_thuc_te_tr_m2, 1)}</strong></td>
        <td class="num">${fmt(r.gia_trung_vi_uoc_tinh_tr_m2, 1)}</td>
        <td class="num">${fmt(r.gia_mat_tien_trung_vi_tr_m2, 1)}</td>
        <td class="num">${fmt(r.gia_nha_hem_trung_vi_tr_m2, 1)}</td>
        <td class="num">${fmt(r.cbd_thoi_gian_trung_vi_phut, 1)} p</td>
        <td class="num">${fmt(r.cbd_toc_do_trung_vi_kmh, 1)} km/h</td>
        <td class="num">${fmt(r.pct_nha_co_cong_vien_400m, 1)}%</td>
      </tr>`
      )
      .join("");
  }

  // -------------------------------------------------------
  // 2. Simpson's Paradox Interactive Toggle (Raw vs Hybrid)
  // -------------------------------------------------------
  function renderSimpsonChart(mode = "hybrid") {
    const ordered = [...D.simpson].sort((a, b) => b.hybrid_toan_loi_pct - a.hybrid_toan_loi_pct);
    const ctx = document.getElementById("simpsonChart").getContext("2d");
    if (simpsonChart) simpsonChart.destroy();

    if (mode === "raw") {
      simpsonChart = new Chart(ctx, {
        type: "bar",
        data: {
          labels: ordered.map((r) => r.ten_tieng_viet),
          datasets: [
            {
              label: "Tương quan Spearman thô toàn TP.HCM (bị nhiễu Quận)",
              data: ordered.map((r) => r.spearman_tho),
              backgroundColor: "#c5cacf",
              borderRadius: 6,
            },
            {
              label: "Sau khi loại trung bình Quận × Loại hình",
              data: ordered.map((r) => r.spearman_noi_nhom_quan_loaihinh),
              backgroundColor: "#16181b",
              borderRadius: 6,
            },
          ],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
          scales: {
            x: { min: -0.15, max: 0.6, title: { display: true, text: "Hệ số tương quan Spearman (ρ)" } },
          },
        },
      });
    } else {
      simpsonChart = new Chart(ctx, {
        type: "bar",
        data: {
          labels: ordered.map((r) => `${r.ten_tieng_viet} (${r.thuoc_do_hybrid})`),
          datasets: [
            {
              label: "% thay đổi đơn giá khi (1 + mật độ) tăng gấp đôi",
              data: ordered.map((r) => r.hybrid_toan_loi_pct),
              backgroundColor: ordered.map((r) =>
                r.p_hc3 >= 0.05 ? "#9aa0a8" : r.hybrid_toan_loi_pct > 0 ? "#0f766e" : "#dc2626"
              ),
              borderRadius: 6,
            },
          ],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          layout: { padding: { left: 12 } },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                label: (c) => {
                  const row = ordered[c.dataIndex];
                  return ` ${row.hybrid_toan_loi_pct >= 0 ? "+" : ""}${fmt(row.hybrid_toan_loi_pct, 2)}% (KTC 95%: ${fmt(row.hybrid_ci95_lo, 1)}% → ${fmt(row.hybrid_ci95_hi, 1)}% | p_cl=${row.p_ward_cluster < 0.0001 ? "<0,0001" : fmt(row.p_ward_cluster, 4)})`;
                },
              },
            },
          },
          scales: {
            x: {
              min: -13,
              max: 13,
              title: { display: true, text: "% thay đổi đơn giá (kiểm soát Quận, CBD, Diện tích, Kết cấu)" },
            },
          },
        },
      });
    }
  }

  // -------------------------------------------------------
  // 3. Model Benchmark Table (10 models)
  // -------------------------------------------------------
  function renderModelsTable() {
    const tbody = document.getElementById("modelsTableBody");
    const prettyName = {
      M_Hybrid_HCMC_3RingHC: "Hybrid HCMC + Y tế 3 vành đai (Mở rộng tối ưu)",
      M_Hybrid_HCMC_Main: "Hybrid HCMC Chính (6 nhóm chuẩn Wald, CV ≤ 400m)",
      M_Hybrid_HCMC_ParkBin400: "Hybrid HCMC (Công viên nhị phân ≤ 400m)",
      M_Hybrid_HCMC_TimeCBD: "Hybrid HCMC Gọn (CBD thuần thời gian xe máy)",
      M_NetCBD_Speed_Hav6G: "Chỉ nâng cấp CBD xe máy + tốc độ (6 nhóm chim bay)",
      M_Hav_6G_Baseline: "Baseline Haversine 1 km (6 nhóm chuẩn Wald)",
      M_Iso5m_Full_6G: "Đẳng thời 5 phút xe máy (full 6 nhóm)",
      M_Walk1km_Full_6G: "Đi bộ 1 km (full 6 nhóm)",
      M_Hybrid_Merged5G_Ref: "Đối chứng 5 nhóm (chưa tách Chợ vs Siêu thị)",
      M_Net1km_MC_Full_6G: "Xe máy khứ hồi 1 km (full 6 nhóm)",
    };

    tbody.innerHTML = D.models
      .map((m) => {
        const hi = m.ma_mo_hinh === "M_Hybrid_HCMC_Main" || m.ma_mo_hinh === "M_Hybrid_HCMC_3RingHC";
        const daicCls = m.delta_aic_vs_hav < 0 ? "badge-pos" : m.delta_aic_vs_hav === 0 ? "badge-neu" : "badge-neg";
        return `
        <tr class="${hi ? "row-highlight" : ""}">
          <td>${prettyName[m.ma_mo_hinh] || m.ma_mo_hinh}</td>
          <td class="num">${fmt(m.r2, 4)}</td>
          <td class="num">${fmt(m.adj_r2, 4)}</td>
          <td class="num">${fmt(m.aic, 1)}</td>
          <td class="num"><span class="badge ${daicCls}">${m.delta_aic_vs_hav > 0 ? "+" : ""}${fmt(m.delta_aic_vs_hav, 1)}</span></td>
          <td class="num">${fmt(m.cv5_r2, 4)}</td>
          <td class="num">${fmt(m.cv5_rmse_ln, 4)}</td>
          <td class="num">[${fmt(m.boot95_drmse_lo * 1000, 2)} ; ${fmt(m.boot95_drmse_hi * 1000, 2)}]</td>
        </tr>`;
      })
      .join("");
  }

  // -------------------------------------------------------
  // 4. Non-linear Distance Curve Interactive Explorer
  // -------------------------------------------------------
  function renderNonlinearChart(groupKey = "market_compare") {
    const ctx = document.getElementById("nonlinearChart").getContext("2d");
    if (nonlinearChart) nonlinearChart.destroy();
    const noteEl = document.getElementById("nonlinearNote");

    if (groupKey === "market_compare") {
      const cho = D.nonlinear.filter((r) => r.nhom === "traditional_market").sort((a, b) => a.thu_tu - b.thu_tu);
      const st = D.nonlinear.filter((r) => r.nhom === "modern_retail").sort((a, b) => a.thu_tu - b.thu_tu);
      nonlinearChart = new Chart(ctx, {
        type: "line",
        data: {
          labels: cho.map((r) => r.vanh_dai),
          datasets: [
            {
              label: "Chợ truyền thống (216 điểm — xe máy)",
              data: cho.map((r) => r.pct_effect),
              borderColor: "#dc2626",
              backgroundColor: "rgba(220,38,38,0.09)",
              borderWidth: 2.8,
              pointRadius: 5,
              pointBackgroundColor: "#ffffff",
              pointBorderColor: "#dc2626",
              pointBorderWidth: 2.2,
              tension: 0.25,
            },
            {
              label: "Bán lẻ hiện đại: Siêu thị & TTTM (581 điểm — xe máy)",
              data: st.map((r) => r.pct_effect),
              borderColor: "#0284c7",
              backgroundColor: "rgba(2,132,199,0.09)",
              borderWidth: 2.8,
              pointRadius: 5,
              pointBackgroundColor: "#ffffff",
              pointBorderColor: "#0284c7",
              pointBorderWidth: 2.2,
              tension: 0.25,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
          scales: {
            y: { title: { display: true, text: "% thay đổi đơn giá (so với mốc 1,2–2 km)" } },
          },
        },
      });
      noteEl.innerHTML =
        "<strong>Diễn giải:</strong> Hai đường cong đi ngược nhau hoàn toàn — sát Chợ truyền thống (0–500 m) bị kéo giảm tới <strong>-14,3% đến -14,7%</strong>, còn Bán lẻ hiện đại (Siêu thị/TTTM) giữ vững mức <strong>+7,6% đến +9,7%</strong> suốt 0–1,2 km và chỉ rơi thẳng đứng <strong>-21,2%</strong> khi quá xa > 2 km.";
    } else if (groupKey === "park") {
      const pk = D.nonlinear.filter((r) => r.nhom === "park").sort((a, b) => a.thu_tu - b.thu_tu);
      nonlinearChart = new Chart(ctx, {
        type: "line",
        data: {
          labels: pk.map((r) => r.vanh_dai),
          datasets: [
            {
              label: "Công viên — Đi bộ thực tế (% so với mốc > 1,5 km)",
              data: pk.map((r) => r.pct_effect),
              borderColor: "#0f766e",
              backgroundColor: "rgba(15,118,110,0.14)",
              fill: true,
              borderWidth: 2.8,
              pointRadius: 5.5,
              tension: 0.2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
          scales: { y: { title: { display: true, text: "% thay đổi đơn giá (so với > 1,5 km)" } } },
        },
      });
      noteEl.innerHTML =
        "<strong>Ngưỡng đi bộ nhiệt đới TP.HCM:</strong> Trong phạm vi đi bộ ngắn <strong>≤ 400 m</strong>, đơn giá tăng vọt <strong>+16,5% đến +24,1%</strong>; ngay khi vượt qua 400 m (400–600 m), hiệu ứng lập tức rớt hơn một nửa xuống chỉ còn <strong>+8,3%</strong>.";
    } else if (groupKey === "education") {
      const ed = D.nonlinear.filter((r) => r.nhom === "education").sort((a, b) => a.thu_tu - b.thu_tu);
      nonlinearChart = new Chart(ctx, {
        type: "line",
        data: {
          labels: ed.map((r) => r.vanh_dai),
          datasets: [
            {
              label: "Giáo dục (đã gộp dạy nghề) — % so với vùng trắng > 1,5 km",
              data: ed.map((r) => r.pct_effect),
              borderColor: "#0b4f8a",
              backgroundColor: "rgba(11,79,138,0.12)",
              fill: true,
              borderWidth: 2.8,
              pointRadius: 5.5,
              tension: 0.2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
          scales: { y: { title: { display: true, text: "% thay đổi đơn giá (so với > 1,5 km)" } } },
        },
      });
      noteEl.innerHTML =
        "<strong>Hiệu ứng bậc thang:</strong> Không cần sát cổng trường — toàn bộ dải <strong>0–1,5 km</strong> giữ mức cộng thêm ổn định <strong>+17,0% đến +21,0%</strong> so với vùng trắng trường học > 1,5 km, khớp với hành vi phụ huynh TP.HCM đưa đón con bằng xe máy trong 5 phút.";
    } else {
      const h = D.hc_3ring;
      nonlinearChart = new Chart(ctx, {
        type: "bar",
        data: {
          labels: ["Vành sát nhà (0 – 500 m)", "Vành cận kề (500 – 1.000 m)", "Vành mở rộng (1.000 – 2.000 m)"],
          datasets: [
            {
              label: "% thay đổi đơn giá khi mật độ Y tế trong vành đai tăng gấp đôi",
              data: [
                h.ln1p_hc_ring_0_500.pct_when_double,
                h.ln1p_hc_ring_500_1000.pct_when_double,
                h.ln1p_hc_ring_1000_2000.pct_when_double,
              ],
              backgroundColor: ["#94a3b8", "#b91c1c", "#ef4444"],
              borderRadius: 7,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
          scales: { y: { min: -9, max: 2, title: { display: true, text: "% thay đổi đơn giá" } } },
        },
      });
      noteEl.innerHTML =
        "<strong>Cơ chế bù trừ 2 chiều ở vành 0–500 m:</strong> Vành sát nhà trung tính (+0,07%, p=0,96) vì ngoại tác ồn/kẹt cổng viện bị cân bằng bởi lợi thế trục đường huyết mạch trung tâm phường và hệ sinh thái nhà thuốc/dịch vụ y tế. Ngoại tác âm tập trung mạnh nhất ở <strong>vành 500–1.000 m (-6,63%, p_cl < 0,0001)</strong> — nơi nhà nằm sâu trong khu dân cư quanh cụm nhiều bệnh viện nội đô.";
    }
  }

  // -------------------------------------------------------
  // 5. Interactive Hedonic Price Simulator (Exact M_Hybrid_HCMC_Main)
  // -------------------------------------------------------
  function initSimulator() {
    const P = D.simulator;
    const distSel = document.getElementById("simDistrict");
    const dists = Object.keys(P.district_effects).sort((a, b) => a.localeCompare(b, "vi"));
    distSel.innerHTML = dists.map((d) => `<option value="${d}">${d}</option>`).join("");
    distSel.value = "Quận Bình Thạnh";

    const fields = {
      type: document.getElementById("simType"),
      area: document.getElementById("simArea"),
      floors: document.getElementById("simFloors"),
      beds: document.getElementById("simBeds"),
      cbdKm: document.getElementById("simCbdKm"),
      cbdSpeed: document.getElementById("simCbdSpeed"),
      edu: document.getElementById("simEdu"),
      cho: document.getElementById("simCho"),
      retail: document.getElementById("simRetail"),
      park: document.getElementById("simPark"),
      hc: document.getElementById("simHc"),
      cult: document.getElementById("simCult"),
    };

    function applyDistrictDefaults(d) {
      const def = D.district_defaults[d];
      if (!def) return;
      fields.area.value = def.dien_tich;
      fields.floors.value = def.so_tang;
      fields.beds.value = def.so_pn;
      fields.cbdKm.value = def.cbd_km;
      fields.cbdSpeed.value = def.cbd_speed;
      fields.edu.value = def.edu_5m;
      fields.cho.value = def.cho_1k;
      fields.retail.value = def.st_1k;
      fields.park.value = def.park_400;
      fields.hc.value = def.hc_1k;
      fields.cult.value = def.cult_1k;
      computeSim();
    }

    function computeSim() {
      const d = distSel.value;
      const isFront = fields.type.value === "frontage" ? 1 : 0;
      const area = Math.max(15, parseFloat(fields.area.value) || 80);
      const floors = Math.max(1, parseFloat(fields.floors.value) || 3);
      const beds = Math.max(0, parseFloat(fields.beds.value) || 3);
      const cbdKm = Math.max(0.2, parseFloat(fields.cbdKm.value) || 5);
      const cbdSpeed = Math.max(10, parseFloat(fields.cbdSpeed.value) || 21);
      const edu = Math.max(0, parseInt(fields.edu.value, 10) || 0);
      const cho = Math.max(0, parseInt(fields.cho.value, 10) || 0);
      const retail = Math.max(0, parseInt(fields.retail.value, 10) || 0);
      const park = Math.max(0, parseInt(fields.park.value, 10) || 0);
      const hc = Math.max(0, parseInt(fields.hc.value, 10) || 0);
      const cult = Math.max(0, parseInt(fields.cult.value, 10) || 0);

      document.getElementById("valCbdKm").textContent = `${fmt(cbdKm, 1)} km`;
      document.getElementById("valCbdSpeed").textContent = `${fmt(cbdSpeed, 1)} km/h (~${fmt((cbdKm / cbdSpeed) * 60, 1)} p)`;
      document.getElementById("valEdu").textContent = `${edu}`;
      document.getElementById("valCho").textContent = `${cho}`;
      document.getElementById("valRetail").textContent = `${retail}`;
      document.getElementById("valPark").textContent = `${park}`;
      document.getElementById("valHc").textContent = `${hc}`;
      document.getElementById("valCult").textContent = `${cult}`;

      const lnY =
        P.intercept +
        (P.district_effects[d] || 0) +
        P.is_frontage * isFront +
        P.ln_dien_tich * Math.log(area) +
        P.so_tang_imp * floors +
        P.ln1p_so_pn_imp * Math.log1p(beds) +
        P.ln_net_cbd_km * Math.log(cbdKm) +
        P.mc_speed_cbd_kmh * cbdSpeed +
        P.ln1p_iso_education_5min * Math.log1p(edu) +
        P.ln1p_net_traditional_market_1000m * Math.log1p(cho) +
        P.ln1p_net_modern_retail_1000m * Math.log1p(retail) +
        P.ln1p_walk_park_400m * Math.log1p(park) +
        P.ln1p_hav_healthcare_1000m * Math.log1p(hc) +
        P.ln1p_net_culture_tourism_1000m * Math.log1p(cult);

      const priceM2 = Math.exp(lnY) * P.smearing;
      const totalBillion = (priceM2 * area) / 1000.0;

      document.getElementById("simPriceM2").textContent = `${fmt(priceM2, 1)} triệu/m²`;
      document.getElementById("simTotalPrice").textContent = `Tổng giá ước tính: ~${fmt(totalBillion, 2)} tỷ đồng (${fmt(area, 0)} m²)`;

      // So sánh hiệu ứng biên của các nhóm tiện ích đang chọn so với mức 0
      const pctFromLog = (beta, x) => (Math.exp(beta * Math.log1p(x)) - 1) * 100;
      const rows = [
        ["Công viên (≤ 400 m đi bộ)", pctFromLog(P.ln1p_walk_park_400m, park)],
        ["Giáo dục (5 phút xe máy)", pctFromLog(P.ln1p_iso_education_5min, edu)],
        ["Văn hóa – Du lịch (xe máy 1 km)", pctFromLog(P.ln1p_net_culture_tourism_1000m, cult)],
        ["Bán lẻ hiện đại ST & TTTM (1 km)", pctFromLog(P.ln1p_net_modern_retail_1000m, retail)],
        ["Y tế (chim bay 1 km)", pctFromLog(P.ln1p_hav_healthcare_1000m, hc)],
        ["Chợ truyền thống (xe máy 1 km)", pctFromLog(P.ln1p_net_traditional_market_1000m, cho)],
      ];
      document.getElementById("simBreakdown").innerHTML = rows
        .map(
          ([lbl, pct]) => `
        <div class="sim-breakdown-row">
          <span>${lbl}</span>
          <strong class="mono">${pct >= 0 ? "+" : ""}${fmt(pct, 1)}%</strong>
        </div>`
        )
        .join("");
    }

    distSel.addEventListener("change", () => applyDistrictDefaults(distSel.value));
    Object.values(fields).forEach((el) => el.addEventListener("input", computeSim));
    document.getElementById("simResetBtn").addEventListener("click", () => applyDistrictDefaults(distSel.value));
    applyDistrictDefaults(distSel.value);
  }

  // -------------------------------------------------------
  // 6. Wire Tabs & Lightbox Zoom
  // -------------------------------------------------------
  function setupTabs(containerId, callback) {
    const group = document.getElementById(containerId);
    if (!group) return;
    group.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        group.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        callback(btn.dataset.val);
      });
    });
  }

  function setupLightbox() {
    const lb = document.getElementById("lightbox");
    const lbImg = document.getElementById("lightboxImg");
    document.querySelectorAll(".zoomable").forEach((img) => {
      img.addEventListener("click", () => {
        lbImg.src = img.src;
        lb.classList.add("open");
      });
    });
    lb.addEventListener("click", () => lb.classList.remove("open"));
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") lb.classList.remove("open");
    });
  }

  // Boot
  renderDistrictSection("gia_trung_vi_thuc_te_tr_m2");
  renderSimpsonChart("hybrid");
  renderModelsTable();
  renderNonlinearChart("market_compare");
  initSimulator();
  setupLightbox();

  setupTabs("districtTabs", renderDistrictSection);
  setupTabs("simpsonTabs", renderSimpsonChart);
  setupTabs("nonlinearTabs", renderNonlinearChart);
})();
