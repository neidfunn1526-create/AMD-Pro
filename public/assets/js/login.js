// Trang đăng nhập bằng mã.
(() => {
  const form = document.getElementById("login-form");
  const input = document.getElementById("code");
  const err = document.getElementById("login-err");
  const btn = document.getElementById("login-go");

  const params = new URLSearchParams(location.search);
  const safeNext = (p) => (p && p.startsWith("/") && !p.startsWith("//") && !p.startsWith("/login") ? p : null);

  function go(user) {
    location.replace(safeNext(params.get("next")) || (user.role === "admin" ? "/admin/" : "/"));
  }

  // Đã có phiên hợp lệ thì vào thẳng.
  fetch("/api/auth/me").then(r => (r.ok ? r.json() : null)).then(d => { if (d && d.user) go(d.user); }).catch(() => {});

  function show(msg) { err.textContent = msg; err.hidden = !msg; }

  // Tự chèn dấu gạch cho dễ đọc: ABCDE-FGHJK
  input.addEventListener("input", () => {
    const raw = input.value.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
    input.value = raw.length > 5 && raw.length <= 10 ? raw.slice(0, 5) + "-" + raw.slice(5) : raw.length > 10 ? input.value.toUpperCase() : raw;
    show("");
  });

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!input.value.trim()) { show("Hãy nhập mã đăng nhập."); input.focus(); return; }
    btn.disabled = true; btn.classList.add("is-busy"); show("");
    try {
      const r = await fetch("/api/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code: input.value }),
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok) { go(d.user); return; }
      show(d.error || "Không đăng nhập được. Hãy thử lại.");
      input.select();
    } catch (_) {
      show("Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.");
    } finally {
      btn.disabled = false; btn.classList.remove("is-busy");
    }
  });
})();
