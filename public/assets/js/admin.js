// Trang quản trị: người dùng/mã đăng nhập, thống kê, nhật ký.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (iso) => iso ? new Date(iso).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" }) : "—";
  const fmtDay = (iso) => iso ? new Date(iso).toLocaleDateString("vi-VN") : "—";

  const KIND = {
    login: "Đăng nhập", login_fail: "Sai mã", docx: "Xuất Word", user_create: "Tạo tài khoản", user_bulk: "Tạo hàng loạt",
    user_update: "Sửa tài khoản", user_delete: "Xoá tài khoản", code_reset: "Đặt lại mã",
  };
  const STATUS = { active: "Đang dùng", disabled: "Đã khoá", expired: "Hết hạn" };

  let toastTimer;
  function toast(msg) {
    const el = $("#msg"); el.textContent = msg; el.classList.toggle("is-err", /^Lỗi/.test(msg));
    el.style.display = "none"; void el.offsetWidth; el.style.display = "block";
    clearTimeout(toastTimer); toastTimer = setTimeout(() => { el.style.display = "none"; }, 3800);
  }

  async function api(method, url, body) {
    const r = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || ("Lỗi " + r.status));
    return d;
  }

  // ---- tab ----------------------------------------------------------------------------
  const loaded = {};
  function showTab(name) {
    if (!["tong-quan", "ma-dang-nhap", "nhat-ky"].includes(name)) name = "tong-quan";
    document.querySelectorAll(".tab").forEach(t => { t.hidden = t.id !== "tab-" + name; });
    document.querySelectorAll(".adm-tabs .nav-item").forEach(a => a.classList.toggle("active", a.dataset.tab === name));
    if (name === "tong-quan") loadOverview();
    if (name === "ma-dang-nhap") loadUsers();
    if (name === "nhat-ky") loadEvents();
  }
  window.addEventListener("hashchange", () => showTab(location.hash.slice(1)));

  // ---- 1. tổng quan ---------------------------------------------------------------------
  async function loadOverview() {
    try {
      const [s, ev] = await Promise.all([api("GET", "/api/admin/stats"), api("GET", "/api/admin/events?limit=8")]);
      const tile = (l, v, sub = "", hi = false) => `<div class="tile${hi ? " hi" : ""}"><div class="l">${l}</div><div class="v">${v}</div><div class="s">${sub}</div></div>`;
      $("#tiles").innerHTML =
        tile("Sinh viên", s.users, `${s.admins} quản trị viên`) +
        tile("Đang dùng được", s.active, "chưa khoá, chưa hết hạn") +
        tile("Chưa đăng nhập lần nào", s.never_logged, "trong số sinh viên", s.never_logged > 0) +
        tile("Đăng nhập 24 giờ", s.logins_24h) +
        tile("Hoạt động 7 ngày", s.active_7d, "người đã đăng nhập") +
        tile("Sai mã 24 giờ", s.failed_24h, "", s.failed_24h > 5) +
        tile("Lần xuất Word", s.docx_total);
      // biểu đồ 14 ngày (điền các ngày trống)
      const by = Object.fromEntries(s.logins_daily.map(d => [d.d, d.n]));
      const days = [...Array(14)].map((_, i) => { const d = new Date(); d.setDate(d.getDate() - 13 + i); return d; });
      const key = (d) => d.toISOString().slice(0, 10);
      const max = Math.max(1, ...days.map(d => by[key(d)] || 0));
      $("#chart").innerHTML = days.map(d => {
        const n = by[key(d)] || 0;
        return `<div class="bar${n ? "" : " zero"}" style="height:${Math.max(2, Math.round(n / max * 100))}%" title="${d.toLocaleDateString("vi-VN")}: ${n}">${n ? `<b>${n}</b>` : ""}<span>${d.getDate()}/${d.getMonth() + 1}</span></div>`;
      }).join("");
      $("#recent").innerHTML = ev.events.length ? ev.events.map(e =>
        `<li><time>${esc(fmt(e.ts))}</time><span><span class="ev k-${esc(e.kind)}">${esc(KIND[e.kind] || e.kind)}</span> ${e.user_name ? "· " + esc(e.user_name) : ""}</span></li>`).join("")
        : `<li class="hint">Chưa có hoạt động.</li>`;
    } catch (e) { toast("Lỗi: " + e.message); }
  }

  // ---- 2. người dùng --------------------------------------------------------------------
  let users = [];
  async function loadUsers() {
    const p = new URLSearchParams({ q: $("#q").value.trim(), role: $("#f-role").value, status: $("#f-status").value });
    try {
      users = (await api("GET", "/api/admin/users?" + p)).users;
      renderUsers();
    } catch (e) { toast("Lỗi: " + e.message); }
  }
  function renderUsers() {
    const me = window.ME ? window.ME.id : null;
    $("#users tbody").innerHTML = users.map(u => `
      <tr class="${u.active ? "" : "is-off"}" data-id="${u.id}">
        <td class="num">${u.stt ?? ""}</td>
        <td class="nm">${esc(u.name)}${u.note ? ` <span class="hint" title="${esc(u.note)}">✎</span>` : ""}</td>
        <td>${esc(u.mssv)}</td><td>${esc(u.class_name)}</td>
        <td><span class="pill ${u.role === "admin" ? "admin" : ""}">${u.role === "admin" ? "Quản trị" : "Sinh viên"}</span></td>
        <td><span class="pill ${u.status}">${STATUS[u.status]}</span></td>
        <td>${u.expires_at ? fmtDay(u.expires_at) : "—"}</td>
        <td>${u.last_login_at ? fmt(u.last_login_at) + ` <span class="hint">(${u.login_count})</span>` : `<span class="hint">chưa</span>`}</td>
        <td class="num">${u.docx_count}</td>
        <td class="code-hint">${esc(u.code_hint)}</td>
        <td><div class="row-acts">
          <button type="button" data-act="edit">Sửa</button>
          ${u.source === "env" ? "" : `<button type="button" data-act="reset">Đổi mã</button>`}
          <button type="button" data-act="toggle" ${u.id === me ? "disabled" : ""}>${u.active ? "Khoá" : "Mở"}</button>
          <button type="button" class="danger" data-act="del" ${u.id === me || u.source === "env" ? "disabled" : ""}>Xoá</button>
        </div></td>
      </tr>`).join("") || `<tr><td colspan="11" class="hint" style="padding:18px">Không có người dùng phù hợp.</td></tr>`;
    $("#users-count").textContent = users.length + " tài khoản";
  }
  $("#users tbody").addEventListener("click", async (e) => {
    const b = e.target.closest("button[data-act]"); if (!b) return;
    const u = users.find(x => x.id === +b.closest("tr").dataset.id); if (!u) return;
    try {
      if (b.dataset.act === "edit") openUserDialog(u);
      else if (b.dataset.act === "toggle") {
        await api("PATCH", "/api/admin/users/" + u.id, { active: !u.active });
        toast(u.active ? `Đã khoá ${u.name}. Phiên đang mở của người này bị đóng.` : `Đã mở lại ${u.name}.`); loadUsers();
      } else if (b.dataset.act === "reset") {
        if (!confirm(`Đặt lại mã cho ${u.name}? Mã cũ và phiên đang mở sẽ mất hiệu lực ngay.`)) return;
        const d = await api("POST", `/api/admin/users/${u.id}/reset-code`, {});
        showCodes([{ name: u.name, mssv: u.mssv, class_name: u.class_name, code: d.code }], "Mã mới của " + u.name); loadUsers();
      } else if (b.dataset.act === "del") {
        if (!confirm(`Xoá vĩnh viễn tài khoản ${u.name}? Không hoàn tác được.`)) return;
        await api("DELETE", "/api/admin/users/" + u.id); toast("Đã xoá " + u.name); loadUsers();
      }
    } catch (err) { toast("Lỗi: " + err.message); }
  });
  let tq; $("#q").addEventListener("input", () => { clearTimeout(tq); tq = setTimeout(loadUsers, 250); });
  $("#f-role").addEventListener("change", loadUsers); $("#f-status").addEventListener("change", loadUsers);

  // thêm / sửa
  const dlgUser = $("#dlg-user"), formUser = $("#form-user");
  let editing = null;
  function openUserDialog(u) {
    editing = u || null;
    $("#dlg-user-title").textContent = u ? "Sửa người dùng" : "Thêm người dùng";
    $("#user-err").hidden = true; formUser.reset();
    if (u) {
      for (const k of ["name", "mssv", "class_name", "stt", "role", "note"]) formUser.elements[k].value = u[k] ?? "";
      formUser.elements.expires_at.value = u.expires_at ? u.expires_at.slice(0, 10) : "";
    }
    formUser.elements.role.disabled = !!(u && u.source === "env");
    dlgUser.showModal();
  }
  $("#btn-add").addEventListener("click", () => openUserDialog(null));
  formUser.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = formUser.elements;
    const body = { name: f.name.value, mssv: f.mssv.value, class_name: f.class_name.value, stt: f.stt.value, note: f.note.value, expires_at: f.expires_at.value };
    if (!f.role.disabled) body.role = f.role.value;
    try {
      if (editing) { await api("PATCH", "/api/admin/users/" + editing.id, body); toast("Đã lưu."); dlgUser.close(); }
      else {
        const d = await api("POST", "/api/admin/users", body); dlgUser.close();
        showCodes([{ name: d.user.name, mssv: d.user.mssv, class_name: d.user.class_name, code: d.code }], "Mã của " + d.user.name);
      }
      loadUsers();
    } catch (err) { $("#user-err").textContent = err.message; $("#user-err").hidden = false; }
  });

  // nhập danh sách
  const dlgBulk = $("#dlg-bulk");
  function parseBulk() {
    let lines = $("#bulk-text").value.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
    if ($("#bulk-header").checked) lines = lines.slice(1);
    return lines.map(l => {
      const c = l.split(/\t|;|,/).map(x => x.trim());
      return { name: c[0] || "", mssv: c[1] || "", class_name: c[2] || "", stt: c[3] || "" };
    });
  }
  const updBulkCount = () => { const n = parseBulk().length; $("#bulk-count").textContent = n ? `${n} dòng sẽ được tạo mã.` : ""; };
  $("#bulk-text").addEventListener("input", updBulkCount); $("#bulk-header").addEventListener("change", updBulkCount);
  $("#btn-bulk").addEventListener("click", () => { $("#bulk-err").hidden = true; dlgBulk.showModal(); });
  $("#form-bulk").addEventListener("submit", async (e) => {
    e.preventDefault();
    const rows = parseBulk(); if (!rows.length) { $("#bulk-err").textContent = "Danh sách trống."; $("#bulk-err").hidden = false; return; }
    const btn = $("#bulk-save"); btn.disabled = true;
    try {
      const d = await api("POST", "/api/admin/users/bulk", { rows, expires_at: $("#bulk-exp").value });
      dlgBulk.close(); $("#bulk-text").value = ""; updBulkCount();
      showCodes(d.created, `Đã tạo ${d.created.length} mã`); loadUsers();
    } catch (err) { $("#bulk-err").textContent = err.message; $("#bulk-err").hidden = false; }
    finally { btn.disabled = false; }
  });

  // hiện mã vừa tạo + CSV + in phiếu
  const dlgCodes = $("#dlg-codes");
  let shown = [];
  function showCodes(list, title) {
    shown = list; $("#codes-title").textContent = title;
    $("#codes-table tbody").innerHTML = list.map(c => `<tr><td>${esc(c.name)}</td><td>${esc(c.mssv)}</td><td>${esc(c.class_name)}</td><td class="code">${esc(c.code)}</td></tr>`).join("");
    dlgCodes.showModal();
  }
  function download(name, text) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + text], { type: "text/csv;charset=utf-8" })); a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  const csv = (rows) => rows.map(r => r.map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",")).join("\r\n");
  $("#codes-csv").addEventListener("click", () => download("ma_dang_nhap.csv", csv([["Họ tên", "MSSV", "Lớp", "Mã đăng nhập"], ...shown.map(c => [c.name, c.mssv, c.class_name, c.code])])));
  $("#codes-copy").addEventListener("click", async () => {
    const text = shown.map(c => [c.name, c.mssv, c.class_name, c.code].join("\t")).join("\n");
    try { await navigator.clipboard.writeText(text); toast("Đã sao chép (dán được vào Excel)."); } catch (_) { toast("Lỗi: trình duyệt không cho sao chép tự động."); }
  });
  $("#codes-print").addEventListener("click", () => {
    $("#print-sheet").innerHTML = shown.map(c => `<div class="slip"><div class="t">ADM-Pro · Mã đăng nhập</div>
      <div class="n">${esc(c.name)}</div><div class="m">${esc([c.mssv, c.class_name].filter(Boolean).join(" · "))}</div>
      <div class="c">${esc(c.code)}</div><div class="u">${esc(location.origin)}</div></div>`).join("");
    document.body.classList.add("printing-codes");
    const done = () => { document.body.classList.remove("printing-codes"); window.removeEventListener("afterprint", done); };
    window.addEventListener("afterprint", done); window.print();
  });
  document.addEventListener("click", (e) => { const b = e.target.closest("[data-close]"); if (b) b.closest("dialog").close(); });
  dlgCodes.addEventListener("close", () => { shown = []; $("#codes-table tbody").innerHTML = ""; $("#print-sheet").innerHTML = ""; });

  $("#btn-csv").addEventListener("click", () => download("nguoi_dung.csv", csv([
    ["STT", "Họ tên", "MSSV", "Lớp", "Vai trò", "Trạng thái", "Hết hạn", "Số lần đăng nhập", "Đăng nhập gần nhất", "Số lần xuất Word"],
    ...users.map(u => [u.stt, u.name, u.mssv, u.class_name, u.role, STATUS[u.status], u.expires_at ? fmtDay(u.expires_at) : "", u.login_count, u.last_login_at ? fmt(u.last_login_at) : "", u.docx_count])])));

  // ---- 3. nhật ký ------------------------------------------------------------------------
  $("#e-kind").insertAdjacentHTML("beforeend", Object.entries(KIND).map(([k, v]) => `<option value="${k}">${v}</option>`).join(""));
  async function loadEvents() {
    const p = new URLSearchParams({ limit: $("#e-limit").value, kind: $("#e-kind").value });
    try {
      const { events } = await api("GET", "/api/admin/events?" + p);
      $("#events tbody").innerHTML = events.map(e => `<tr><td>${esc(fmt(e.ts))}</td><td>${esc(e.user_name || "—")}</td>
        <td class="k-${esc(e.kind)}">${esc(KIND[e.kind] || e.kind)}</td><td>${esc(e.detail)}</td><td class="hint">${esc(e.ip)}</td></tr>`).join("")
        || `<tr><td colspan="5" class="hint" style="padding:18px">Chưa có sự kiện.</td></tr>`;
    } catch (e) { toast("Lỗi: " + e.message); }
  }
  $("#e-kind").addEventListener("change", loadEvents); $("#e-limit").addEventListener("change", loadEvents); $("#btn-refresh").addEventListener("click", loadEvents);

  // ---- khởi động ----------------------------------------------------------------------------
  (async () => {
    const me = await window.sessionReady;
    if (!me || me.role !== "admin") { $("#denied").hidden = false; return; }
    $("#adm").hidden = false;
    showTab(location.hash.slice(1));
  })();
})();
