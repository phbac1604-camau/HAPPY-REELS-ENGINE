/* HAPPY SOCIAL AI FACTORY 20.0 — Public Cloud Dashboard (Zero-Secret Architecture)
 * Không nhúng bất kỳ API key, Access Token hay dữ liệu bình luận cá nhân nào trên trang công khai.
 * Mọi lệnh điều hành từ xa gọi thật tới GitHub Actions REST API (workflow_dispatch) khi quản trị viên
 * nhập Fine-grained PAT trong phiên làm việc (sessionStorage), hoặc mở trực tiếp kho quản trị riêng tư.
 */
(function () {
  "use strict";

  const MENU_ITEMS = [
    { id: "overview", label: "1. Tổng quan" },
    { id: "fanpages", label: "2. Quản lý Fanpage" },
    { id: "agents", label: "3. AI Command Center" },
    { id: "trends", label: "4. Săn Hot Trend" },
    { id: "strategy", label: "5. Chiến lược nội dung" },
    { id: "studio", label: "6. Xưởng Reels" },
    { id: "images", label: "7. Kho hình ảnh" },
    { id: "broll", label: "8. Kho video nền" },
    { id: "audio", label: "9. Kho âm thanh" },
    { id: "workflows", label: "10. Workflow Builder" },
    { id: "schedule", label: "11. Lịch đăng bài" },
    { id: "comments", label: "12. Quản lý bình luận" },
    { id: "analytics", label: "13. Phân tích hiệu suất" },
    { id: "learning", label: "14. AI tự học" },
    { id: "reports", label: "15. Báo cáo" },
    { id: "logs", label: "16. Nhật ký hệ thống" },
    { id: "costs", label: "17. Quản lý chi phí" },
    { id: "settings", label: "18. Cài đặt" },
  ];

  const FANPAGES = [
    { id: "dieumayman68", name: "Điều May Mắn", url: "https://www.facebook.com/dieumayman68/", spirit: "Niềm hy vọng, năng lượng tích cực, cơ hội, sự tử tế", palettes: ["vang_le_hoi", "cam_hoang_hon"], hashtags: ["#DieuMayMan", "#NangLuongTichCuc", "#SuTuTe"] },
    { id: "tienbuoc68", name: "Tiến Bước", url: "https://www.facebook.com/tienbuoc68/", spirit: "Kỷ luật, nghị lực, vượt khó, phát triển bản thân", palettes: ["cam_hoang_hon", "xanh_duong"], hashtags: ["#TienBuoc", "#KyLuatBanThan", "#NghiLuc"] },
    { id: "longbieton68", name: "Lòng Biết Ơn", url: "https://www.facebook.com/longbieton68/", spirit: "Gia đình, cha mẹ, tình thân, trân trọng hiện tại", palettes: ["hong_dao", "vang_le_hoi"], hashtags: ["#LongBietOn", "#GiaDinh", "#ChaMe"] },
    { id: "songthuannhip68", name: "Sống Thuận Nhịp", url: "https://www.facebook.com/songthuannhip68/", spirit: "Sống chậm, cân bằng, bình an, buông bỏ", palettes: ["xanh_la_cay", "xanh_ngoc_bich"], hashtags: ["#SongThuanNhip", "#SongCham", "#BinhAn"] },
    { id: "dieutuyetvoi168", name: "Điều Tuyệt Vời", url: "https://www.facebook.com/dieutuyetvoi168/", spirit: "Bài học cuộc sống, niềm vui, trưởng thành", palettes: ["vang_le_hoi", "hong_dao"], hashtags: ["#DieuTuyetVoi", "#BaiHocCuocSong", "#TruongThanh"] },
    { id: "thiennhien68", name: "Thiên Nhiên", url: "https://www.facebook.com/thiennhien68/", spirit: "Cảnh đẹp, thư giãn, âm thanh tự nhiên, tĩnh lặng", palettes: ["xanh_la_cay", "xanh_duong"], hashtags: ["#ThienNhien", "#ThuGian", "#TinhLang"] },
  ];

  const AGENTS_12 = [
    { id: "ceo", name: "CEO Agent", role: "Điều phối 18 Reels/ngày, tồn kho 48h & ngân sách Zero-Cost", timeout: "30s", retries: 1 },
    { id: "research", name: "Research Agent", role: "Săn xu hướng nội bộ, lịch sự kiện VN & Google Trends RSS", timeout: "45s", retries: 2 },
    { id: "analytics", name: "Analytics Agent", role: "Đồng bộ Meta Insights 7/30/90d, chuẩn hóa theo độ tuổi bài đăng", timeout: "90s", retries: 2 },
    { id: "strategy", name: "Strategy Agent", role: "Lập ma trận 70% hiệu quả - 20% xu hướng - 10% thử nghiệm", timeout: "45s", retries: 2 },
    { id: "copywriter", name: "Copywriter Agent", role: "Soạn Hook, nội dung video, Caption, Hashtag & câu hỏi mở", timeout: "90s", retries: 2 },
    { id: "designer", name: "Designer Agent", role: "Kết xuất lớp phủ PNG 1080×1920 theo bảng màu V50/V70", timeout: "60s", retries: 2 },
    { id: "video_producer", name: "Video Producer Agent", role: "Dựng MP4 dọc 1080×1920 loop 16s (LOCAL / CLOUD / HYBRID)", timeout: "300s", retries: 1 },
    { id: "quality_control", name: "Quality Control Agent", role: "Kiểm định FFprobe/FFmpeg (9:16, audio, SHA-256, chống nhầm kênh)", timeout: "120s", retries: 1 },
    { id: "publisher", name: "Publisher Agent", role: "Đặt lịch trước 48h / xuất bản qua Meta Reels API (mặc định Dry Run)", timeout: "180s", retries: 2 },
    { id: "community", name: "Community Agent", role: "Phân loại 8 nhóm bình luận, tự trả lời an toàn, chuyển nhạy cảm duyệt", timeout: "90s", retries: 2 },
    { id: "learning", name: "Learning Agent", role: "Cập nhật Adaptive Brain V70 từ dữ liệu thật kèm rollback", timeout: "60s", retries: 1 },
    { id: "technician", name: "Technician Agent", role: "Theo dõi sức khỏe hệ thống, Zero-Cost & AI Self-Healing", timeout: "45s", retries: 1 },
  ];

  const ALLOWED_NODE_TYPES = [
    "Trigger", "Schedule", "FacebookInsights", "TrendResearch",
    "AIPrompt", "ScriptGenerator", "ImageRenderer", "VideoRenderer",
    "QualityControl", "Condition", "HumanApproval", "Publish",
    "CommentReply", "Learning", "Report", "Notification",
  ];

  const FORBIDDEN_KEYS = ["code", "python_code", "eval", "exec", "shell", "cmd", "powershell", "bash"];

  const state = {
    activeScreen: "overview",
    repoOwner: localStorage.getItem("hsaf20_owner") || "phbac1604-camau",
    repoName: localStorage.getItem("hsaf20_repo") || "HAPPY-REELS-ENGINE",
    repoBranch: localStorage.getItem("hsaf20_branch") || "main",
    sessionPat: sessionStorage.getItem("hsaf20_pat") || "",
    loadedReport: null,
    loadedTrends: null,
    logs: [
      `[${new Date().toISOString()}] Khởi động giao diện HAPPY SOCIAL AI FACTORY 20.0 (Kiến trúc Zero-Secret).`,
    ],
    workflow: makeSampleWorkflow("dieumayman68"),
  };

  function makeSampleWorkflow(fanpageId) {
    const fp = FANPAGES.find((f) => f.id === fanpageId) || FANPAGES[0];
    return {
      workflow_id: `autopilot_${fp.id}_v20`,
      name: `Quy trình Cloud Autopilot — ${fp.name}`,
      fanpage_id: fp.id,
      timezone: "Asia/Ho_Chi_Minh",
      entry_node: "n_schedule",
      nodes: [
        { id: "n_schedule", type: "Schedule", config: { slots: ["06:30", "11:30", "19:30"] } },
        { id: "n_insights", type: "FacebookInsights", config: { days: 30, on_error: "continue" } },
        { id: "n_trends", type: "TrendResearch", config: { geo: "VN" } },
        { id: "n_script", type: "ScriptGenerator", config: { reels_count: 3, mix: "70-20-10" } },
        { id: "n_img", type: "ImageRenderer", config: { resolution: "1080x1920", palettes: fp.palettes } },
        { id: "n_vid", type: "VideoRenderer", config: { duration_sec: 16.0, mode: "CLOUD", max_iterations: 2 } },
        { id: "n_qc", type: "QualityControl", config: { require_9x16: true, require_audio: true } },
        { id: "n_cond_qc", type: "Condition", config: { field: "qc_passed", operator: "==", value: true } },
        { id: "n_approval", type: "HumanApproval", config: { required_when_first_live: true } },
        { id: "n_publish", type: "Publish", config: { dry_run_default: true, lead_hours: 48 } },
        { id: "n_report", type: "Report", config: { formats: ["html", "json", "xlsx"] } },
      ],
      edges: [
        { from: "n_schedule", to: "n_insights" },
        { from: "n_insights", to: "n_trends" },
        { from: "n_trends", to: "n_script" },
        { from: "n_script", to: "n_img" },
        { from: "n_img", to: "n_vid" },
        { from: "n_vid", to: "n_qc" },
        { from: "n_qc", to: "n_cond_qc" },
        { from: "n_cond_qc", to: "n_approval", when: "true" },
        { from: "n_approval", to: "n_publish" },
        { from: "n_publish", to: "n_report" },
      ],
    };
  }

  function addLog(msg) {
    state.logs.unshift(`[${new Date().toLocaleTimeString("vi-VN")}] ${msg}`);
    state.logs = state.logs.slice(0, 80);
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function engineActionsUrl() {
    return `https://github.com/${encodeURIComponent(state.repoOwner)}/${encodeURIComponent(state.repoName)}/actions`;
  }

  async function triggerGitHubWorkflow(workflowFile, inputs = {}) {
    if (!state.sessionPat) {
      addLog(`Chưa nhập PAT phiên làm việc — chuyển hướng sang GitHub Actions (${workflowFile}).`);
      alert(
        `Chưa kết nối PAT phiên làm việc.\n\nBạn có thể:\n1. Vào mục "18. Cài đặt" nhập Fine-grained PAT (chỉ lưu tạm trong phiên trình duyệt), hoặc\n2. Mở trực tiếp trang GitHub Actions riêng tư để bấm Run workflow (${workflowFile}).`
      );
      window.open(`${engineActionsUrl()}/workflows/${encodeURIComponent(workflowFile)}`, "_blank", "noopener");
      return;
    }
    const url = `https://api.github.com/repos/${encodeURIComponent(state.repoOwner)}/${encodeURIComponent(state.repoName)}/actions/workflows/${encodeURIComponent(workflowFile)}/dispatches`;
    try {
      const resp = await fetch(url, {
        method: "POST",
        headers: {
          Accept: "application/vnd.github+json",
          Authorization: `Bearer ${state.sessionPat}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ ref: state.repoBranch, inputs }),
      });
      if (resp.status === 204) {
        addLog(`✅ Đã kích hoạt thật workflow_dispatch: ${workflowFile}`);
        alert(`✅ Đã gửi lệnh chạy thật "${workflowFile}" lên GitHub Actions (${state.repoOwner}/${state.repoName}).`);
      } else {
        const txt = await resp.text();
        addLog(`❌ Lỗi kích hoạt ${workflowFile} (HTTP ${resp.status}): ${txt.slice(0, 140)}`);
        alert(`❌ GitHub API trả về HTTP ${resp.status}: ${txt.slice(0, 200)}`);
      }
    } catch (err) {
      addLog(`❌ Lỗi kết nối GitHub API: ${err.message}`);
      alert(`❌ Lỗi kết nối mạng tới GitHub API: ${err.message}`);
    }
  }

  function updateConnectionBadge() {
    const pill = document.getElementById("connStatusPill");
    if (state.sessionPat) {
      pill.className = "conn-pill connected";
      pill.textContent = `🔗 Đã nối phiên: ${state.repoOwner}/${state.repoName}`;
    } else {
      pill.className = "conn-pill disconnected";
      pill.textContent = "⚠️ Chưa kết nối PAT (chế độ xem & mở GitHub Actions)";
    }
  }

  function validateWorkflowClient(wf) {
    const errors = [];
    if (!wf || !Array.isArray(wf.nodes) || wf.nodes.length === 0) {
      return { valid: false, errors: ["Workflow phải có ít nhất 1 node."] };
    }
    const ids = new Set();
    for (const n of wf.nodes) {
      if (!n.id) errors.push("Có node thiếu id.");
      if (ids.has(n.id)) errors.push(`Trùng node id: ${n.id}`);
      ids.add(n.id);
      if (!ALLOWED_NODE_TYPES.includes(n.type)) {
        errors.push(`Loại node bị chặn (không cho phép mã tùy ý): ${n.type}`);
      }
      const cfg = n.config || {};
      for (const k of Object.keys(cfg)) {
        if (FORBIDDEN_KEYS.includes(k.toLowerCase())) {
          errors.push(`Node ${n.id} chứa trường cấm thực thi mã tùy ý: ${k}`);
        }
      }
      if (Number(cfg.max_iterations || 1) > 10) {
        errors.push(`Node ${n.id} vượt giới hạn vòng lặp tối đa (<= 10).`);
      }
    }
    for (const e of wf.edges || []) {
      if (!ids.has(e.from) || !ids.has(e.to)) {
        errors.push(`Liên kết nối tới node không tồn tại: ${e.from} -> ${e.to}`);
      }
    }
    return { valid: errors.length === 0, errors };
  }

  function renderNav() {
    const nav = document.getElementById("navMenu");
    nav.innerHTML = MENU_ITEMS.map(
      (m) => `<button class="nav-btn ${state.activeScreen === m.id ? "active" : ""}" data-screen="${m.id}">${esc(m.label)}</button>`
    ).join("");
    nav.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeScreen = btn.dataset.screen;
        document.getElementById("sidebar").classList.remove("open");
        renderNav();
        renderMain();
      });
    });
  }

  function renderMain() {
    const item = MENU_ITEMS.find((m) => m.id === state.activeScreen) || MENU_ITEMS[0];
    document.getElementById("screenTitle").textContent = item.label;
    updateConnectionBadge();
    const view = document.getElementById("mainView");

    switch (state.activeScreen) {
      case "overview":
        view.innerHTML = `
          <div class="kpi-grid">
            <div class="card"><div class="muted">Fanpage quản lý</div><div class="kpi-val">6 Kênh</div><div class="muted">Độc lập Brand DNA V70</div></div>
            <div class="card"><div class="muted">Mục tiêu xuất bản</div><div class="kpi-val">18 Reels/ngày</div><div class="muted">540 Reels / 30 ngày</div></div>
            <div class="card"><div class="muted">Khung giờ chuẩn (VN)</div><div class="kpi-val">06:30 • 11:30 • 19:30</div><div class="muted">Asia/Ho_Chi_Minh</div></div>
            <div class="card"><div class="muted">Kho dự phòng mục tiêu</div><div class="kpi-val">24h – 48h</div><div class="muted">Mặc định an toàn: DRY RUN</div></div>
          </div>
          <div class="card">
            <h2>Trung tâm điều hành Cloud Autopilot (Không cần bật PC 24/24)</h2>
            <p class="muted">Website công khai tuân thủ nghiêm ngặt nguyên tắc Zero-Secret: không chứa API key, Access Token hay dữ liệu bình luận cá nhân. Sử dụng GitHub Actions <code>workflow_dispatch</code> trên kho riêng tư <b>${esc(state.repoOwner)}/${esc(state.repoName)}</b> để chạy tác vụ thực tế.</p>
            <div class="btn-group">
              <button class="btn" data-wf="content_factory.yml">⚡ Chạy Content Factory (18 Reels)</button>
              <button class="btn" data-wf="video_production.yml">🎬 Dựng Video Cloud Headless</button>
              <button class="btn" data-wf="reels_publish.yml">📤 Kiểm tra & Đặt lịch xuất bản (Dry Run)</button>
              <button class="btn secondary" data-wf="system_health.yml">🩺 Kiểm tra sức khỏe hệ thống</button>
              <a class="btn secondary" href="${esc(engineActionsUrl())}" target="_blank" rel="noopener">🔐 Mở GitHub Actions Riêng Tư</a>
            </div>
          </div>
          <div class="card">
            <h3>6 Fanpage mục tiêu</h3>
            <table>
              <thead><tr><th>Fanpage</th><th>Username</th><th>Định hướng V70</th><th>Liên kết chính thức</th></tr></thead>
              <tbody>
                ${FANPAGES.map((f) => `<tr><td><b>${esc(f.name)}</b></td><td><code>${esc(f.id)}</code></td><td>${esc(f.spirit)}</td><td><a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.url)}</a></td></tr>`).join("")}
              </tbody>
            </table>
          </div>`;
        break;

      case "fanpages":
        view.innerHTML = `
          <div class="card">
            <h2>Quản lý 6 Fanpage & Xác thực Meta Graph API</h2>
            <p class="muted">Page ID và quyền quản trị (<code>pages_show_list</code>, <code>pages_manage_posts</code>, <code>read_insights</code>...) được đối chiếu bằng Meta Graph API chính thức và lưu trong GitHub Secrets / Windows Credential Manager — không lưu mật khẩu Facebook, không lấy cookie.</p>
            <div class="btn-group">
              <button class="btn" data-wf="system_health.yml">🔍 Kiểm tra Token & Quyền Fanpage (Cloud)</button>
              <a class="btn secondary" href="https://developers.facebook.com/tools/debug/accesstoken/" target="_blank" rel="noopener">🛡️ Công cụ kiểm tra Token chính thức của Meta</a>
            </div>
          </div>
          <div class="grid-3">
            ${FANPAGES.map((f) => `
              <div class="card">
                <h3>${esc(f.name)}</h3>
                <p class="muted">${esc(f.spirit)}</p>
                <p><span class="tag">06:30</span> <span class="tag">11:30</span> <span class="tag">19:30</span></p>
                <p class="muted">Hashtag: ${esc(f.hashtags.join(" "))}</p>
                <a class="btn secondary" href="${esc(f.url)}" target="_blank" rel="noopener">Mở Fanpage</a>
              </div>`).join("")}
          </div>`;
        break;

      case "agents":
        view.innerHTML = `
          <div class="card">
            <h2>AI Command Center — 12 AI Agent chuyên biệt</h2>
            <p class="muted">Các Agent chia sẻ chung hạn mức mô hình qua <code>ZeroCostManager</code>, có giới hạn timeout, số lần thử lại và điều kiện dừng an toàn.</p>
          </div>
          <div class="grid-3">
            ${AGENTS_12.map((a) => `
              <div class="card">
                <span class="tag">${esc(a.id.toUpperCase())}</span>
                <h3 style="margin-top:8px">${esc(a.name)}</h3>
                <p class="muted">${esc(a.role)}</p>
                <div class="muted">⏱️ Timeout: <b>${esc(a.timeout)}</b> • 🔄 Tối đa thử lại: <b>${a.retries}</b></div>
              </div>`).join("")}
          </div>`;
        break;

      case "trends":
        view.innerHTML = `
          <div class="card">
            <h2>Săn Hot Trend (Phân biệt rõ Xu hướng kiểm chứng & Giả thuyết AI)</h2>
            <p class="muted">Không tự nhận nội dung đang viral nếu chưa có bằng chứng từ dữ liệu 6 Fanpage, lịch sự kiện Việt Nam hoặc Google Trends RSS công khai.</p>
            <div class="btn-group">
              <button class="btn" data-wf="trend_research.yml">🔥 Chạy Trend Research trên Cloud</button>
              <label class="btn secondary" style="cursor:pointer">📂 Mở file trend_memory.json cục bộ <input type="file" id="fileTrendInput" accept=".json" style="display:none" /></label>
            </div>
          </div>
          <div class="card">
            <h3>Dữ liệu xu hướng đang nạp trong phiên</h3>
            ${state.loadedTrends ? `<pre class="codebox">${esc(JSON.stringify(state.loadedTrends, null, 2))}</pre>` : `<p class="muted">Chưa nạp tệp <code>trend_memory.json</code> trong phiên trình duyệt này.</p>`}
          </div>`;
        break;

      case "strategy":
        view.innerHTML = `
          <div class="card">
            <h2>Chiến lược nội dung 70 – 20 – 10 & Kiểm tra chống câu kéo tương tác</h2>
            <p class="muted">70% nhóm nội dung đã chứng minh hiệu quả • 20% xu hướng mới phù hợp • 10% thử nghiệm sáng tạo. Cấm cụm từ câu kéo giả tạo ("bình luận số...", lời hứa tài chính/sức khỏe vô căn cứ).</p>
            <label>Kiểm tra nhanh Hook / Caption trước khi đưa vào xưởng:</label>
            <textarea id="txtCaptionCheck" rows="4" placeholder="Nhập thử Hook + Caption + Hashtag tiếng Việt để kiểm tra tiêu chuẩn an toàn..."></textarea>
            <div class="btn-group">
              <button class="btn" id="btnValidateCopy">✅ Kiểm tra chuẩn nội dung 20.0</button>
            </div>
            <div id="copyCheckResult" class="muted" style="margin-top:10px"></div>
          </div>`;
        break;

      case "studio":
        view.innerHTML = `
          <div class="card">
            <h2>Xưởng Reels Đa Chế Độ (LOCAL • CLOUD • HYBRID)</h2>
            <div class="grid-3">
              <div class="card"><h3>🖥️ LOCAL</h3><p class="muted">Dùng <code>01_Reels_AI_Studio_Pro.py</code>, Engine HTML V50 và Google Flow khi mở máy cá nhân.</p></div>
              <div class="card"><h3>☁️ CLOUD</h3><p class="muted">Dùng <code>cloud_video_renderer.py</code> (Pillow + FFmpeg headless) trên GitHub Actions, xuất MP4 1080×1920 loop 16s.</p></div>
              <div class="card"><h3>🔄 HYBRID</h3><p class="muted">Tự động phối hợp kho B-Roll đã dựng sẵn từ máy cá nhân với Cloud Renderer khi hạn mức vượt 80%.</p></div>
            </div>
            <div class="btn-group">
              <button class="btn" data-wf="content_factory.yml">1️⃣ Lập kế hoạch 18 Reels</button>
              <button class="btn" data-wf="video_production.yml">2️⃣ Render Video Headless trên Cloud</button>
            </div>
          </div>`;
        break;

      case "images":
        view.innerHTML = `
          <div class="card">
            <h2>Kho hình ảnh Overlay 1080×1920 & Bảng màu V50/V70</h2>
            <p class="muted">Kiểm tra quyền font trước khi phân phối: ưu tiên font SIL OFL (Be Vietnam Pro, Noto Sans, DejaVu Sans); tuyệt đối không đóng gói file font độc quyền của hệ điều hành lên kho công khai.</p>
            <div class="grid-3">
              <div class="card"><span class="tag">vang_le_hoi</span><p class="muted">Ấm áp, hy vọng — Điều May Mắn, Lòng Biết Ơn</p></div>
              <div class="card"><span class="tag">cam_hoang_hon</span><p class="muted">Mạnh mẽ, hành động — Tiến Bước</p></div>
              <div class="card"><span class="tag">xanh_la_cay / xanh_ngoc_bich</span><p class="muted">Tĩnh lặng, chữa lành — Sống Thuận Nhịp, Thiên Nhiên</p></div>
            </div>
          </div>`;
        break;

      case "broll":
        view.innerHTML = `
          <div class="card">
            <h2>Kho video nền (B-Roll dọc 9:16 có quyền sử dụng)</h2>
            <p class="muted">Chỉ sử dụng video gốc tự tạo, kho video đã cấp phép rõ ràng hoặc nền chuyển động tổng hợp bằng FFmpeg <code>lavfi</code> trong <code>cloud_video_renderer.py</code>. Không sao chép video viral của người khác.</p>
            <div class="btn-group">
              <button class="btn" data-wf="inventory_check.yml">📦 Kiểm tra tồn kho video dự phòng 48h</button>
            </div>
          </div>`;
        break;

      case "audio":
        view.innerHTML = `
          <div class="card">
            <h2>Kho âm thanh bản quyền sạch</h2>
            <p class="muted">Tất cả video phải có luồng âm thanh AAC hợp lệ (kiểm tra tự động bởi <code>video_quality_checker.py</code>) từ kho nhạc miễn phí bản quyền thương mại hoặc âm thanh ambient tổng hợp sạch.</p>
          </div>`;
        break;

      case "workflows": {
        const chk = validateWorkflowClient(state.workflow);
        view.innerHTML = `
          <div class="card">
            <h2>Workflow Builder (Node-based DAG • Chặn mã tùy ý)</h2>
            <div class="grid-2">
              <div>
                <label>Chọn Workflow mẫu theo Fanpage:</label>
                <select id="selSampleWf">
                  ${FANPAGES.map((f) => `<option value="${esc(f.id)}" ${state.workflow.fanpage_id === f.id ? "selected" : ""}>${esc(f.name)} (${esc(f.id)})</option>`).join("")}
                </select>
              </div>
              <div>
                <label>Thêm Node chuẩn vào cuối quy trình:</label>
                <div style="display:flex;gap:8px">
                  <select id="selNewNodeType">
                    ${ALLOWED_NODE_TYPES.map((t) => `<option value="${t}">${t}</option>`).join("")}
                  </select>
                  <button class="btn" id="btnAddNode">+ Thêm Node</button>
                </div>
              </div>
            </div>
            <div class="btn-group">
              <button class="btn secondary" id="btnExportWf">💾 Xuất Workflow JSON</button>
              <label class="btn secondary" style="cursor:pointer">📂 Nhập Workflow JSON <input type="file" id="fileImportWf" accept=".json" style="display:none" /></label>
            </div>
            <p style="margin-top:10px">Trạng thái kiểm định DAG: <b style="color:${chk.valid ? "var(--success)" : "var(--danger)"}">${chk.valid ? "✅ Hợp lệ (0 lỗi bảo mật)" : "❌ " + esc(chk.errors.join("; "))}</b></p>
          </div>
          <div class="grid-2">
            <div class="card">
              <h3>Danh sách Node (${state.workflow.nodes.length})</h3>
              <div class="node-list">
                ${state.workflow.nodes.map((n, idx) => `
                  <div class="node-item">
                    <div><b>#${idx + 1} [${esc(n.type)}]</b> <code>${esc(n.id)}</code><div class="muted">${esc(JSON.stringify(n.config || {}))}</div></div>
                    <button class="btn danger" data-del-node="${esc(n.id)}" style="padding:5px 10px">Xóa</button>
                  </div>`).join("")}
              </div>
            </div>
            <div class="card">
              <h3>Mã JSON Workflow thực tế</h3>
              <pre class="codebox">${esc(JSON.stringify(state.workflow, null, 2))}</pre>
            </div>
          </div>`;
        break;
      }

      case "schedule":
        view.innerHTML = `
          <div class="card">
            <h2>Lịch đăng bài tự động (Asia/Ho_Chi_Minh)</h2>
            <table>
              <thead><tr><th>Khung giờ</th><th>Tác vụ hệ thống</th><th>Số lượng</th><th>Workflow đảm nhiệm</th></tr></thead>
              <tbody>
                <tr><td>04:00</td><td>Đồng bộ hiệu suất Meta Insights</td><td>6 Fanpage</td><td><code>daily_analytics.yml</code></td></tr>
                <tr><td>04:30</td><td>Nghiên cứu xu hướng mới</td><td>Toàn hệ thống</td><td><code>trend_research.yml</code></td></tr>
                <tr><td>05:00</td><td>Lập kế hoạch & sản xuất bổ sung kho 48h</td><td>18 Reels</td><td><code>content_factory.yml</code> + <code>video_production.yml</code></td></tr>
                <tr><td><b>06:30</b></td><td>Xuất bản khung sáng</td><td>6 Reels (1/kênh)</td><td><code>reels_publish.yml</code></td></tr>
                <tr><td><b>11:30</b></td><td>Xuất bản khung trưa</td><td>6 Reels (1/kênh)</td><td><code>reels_publish.yml</code></td></tr>
                <tr><td><b>19:30</b></td><td>Xuất bản khung tối</td><td>6 Reels (1/kênh)</td><td><code>reels_publish.yml</code></td></tr>
                <tr><td>21:30</td><td>Cập nhật Adaptive Brain V70</td><td>6 hồ sơ kênh</td><td><code>daily_learning.yml</code></td></tr>
                <tr><td>22:00</td><td>Xuất báo cáo HTML, JSON & Excel</td><td>1 bộ báo cáo</td><td><code>daily_report.yml</code></td></tr>
              </tbody>
            </table>
            <p class="muted" style="margin-top:10px">Lưu ý kỹ thuật: Ưu tiên đặt lịch trước 48h trực tiếp trên Meta Reels API (<code>SCHEDULED</code>). Khi xuất bản qua lịch cron của GitHub Actions, thời điểm khởi chạy thực tế của GitHub có thể chênh lệch vài phút vào giờ cao điểm.</p>
          </div>`;
        break;

      case "comments":
        view.innerHTML = `
          <div class="card">
            <h2>Quản lý bình luận (AI Community Manager)</h2>
            <p class="muted">Bảo mật quyền riêng tư: Website công khai KHÔNG hiển thị tên hay nội dung cá nhân của người bình luận. Việc đọc và trả lời bình luận chạy trong kho riêng tư <code>community_manager.yml</code>.</p>
            <ul>
              <li><b>Tự động phản hồi (1 lần duy nhất):</b> Lời cảm ơn, Lời chúc, Chia sẻ trải nghiệm tích cực, Câu hỏi thông tin cơ bản.</li>
              <li><b>Chuyển hàng đợi Quản trị viên duyệt:</b> Khiếu nại, Góp ý chuyên môn, Nội dung nhạy cảm.</li>
              <li><b>Bỏ qua / lọc tự động:</b> Spam, liên kết độc hại.</li>
            </ul>
            <button class="btn" data-wf="community_manager.yml">💬 Chạy đồng bộ & xử lý bình luận an toàn</button>
          </div>`;
        break;

      case "analytics":
      case "reports":
        view.innerHTML = `
          <div class="card">
            <h2>${state.activeScreen === "analytics" ? "Phân tích hiệu suất thực tế" : "Báo cáo tổng hợp 22:00 hằng ngày"}</h2>
            <p class="muted">Dữ liệu Insights riêng tư không lưu trên GitHub Pages công khai. Hãy nạp file <code>Bao_Cao_Ngay_*.json</code> xuất từ kho riêng tư để xem trực tiếp trên trình duyệt (chỉ xử lý trong RAM, không tải lên máy chủ nào).</p>
            <div class="btn-group">
              <label class="btn" style="cursor:pointer">📂 Mở file Bao_Cao_Ngay_*.json <input type="file" id="fileReportInput" accept=".json" style="display:none" /></label>
              <button class="btn secondary" data-wf="daily_report.yml">📑 Yêu cầu Cloud xuất báo cáo mới</button>
            </div>
          </div>
          <div class="card">
            ${state.loadedReport ? `<h3>Báo cáo ngày ${esc(state.loadedReport.report_date)}</h3><pre class="codebox">${esc(JSON.stringify(state.loadedReport, null, 2))}</pre>` : `<p class="muted">Trạng thái: <b>Chưa nạp tệp báo cáo cục bộ</b> (không hiển thị số liệu giả).</p>`}
          </div>`;
        break;

      case "learning":
        view.innerHTML = `
          <div class="card">
            <h2>Adaptive Brain V70 — Hồ sơ 11 chiều & Cơ chế Rollback</h2>
            <p class="muted">Mỗi Fanpage có hồ sơ riêng: Brand DNA, Content Pillars, Tone of Voice, Hook Library, Caption Library, Hashtag Strategy, Color Palette, Visual Style, Topic History, Performance History, Learning Memory. Không tự ý sửa mã Python đang vận hành.</p>
            <div class="btn-group">
              <button class="btn" data-wf="daily_learning.yml">🧠 Kích hoạt cập nhật học thích nghi V70</button>
            </div>
          </div>`;
        break;

      case "logs":
        view.innerHTML = `
          <div class="card">
            <h2>Nhật ký hệ thống & AI Self-Healing (8 nhóm sự cố)</h2>
            <p class="muted">Tự động nhận diện: API hết hạn, Token thu hồi, Video lỗi, Thiếu tài nguyên, Hết quota, Mất kết nối, Trùng lịch đăng, Job treo.</p>
            <pre class="codebox">${esc(state.logs.join("\n"))}</pre>
          </div>`;
        break;

      case "costs":
        view.innerHTML = `
          <div class="card">
            <h2>Zero Cost Manager — Giám sát hạn mức miễn phí thực tế</h2>
            <p class="muted">Hệ thống không tuyên bố miễn phí vô hạn; kiểm soát chặt trong hạn mức gói miễn phí chuẩn với ngưỡng cảnh báo 80% và ngưỡng dừng an toàn 92–95%.</p>
            <div class="grid-2">
              <div class="card">
                <b>GitHub Actions (Gói Free: 2.000 phút Linux/tháng)</b>
                <div class="progress-track"><div class="progress-fill" style="width:12%"></div></div>
                <span class="muted">Ước tính 540 Reels/tháng (~1.1s–3s/Reel headless): &lt; 60 phút/tháng (an toàn trong hạn mức).</span>
              </div>
              <div class="card">
                <b>Gemini API & Đa mô hình dùng chung</b>
                <div class="progress-track"><div class="progress-fill" style="width:8%"></div></div>
                <span class="muted">12 Agent dùng chung model flash + kho kịch bản dự phòng nội tại khi chạm ngưỡng dừng.</span>
              </div>
              <div class="card">
                <b>Meta Graph API Rate Limit</b>
                <div class="progress-track"><div class="progress-fill" style="width:10%"></div></div>
                <span class="muted">Giới hạn an toàn 180 calls/giờ kèm exponential backoff.</span>
              </div>
              <div class="card">
                <b>Cloud Video Render Fallback</b>
                <div class="progress-track"><div class="progress-fill" style="width:10%"></div></div>
                <span class="muted">Tự chuyển từ CLOUD sang HYBRID / kho dự phòng 48h / LOCAL Worker nếu vượt 92%.</span>
              </div>
            </div>
          </div>`;
        break;

      case "settings":
        view.innerHTML = `
          <div class="card">
            <h2>Cài đặt kết nối Kho Điều Hành Riêng Tư (GitHub Engine)</h2>
            <p class="muted">Fine-grained PAT chỉ được giữ tạm thời trong <code>sessionStorage</code> của tab trình duyệt hiện tại để gửi lệnh <code>workflow_dispatch</code>; tự động xóa ngay khi đóng tab. Không bao giờ ghi vào mã nguồn.</p>
            <div class="grid-2">
              <div><label>GitHub Owner:</label><input id="inpOwner" value="${esc(state.repoOwner)}" /></div>
              <div><label>Private Engine Repository:</label><input id="inpRepo" value="${esc(state.repoName)}" /></div>
              <div><label>Nhánh mặc định (Branch):</label><input id="inpBranch" value="${esc(state.repoBranch)}" /></div>
              <div><label>Fine-grained PAT (Actions: Read & Write — chỉ lưu phiên này):</label><input id="inpPat" type="password" value="${esc(state.sessionPat)}" placeholder="github_pat_..." /></div>
            </div>
            <div class="btn-group">
              <button class="btn" id="btnSaveSettings">💾 Lưu cấu hình phiên làm việc</button>
              <button class="btn danger" id="btnClearPat">🗑️ Xóa ngay PAT khỏi phiên</button>
            </div>
          </div>`;
        break;
    }

    wireDynamicEvents();
  }

  function wireDynamicEvents() {
    document.querySelectorAll("[data-wf]").forEach((btn) => {
      btn.addEventListener("click", () => triggerGitHubWorkflow(btn.dataset.wf));
    });

    const btnValidateCopy = document.getElementById("btnValidateCopy");
    if (btnValidateCopy) {
      btnValidateCopy.addEventListener("click", () => {
        const txt = (document.getElementById("txtCaptionCheck").value || "").trim();
        const resEl = document.getElementById("copyCheckResult");
        const badPhrases = ["bình luận số", "comment số", "chấm để nhận lộc", "giàu sang tức thì", "chữa khỏi bách bệnh"];
        const hit = badPhrases.find((p) => txt.toLowerCase().includes(p));
        if (!txt) {
          resEl.textContent = "⚠️ Vui lòng nhập nội dung cần kiểm tra.";
        } else if (hit) {
          resEl.textContent = `❌ Vi phạm quy tắc chống câu kéo tương tác giả tạo (chứa cụm: "${hit}").`;
        } else {
          const tags = (txt.match(/#[\p{L}\p{N}_]+/gu) || []).length;
          resEl.textContent = `✅ Hợp lệ (${txt.length} ký tự, ${tags} hashtag, có câu hỏi thảo luận: ${txt.includes("?") ? "Có" : "Nên bổ sung dấu ?"}).`;
        }
      });
    }

    const selSampleWf = document.getElementById("selSampleWf");
    if (selSampleWf) {
      selSampleWf.addEventListener("change", () => {
        state.workflow = makeSampleWorkflow(selSampleWf.value);
        addLog(`Đã nạp workflow mẫu cho kênh ${selSampleWf.value}.`);
        renderMain();
      });
    }

    const btnAddNode = document.getElementById("btnAddNode");
    if (btnAddNode) {
      btnAddNode.addEventListener("click", () => {
        const ntype = document.getElementById("selNewNodeType").value;
        const nid = `n_${ntype.toLowerCase()}_${state.workflow.nodes.length + 1}`;
        const prev = state.workflow.nodes[state.workflow.nodes.length - 1];
        state.workflow.nodes.push({ id: nid, type: ntype, config: { max_iterations: 1 } });
        if (prev) state.workflow.edges.push({ from: prev.id, to: nid });
        addLog(`Đã thêm node ${nid} (${ntype}).`);
        renderMain();
      });
    }

    document.querySelectorAll("[data-del-node]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.delNode;
        state.workflow.nodes = state.workflow.nodes.filter((n) => n.id !== id);
        state.workflow.edges = state.workflow.edges.filter((e) => e.from !== id && e.to !== id);
        renderMain();
      });
    });

    const btnExportWf = document.getElementById("btnExportWf");
    if (btnExportWf) {
      btnExportWf.addEventListener("click", () => {
        const chk = validateWorkflowClient(state.workflow);
        if (!chk.valid) {
          alert("Workflow chưa hợp lệ: " + chk.errors.join("; "));
          return;
        }
        const blob = new Blob([JSON.stringify(state.workflow, null, 2)], { type: "application/json;charset=utf-8" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${state.workflow.workflow_id || "workflow"}.workflow.json`;
        a.click();
      });
    }

    const fileImportWf = document.getElementById("fileImportWf");
    if (fileImportWf) {
      fileImportWf.addEventListener("change", (ev) => {
        const f = ev.target.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => {
          try {
            const parsed = JSON.parse(reader.result);
            const chk = validateWorkflowClient(parsed);
            if (!chk.valid) {
              alert("Từ chối nạp Workflow vì lỗi an toàn: " + chk.errors.join("; "));
              return;
            }
            state.workflow = parsed;
            addLog(`Đã nhập workflow ${parsed.workflow_id || f.name}.`);
            renderMain();
          } catch (e) {
            alert("File JSON không hợp lệ: " + e.message);
          }
        };
        reader.readAsText(f, "utf-8");
      });
    }

    const fileReportInput = document.getElementById("fileReportInput");
    if (fileReportInput) {
      fileReportInput.addEventListener("change", (ev) => {
        const f = ev.target.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => {
          try {
            state.loadedReport = JSON.parse(reader.result);
            addLog(`Đã nạp báo cáo cục bộ: ${f.name}`);
            renderMain();
          } catch (e) {
            alert("Không đọc được file JSON báo cáo: " + e.message);
          }
        };
        reader.readAsText(f, "utf-8");
      });
    }

    const fileTrendInput = document.getElementById("fileTrendInput");
    if (fileTrendInput) {
      fileTrendInput.addEventListener("change", (ev) => {
        const f = ev.target.files[0];
        if (!f) return;
        const reader = new FileReader();
        reader.onload = () => {
          try {
            state.loadedTrends = JSON.parse(reader.result);
            addLog(`Đã nạp dữ liệu xu hướng: ${f.name}`);
            renderMain();
          } catch (e) {
            alert("Không đọc được file JSON xu hướng: " + e.message);
          }
        };
        reader.readAsText(f, "utf-8");
      });
    }

    const btnSaveSettings = document.getElementById("btnSaveSettings");
    if (btnSaveSettings) {
      btnSaveSettings.addEventListener("click", () => {
        state.repoOwner = document.getElementById("inpOwner").value.trim() || "phbac1604-camau";
        state.repoName = document.getElementById("inpRepo").value.trim() || "HAPPY-REELS-ENGINE";
        state.repoBranch = document.getElementById("inpBranch").value.trim() || "main";
        state.sessionPat = document.getElementById("inpPat").value.trim();
        localStorage.setItem("hsaf20_owner", state.repoOwner);
        localStorage.setItem("hsaf20_repo", state.repoName);
        localStorage.setItem("hsaf20_branch", state.repoBranch);
        if (state.sessionPat) {
          sessionStorage.setItem("hsaf20_pat", state.sessionPat);
        } else {
          sessionStorage.removeItem("hsaf20_pat");
        }
        addLog(`Đã cập nhật kết nối kho điều hành: ${state.repoOwner}/${state.repoName}`);
        renderMain();
      });
    }

    const btnClearPat = document.getElementById("btnClearPat");
    if (btnClearPat) {
      btnClearPat.addEventListener("click", () => {
        state.sessionPat = "";
        sessionStorage.removeItem("hsaf20_pat");
        addLog("Đã xóa Fine-grained PAT khỏi phiên trình duyệt.");
        renderMain();
      });
    }
  }

  // Khởi tạo nút Sáng/Tối & nút Menu Mobile
  const savedTheme = localStorage.getItem("hsaf20_theme") || "dark";
  document.documentElement.setAttribute("data-theme", savedTheme);

  document.getElementById("btnThemeToggle").addEventListener("click", () => {
    const cur = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", cur);
    localStorage.setItem("hsaf20_theme", cur);
  });

  document.getElementById("btnMenuToggle").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
  });

  renderNav();
  renderMain();
})();
