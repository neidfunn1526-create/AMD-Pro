// Phiên đăng nhập cho trang chính: kiểm tra phiên, chuyển về /login.html khi hết hạn, hiện người dùng + đăng xuất.
(() => {
  const rawFetch = window.fetch.bind(window);
  const toLogin = () => {
    if (location.pathname.startsWith("/login")) return;
    location.replace("/login.html?next=" + encodeURIComponent(location.pathname + location.search));
  };

  // Mọi lời gọi /api/* (trừ /api/auth/*) mà trả 401 → phiên hết hạn/bị khoá → về trang đăng nhập.
  window.fetch = async (input, init) => {
    const r = await rawFetch(input, init);
    const url = typeof input === "string" ? input : (input && input.url) || "";
    if (r.status === 401 && url.startsWith("/api/") && !url.startsWith("/api/auth/")) toLogin();
    return r;
  };

  window.ME = null;
  const esc = (s) => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  async function logout() {
    try { await rawFetch("/api/auth/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); } catch (_) {}
    location.replace("/login.html");
  }
  window.logout = logout;

  function renderChip(data) {
    const el = document.getElementById("user-chip");
    if (!el || !data.auth) return;      // đăng nhập đang tắt (chạy cục bộ) → không hiện
    const u = data.user;
    const isAdmin = u.role === "admin";
    const sub = isAdmin ? "Quản trị viên" : [u.class_name, u.mssv].filter(Boolean).join(" · ") || "Sinh viên";
    el.innerHTML = `<span class="who"><b>${esc(u.name)}</b><small>${esc(sub)}</small></span>` +
      (isAdmin && !location.pathname.startsWith("/admin") ? `<a class="btn-link" href="/admin/" title="Mở trang quản trị">Quản trị</a>` : "") +
      `<button type="button" onclick="logout()" title="Đăng xuất khỏi hệ thống">Đăng xuất</button>`;
  }

  // Trang chính chờ promise này trước khi tải dữ liệu.
  window.sessionReady = (async () => {
    let r;
    try { r = await rawFetch("/api/auth/me"); } catch (_) { return null; }
    if (r.status === 401) { toLogin(); return new Promise(() => {}); }
    if (!r.ok) return null;
    const data = await r.json();
    window.ME = data.user;
    renderChip(data);
    return data.user;
  })();
})();
