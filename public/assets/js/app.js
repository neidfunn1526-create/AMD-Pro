let OPT = null, MATS = [], SOILS = [];
const INFO = [
  ["school", "Trường"],
  ["campus", "Phân hiệu"],
  ["title", "Tên bài tập lớn"],
  ["gvhd", "GVHD"],
  ["svth", "SVTH"],
  ["lop", "Lớp"],
  ["mssv", "MSSV"]
];
const PROJ = [
  ["terrain", "Địa hình", "sel_terrain"],
  ["road_class", "Cấp đường (Bảng 10)", "sel_road"],
  ["surface", "Loại tầng mặt", "sel_surf"],
  ["fL", "Hệ số làn fL", "num"],
  ["fL_text", "Câu giải thích fL (in ra Word)", "text"],
  ["q", "Tăng trưởng q", "num", "%/năm"],
  ["years", "Thời hạn thiết kế", "num", "năm"],
  ["P_tt", "Tải trục tiêu chuẩn", "sel_load"],
  ["D", "Đường kính vệt bánh D", "num", "cm"],
  ["p", "Áp lực tính toán p", "num", "MPa"],
  ["Kb", "Hệ số kb (bánh đôi 0,85)", "num"],
  ["reliability", "Độ tin cậy thiết kế", "sel_rel"],
  ["E0", "Mô đun nền đất E0", "num", "MPa"],
  ["c", "Lực dính c", "num", "MPa"],
  ["phi", "Góc ma sát φ", "num", "°"],
  ["soil", "Loại đất nền (K3)", "sel_soil"],
  ["eyc_min_override", "Eyc tối thiểu tự nhập (trống = Bảng 10)", "num", "MPa"]
];
const PROJ_GROUPS = [
  { title: "Giao thông", keys: ["fL", "fL_text", "q", "years"], wide: ["fL_text"] },
  { title: "Tải trọng tính toán", keys: ["P_tt", "D", "p", "Kb"], wide: [] },
  { title: "Yêu cầu thiết kế", keys: ["terrain", "road_class", "surface", "reliability", "eyc_min_override"], wide: ["eyc_min_override"] },
  { title: "Nền đất", keys: ["E0", "c", "phi", "soil"], wide: ["soil"], withSoilPick: true }
];
const ICO_UP = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="18 15 12 9 6 15"/></svg>`;
const ICO_DN = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>`;
const ICO_DEL = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>`;
const ICO_PLUS = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`;

const $ = s => document.querySelector(s);

function toast(t, ms=3500){
  const m = $("#msg");
  m.textContent = t;
  m.classList.toggle("is-err", /^Lỗi/i.test(String(t || "").trim()));
  m.style.display = "none";
  void m.offsetWidth;
  m.style.display = "block";
  clearTimeout(m._t);
  m._t = setTimeout(() => { m.style.display = "none"; }, ms);
}
function esc(s){ return String(s??"").replace(/&/g,"&amp;").replace(/"/g,"&quot;").replace(/</g,"&lt;"); }
function opts(list, val){ return list.map(o => { const [v,t] = Array.isArray(o)?o:[o,o]; return `<option value="${esc(v)}" ${String(v)==String(val)?"selected":""}>${esc(t)}</option>`; }).join(""); }
function parseNum(v){
  if (v === null || v === undefined) return NaN;
  const n = parseFloat(String(v).trim().replace(",", "."));
  return isFinite(n) ? n : NaN;
}
function setBtnBusy(btn, busy){
  if (!btn) return;
  btn.disabled = busy;
  btn.classList.toggle("is-busy", busy);
}

function renderInfo(info){
  $("#info").innerHTML = INFO.map(([k,t]) => `<label>${t}<input data-k="${k}" value="${esc(info[k])}"></label>`).join("");
}

function renderProjectField(def, pj, isWide){
  const [k, t, ty, unit] = def;
  let inp;
  if (ty === "sel_road") inp = `<select data-k="${k}">${opts(OPT.road_classes, pj[k])}</select>`;
  else if (ty === "sel_surf") inp = `<select data-k="${k}">${opts([["A1","Cấp cao A1"],["A2","Cấp cao A2"],["B1","Cấp thấp B1"]], pj[k])}</select>`;
  else if (ty === "sel_load") inp = `<select data-k="${k}">${opts([[100,"100 kN (D = 33 cm)"],[120,"120 kN (D = 36 cm)"]], pj[k])}</select>`;
  else if (ty === "sel_rel") inp = `<select data-k="${k}">${opts(OPT.reliability, pj[k])}</select>`;
  else if (ty === "sel_terrain") inp = `<select data-k="${k}">${opts(Object.entries(OPT.terrains || {dong_bang:"Đồng bằng và đồi"}), pj[k] || "dong_bang")}</select>`;
  else if (ty === "sel_soil") inp = `<select data-k="${k}">${opts(OPT.soils, pj[k])}</select>`;
  else if (unit) {
    const sm = unit.length <= 2 ? " u-sm" : "";
    inp = `<div class="inp-unit${sm}"><input data-k="${k}" value="${esc(pj[k])}"><span class="unit-sfx">${esc(unit)}</span></div>`;
  } else {
    inp = `<input data-k="${k}" value="${esc(pj[k])}">`;
  }
  return `<label${isWide ? ' class="span-2"' : ""}>${t}${inp}</label>`;
}

function renderProject(pj){
  $("#brief").value = pj.brief || "";
  const map = Object.fromEntries(PROJ.map(p => [p[0], p]));
  const soilPickHtml = SOILS.length ? `<label class="span-2">Chọn nền đất theo Bảng B.4 (điền E0, c, φ)<select id="soilpick">
    <option value="">— Chọn mẫu đất nền —</option>${SOILS.map((s,i)=> s.E0_MPa==null ? "" : `<option value="${i}">${esc(s.soil)} · ${esc(s.condition)} · E0=${s.E0_MPa}</option>`).join("")}</select></label>` : "";

  $("#project").innerHTML = PROJ_GROUPS.map(g => {
    const fields = g.keys.map(k => renderProjectField(map[k], pj, g.wide.includes(k))).join("");
    return `<div class="subpanel">
      <div class="subpanel-title">${esc(g.title)}</div>
      <div class="subpanel-grid">${g.withSoilPick ? soilPickHtml : ""}${fields}</div>
    </div>`;
  }).join("");

  const sp = $("#soilpick");
  if (sp) {
    sp.onchange = e => {
      const s = SOILS[+e.target.value];
      if (!s) return;
      const set = (k,v) => { const el = document.querySelector(`#project [data-k=${k}]`); if (el && v!=null) el.value = v; };
      set("E0", s.E0_MPa); set("c", s.c_MPa); set("phi", s.phi_deg);
      toast("Đã điền E0, c, φ từ " + s.table);
    };
  }
}

function vehRow(v){
  return `<tr>
    <td><input class="txt-in" data-k="name" value="${esc(v.name)}"></td>
    <td><input class="num-in" data-k="Pf" value="${esc(v.Pf)}"></td>
    <td><input class="num-in" data-k="Pr" value="${esc(v.Pr)}"></td>
    <td><input class="num-in" data-k="n_rear" value="${esc(v.n_rear)}"></td>
    <td><select data-k="wheel"><option value=""></option>${opts(OPT.wheels, v.wheel)}</select></td>
    <td><input class="num-in" data-k="spacing" value="${esc(v.spacing)}"></td>
    <td><input class="num-in" data-k="n" value="${esc(v.n)}"><input type="hidden" data-k="pct" value="${esc(v.pct)}"></td>
    <td><button type="button" class="icon-btn danger" title="Xoá dòng xe này" onclick="this.closest('tr').remove()">${ICO_DEL}</button></td>
  </tr>`;
}
let ROAD = null;
const n1 = x => String(+(+x).toFixed(1)).replace(".", ",");
async function roadClass(){
  try {
    const c = collect();
    ROAD = await (await post("/api/class", {vehicles: c.vehicles, terrain: c.project.terrain})).json();
  } catch (err) { toast("Lỗi: " + err.message, 6000); return; }
  const r = ROAD;
  const rows = r.rows.map(x => `<tr><td class="td-txt">${esc(x.name)}</td><td class="td-txt">${esc(x.kind_text)}</td><td>${n1(x.n)}</td><td>${n1(x.a)}</td><td>${n1(x.nqd)}</td></tr>`).join("");
  $("#roadres").innerHTML = `<div class="tbl-wrap"><table><thead><tr><th class="th-txt">Loại xe</th><th class="th-txt">Nhóm quy đổi</th><th>n<sub>i</sub> (xe/ngđ)</th><th>a<sub>i</sub></th><th>a<sub>i</sub>·n<sub>i</sub></th></tr></thead><tbody>${rows}</tbody></table></div>
    <div class="k65-chips" style="margin-top:10px">
      <div class="k65-chip"><span>Lưu lượng quy đổi</span><b>${n1(r.Nqd)}</b><span class="hint">xcqđ/ngđ</span></div>
      <div class="k65-chip"><span>Cấp đường</span><b>${esc(r.cls)}</b><span class="hint">${esc(r.terrain_text)}</span></div>
      <div class="k65-chip"><span>Tốc độ thiết kế</span><b>${r.V} km/h</b><span class="hint">${r.lanes} làn xe · f<sub>L</sub> = ${String(r.fL).replace(".", ",")}</span></div>
      <div class="k65-chip"><span>Mặt đường · E<sub>yc</sub> min</span><b>${esc(r.surface)} · ${r.emin ?? "–"} MPa</b><span class="hint">Bảng 10 TCCS 38</span></div>
    </div>`;
}
async function roadApply(){
  if (!ROAD) await roadClass();
  if (!ROAD) return;
  const set = (k, v) => { const el = document.querySelector(`#project [data-k=${k}]`); if (el && v != null) el.value = v; };
  const cls = (OPT.road_classes || []).includes(ROAD.cls) ? ROAD.cls : "Cấp V";
  set("road_class", cls); set("surface", ROAD.surface); set("fL", ROAD.fL); set("fL_text", ROAD.fL_text);
  toast(`Đã điền: ${cls}, mặt đường ${ROAD.surface}, fL = ${String(ROAD.fL).replace(".", ",")}. Nhớ kiểm tra q và thời hạn thiết kế.`);
  scheduleCalc();
}
let K65 = null;
function k65Find(){
  if (!K65) return null;
  const q = ($("#k65q").value || "").trim(); if (!q) return null;
  const m = q.match(/^(\d{1,3})\b/); if (m) return K65.rows.find(r => r.stt === +m[1]) || null;
  const low = q.toLowerCase(); return K65.rows.find(r => r.name.toLowerCase().includes(low)) || null;
}
function k65Preview(){
  const r = k65Find(), el = $("#k65prev");
  if (!r) { el.innerHTML = ""; return; }
  const cells = K65.types.map((t, i) => {
    const n = r.N * r.pct[i] / 100;
    return `<div class="k65-chip"><span>${esc(t.name)}${t.Pf ? ` <small>(${String(t.Pf).replace(".", ",")} / ${String(t.Pr).replace(".", ",")} kN)</small>` : ""}</span>
      <b>${r.pct[i]} %</b><span class="hint">n = ${String(+n.toFixed(2)).replace(".", ",")} xe/ngđ</span></div>`; }).join("");
  el.innerHTML = `<div class="k65-who">STT ${r.stt} · <b>${esc(r.name)}</b> · Lưu lượng N = <b>${r.N}</b> xe/ngđ</div><div class="k65-chips">${cells}</div>`;
}
function k65Apply(){
  const r = k65Find(); if (!r) { toast("Lỗi: không tìm thấy sinh viên. Gõ STT (vd 14) hoặc tên."); return; }
  const dual = (OPT.wheels || []).find(w => /đôi/i.test(w)) || "";
  renderVeh(K65.types.map((t, i) => ({ name: t.name, Pf: t.Pf ?? "", Pr: t.Pr ?? "", n_rear: t.Pr ? 1 : "", wheel: t.Pr ? dual : "",
    spacing: "", n: +(r.N * r.pct[i] / 100).toFixed(2), pct: r.pct[i] })));
  const sv = document.querySelector("#info [data-k=svth]"); if (sv) sv.value = r.name;
  roadClass(); scheduleCalc();
  toast(`Đã điền số liệu đề STT ${r.stt} (${r.name}): N = ${r.N} xe/ngđ. Kiểm tra lại cụm bánh và số trục sau.`);
}
async function k65Init(){
  try { K65 = await (await fetch("/api/k65")).json(); } catch(e) { K65 = null; }
  if (!K65 || !K65.rows) return;
  $("#k65box").hidden = false; $("#k65src").textContent = "(" + K65.source + ", " + K65.rows.length + " sinh viên)";
  $("#k65list").innerHTML = K65.rows.map(r => `<option value="${r.stt} – ${esc(r.name)}">${r.N} xe/ngđ · ${r.pct.join(" / ")} %</option>`).join("");
  $("#k65q").addEventListener("input", k65Preview);
  if (window.ME && window.ME.role === "student" && K65.rows.length === 1) {   // đề của chính mình: điền sẵn
    $("#k65q").value = String(K65.rows[0].stt); k65Preview();
  }
}
function renderVeh(list){ $("#veh tbody").innerHTML = list.map(vehRow).join(""); }
function addVeh(){ $("#veh tbody").insertAdjacentHTML("beforeend", vehRow({name:"",n:""})); }

function layerRow(L){
  const ku = Object.entries(OPT.ku_types);
  const tierCls = L.tier === "mat" ? "is-mat" : "is-mong";
  return `<tr>
    <td class="lyr-cell">
      <div class="layer-name-cell"><span class="tier-dot ${tierCls}" title="${L.tier === "mat" ? "Tầng mặt" : "Tầng móng"}"></span>${matPick(L.name)}</div>
      <input class="txt-in lyr-name" data-k="name" value="${esc(L.name)}" placeholder="Tên lớp (in ra Word)" title="Tên lớp in ra Word – phần mềm nhận loại vật liệu theo tên này">
      <div class="lyr-sub"><select class="mini" data-k="tier" title="Tầng">${opts([["mat","Tầng mặt"],["mong","Tầng móng"]], L.tier)}</select><select class="mini" data-k="ku_type" title="Kiểm toán kéo uốn / loại vật liệu liền khối">${opts(ku, L.ku_type)}</select></div>
    </td>
    <td class="c-h" data-lbl="h (cm)"><input class="num-in" data-k="h" value="${esc(L.h)}"></td>
    <td class="c-ev" data-lbl="E võng 30°C"><input class="num-in" data-k="Ev" value="${esc(L.Ev)}"></td>
    <td class="c-et" data-lbl="E trượt 60°C"><input class="num-in" data-k="Et" value="${esc(L.Et)}"></td>
    <td class="c-eku" data-lbl="E kéo uốn"><input class="num-in" data-k="Eku" value="${esc(L.Eku)}"></td>
    <td class="c-rku" data-lbl="Rku (MPa)"><input class="num-in" data-k="Rku" value="${esc(L.Rku)}"></td>
    <td class="c-cphi" data-lbl="c (MPa) / φ (°)"><div class="cphi"><input class="num-in" data-k="c" value="${esc(L.c ?? "")}" placeholder="c" title="Lực dính c (MPa) – chỉ nhập cho lớp vật liệu kém dính (cấp phối thiên nhiên, cát…)"><input class="num-in" data-k="phi" value="${esc(L.phi ?? "")}" placeholder="φ" title="Góc ma sát trong φ (độ)"></div></td>
    <td class="c-act"><div class="td-acts">
      <button type="button" class="icon-btn" title="Di chuyển lên" onclick="mv(this,-1)">${ICO_UP}</button>
      <button type="button" class="icon-btn" title="Di chuyển xuống" onclick="mv(this,1)">${ICO_DN}</button>
      <button type="button" class="icon-btn danger" title="Xoá lớp này" onclick="delLayer(this)">${ICO_DEL}</button>
    </div></td>
  </tr>`;
}
function matPick(name){
  const T = name && RANGES.length ? rangeRow(name) : null;
  return `<select class="lyr-mat" title="Chọn vật liệu theo bảng mô đun của thầy – tự điền giá trị khuyên dùng">
    <option value="">${T ? "" : (name ? "Vật liệu khác (theo tên)" : "— Chọn vật liệu —")}</option>
    ${RANGES.map(r => `<option value="${r.key}"${T && T.key === r.key ? " selected" : ""}>${esc(r.label)}</option>`).join("")}</select>`;
}
function applyMat(sel){
  const r = RANGES.find(x => x.key === sel.value); if (!r || !r.def) return;
  const tr = sel.closest("tr"), d = r.def;
  const set = (k, v) => { const el = tr.querySelector(`[data-k=${k}]`); if (el && v !== undefined) el.value = v; };
  set("name", d.name); ["Ev", "Et", "Eku", "Rku", "tier", "ku_type"].forEach(k => set(k, d[k]));
  set("c", d.c ?? ""); set("phi", d.phi ?? "");
  const dot = tr.querySelector(".tier-dot"); if (dot) { dot.classList.toggle("is-mat", d.tier === "mat"); dot.classList.toggle("is-mong", d.tier !== "mat"); }
  const h = tr.querySelector("[data-k=h]"); if (h && !h.value) h.focus();
  toast(`Đã điền ${r.label} theo giá trị khuyên dùng. Nhập chiều dày h.`);
  updateAltPreview(sel.closest(".alt")); scheduleCalc();
}
function clampToRange(inp){
  const tr = inp.closest("tr"); const T = rangeRow(tr.querySelector("[data-k=name]")?.value || ""); if (!T) return;
  const spec = T[inp.dataset.k]; if (!Array.isArray(spec)) return;
  if (inp.dataset.k === "Rku" && (tr.querySelector("[data-k=ku_type]")?.value || "none") === "none") return;
  const v = parseNum(inp.value); if (v === null) return;
  const c = Math.min(Math.max(v, spec[0]), spec[1]);
  if (c !== v) { inp.value = c; toast(`${T.label}: giới hạn ${fmtR(spec)} – đã đưa ${String(v).replace(".", ",")} về ${String(c).replace(".", ",")}.`, 4000); updateAltPreview(inp.closest(".alt")); scheduleCalc(); }
}
document.addEventListener("change", e => {
  const t = e.target;
  if (t.classList && t.classList.contains("lyr-mat")) applyMat(t);
  else if (t.dataset && ["Ev", "Et", "Eku", "Rku"].includes(t.dataset.k) && t.closest(".alt")) clampToRange(t);
});
function delLayer(btn){
  const alt = btn.closest(".alt");
  btn.closest("tr").remove();
  updateAltPreview(alt);
}
function mv(btn, d){
  const tr = btn.closest("tr");
  const alt = btn.closest(".alt");
  if (d < 0 && tr.previousElementSibling) tr.parentNode.insertBefore(tr, tr.previousElementSibling);
  if (d > 0 && tr.nextElementSibling) tr.parentNode.insertBefore(tr.nextElementSibling, tr);
  updateAltPreview(alt);
}
function matSelect(){
  if (!MATS.length) return "";
  return `<select class="matpick" style="max-width:360px" title="Chọn vật liệu từ Phụ lục C"><option value="">— Chọn vật liệu từ Phụ lục C để thêm lớp —</option>${MATS.map((m,i)=>`<option value="${i}">${esc(m.material)}${m.table?" ("+esc(m.table)+")":""}</option>`).join("")}</select>`;
}
function altBox(a){
  return `<div class="alt">
    <div class="alt-head">
      <input data-k="altname" value="${esc(a.name)}" title="Tên phương án kết cấu">
      <button type="button" class="btn-del-alt" title="Xoá phương án kết cấu này" onclick="this.closest('.alt').remove()">${ICO_DEL}<span>Xoá phương án</span></button>
    </div>
    <div class="alt-body">
      <div class="alt-table-col">
        <div class="tbl-wrap">
          <table>
            <thead>
              <tr>
                <th class="th-txt">Lớp vật liệu (từ trên xuống) · tầng · kiểm kéo uốn</th>
                <th class="th-num">h (cm)</th>
                <th class="th-num">E võng</th>
                <th class="th-num">E trượt</th>
                <th class="th-num">E kéo uốn</th>
                <th class="th-num">Rku (MPa)</th>
                <th title="Chỉ nhập cho lớp vật liệu kém dính để kiểm toán cắt trượt trong lớp">c (MPa) / φ (°)</th>
                <th></th>
              </tr>
            </thead>
            <tbody>${(a.layers || []).map(layerRow).join("")}</tbody>
          </table>
        </div>
        <div class="row">
          <button type="button" class="small" onclick="addLayer(this)" title="Thêm một lớp vật liệu mới">${ICO_PLUS}<span>Thêm lớp</span></button>
          ${matSelect()}
        </div>
      </div>
      <div class="alt-xsec" aria-label="Hình cắt kết cấu thu gọn"></div>
    </div>
  </div>`;
}
let RANGES = [];
function unacc(s){ return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "d").toLowerCase(); }
function rangeRow(name){ const u = unacc(name); return RANGES.find(r => new RegExp(r.match).test(u)); }
const fmtR = r => (r[0] === r[1] ? String(r[0]) : r[0] + "–" + r[1]).replace(/\./g, ",");
function refreshHints(altEl){
  altEl.querySelectorAll("tbody tr").forEach(tr => {
    const name = tr.querySelector("[data-k=name]")?.value || "";
    const T = name.trim() ? rangeRow(name) : null;
    const nmCell = tr.querySelector("[data-k=name]").closest("td");
    let nh = nmCell.querySelector(".rng"); if (!nh) { nh = document.createElement("div"); nh.className = "rng rng-name"; nmCell.appendChild(nh); }
    nh.textContent = !name.trim() ? "" : T ? "" : "Không có trong bảng thầy – theo Phụ lục C";
    const ms = tr.querySelector(".lyr-mat"); if (ms && ms.value !== (T ? T.key : "")) { ms.value = T ? T.key : ""; if (ms.options[0]) ms.options[0].text = T ? "" : (name ? "Vật liệu khác (theo tên)" : "— Chọn vật liệu —"); }
    nh.classList.toggle("rng-miss", !!name.trim() && !T);
    const ev = parseNum(tr.querySelector("[data-k=Ev]")?.value);
    const ku = tr.querySelector("[data-k=ku_type]")?.value || "none";
    ["Ev", "Et", "Eku", "Rku"].forEach(k => {
      const inp = tr.querySelector(`[data-k=${k}]`); if (!inp) return;
      let h = inp.parentNode.querySelector(".rng"); if (!h) { h = document.createElement("div"); h.className = "rng"; inp.parentNode.appendChild(h); }
      const spec = T ? T[k] : null, note = (T && T.note && T.note[k]) || "";
      let txt = "", bad = false, tip = "";
      const v = parseNum(inp.value);
      inp.readOnly = false; inp.classList.remove("locked"); inp.placeholder = "";
      if (k === "Rku" && ku === "none") { inp.value = ""; inp.readOnly = true; inp.classList.add("locked"); inp.placeholder = "–";
        h.textContent = "không kiểm kéo uốn"; h.title = ""; inp.classList.remove("out-rng"); return; }
      if (spec === "same") { txt = "= E võng"; tip = "Thầy: lấy giống E võng (ô tự điền theo E võng)";
        if (ev !== null) inp.value = String(ev); inp.readOnly = true; inp.classList.add("locked"); }
      else if (Array.isArray(spec)) {
        txt = fmtR(spec) + (k === "Ev" && T.rec ? " · khuyên " + T.rec.Ev : "");
        const active = k !== "Rku" || ku !== "none";
        bad = active && inp.value !== "" && v !== null && (v < spec[0] - 1e-9 || v > spec[1] + 1e-9);
        if (!active) txt = "";
        tip = (T.label + ": " + fmtR(spec) + (note ? " – " + note : ""));
      } else if (T && note) { txt = "chưa có"; tip = note; }
      h.textContent = txt; h.title = tip; inp.classList.toggle("out-rng", !!bad);
      if (bad) inp.title = "Ngoài giới hạn: " + tip; else if (inp.title.startsWith("Ngoài giới hạn")) inp.removeAttribute("title");
    });
  });
}
function updateAltPreview(altEl){
  if (!altEl) return;
  if (RANGES.length) refreshHints(altEl);
  if (typeof scheduleCalc === "function" && !document.body.dataset.filling) scheduleCalc();
  const box = altEl.querySelector(".alt-xsec");
  if (!box) return;
  const rows = [...altEl.querySelectorAll("tbody tr")].map(tr => ({
    name: tr.querySelector("[data-k=name]")?.value || "",
    h: parseNum(tr.querySelector("[data-k=h]")?.value),
    tier: tr.querySelector("[data-k=tier]")?.value || "mong"
  }));
  const totalH = rows.reduce((s, r) => s + (r.h > 0 ? r.h : 0), 0);
  const matTones = ["#2b3a5c", "#3d4f78", "#53689a"];
  const mongTones = ["#f3e6c4", "#ead8a8", "#dfc88c"];
  let matIdx = 0, mongIdx = 0;
  const scale = totalH > 85 ? (210 / totalH) : 2.5;
  const bandsHtml = rows.length ? rows.map(r => {
    const hVal = r.h > 0 ? r.h : 0;
    const px = Math.max(14, Math.round(hVal * scale));
    const isMat = r.tier === "mat";
    const bg = isMat ? matTones[matIdx++ % matTones.length] : mongTones[mongIdx++ % mongTones.length];
    const hTxt = hVal ? (hVal % 1 === 0 ? String(hVal) : hVal.toFixed(1).replace(".", ",")) + " cm" : "–";
    const lbl = r.name.trim() || "(chưa đặt tên)";
    return `<div class="xsec-band ${isMat ? "tier-mat" : "tier-mong"}" style="height:${px}px;background:${bg}" title="${esc(lbl)} · h = ${esc(hTxt)}">
      <span class="xsec-h">${esc(hTxt)}</span>
      <span class="xsec-name">${esc(lbl)}</span>
    </div>`;
  }).join("") : `<div class="xsec-empty">Chưa có lớp vật liệu</div>`;
  const totalTxt = totalH > 0 ? (totalH % 1 === 0 ? String(totalH) : totalH.toFixed(1).replace(".", ",")) : "0";
  box.innerHTML = `<div class="xsec-head"><span>Mặt cắt</span><span class="xsec-total">H = ${esc(totalTxt)} cm</span></div>
    <div class="xsec-stack">${bandsHtml}<div class="xsec-soil"><span>Nền đất</span></div></div>
    <div class="xsec-legend"><span><i class="tier-dot is-mat"></i>Tầng mặt</span><span><i class="tier-dot is-mong"></i>Tầng móng</span></div>`;
}
function updateAllAltPreviews(){
  document.querySelectorAll("#alts .alt").forEach(updateAltPreview);
}
function renderAlts(list){
  $("#alts").innerHTML = list.map(altBox).join("");
  updateAllAltPreviews();
}
function addAlt(){
  $("#alts").insertAdjacentHTML("beforeend", altBox({name:"Phương án " + (document.querySelectorAll(".alt").length+1), layers:[]}));
  updateAllAltPreviews();
}
function addLayer(btn, L){
  const alt = btn.closest(".alt");
  alt.querySelector("tbody").insertAdjacentHTML("beforeend", layerRow(L || {name:"",h:"",Ev:"",Et:"",Eku:"",Rku:"",tier:"mong",ku_type:"none",c:"",phi:""}));
  updateAltPreview(alt);
}

document.addEventListener("change", e => {
  if (e.target.classList.contains("matpick") && e.target.value !== "") {
    const m = MATS[+e.target.value]; const v = x => (x===null||x===undefined)?"":x;
    const Ev = v(m.E_deflection_MPa), Et = v(m.E_shear_MPa) || Ev, Eku = v(m.E_flexural_MPa) || Ev;
    const isBTN = /nhựa|BTN/i.test(m.material);
    addLayer(e.target, {name:m.material, h:"", Ev, Et, Eku, Rku:v(m.Rku_MPa), tier: isBTN?"mat":"mong",
      ku_type: m.Rku_MPa ? (isBTN ? "btn1" : "da_vc") : "none", c: v(m.c_MPa), phi: v(m.phi_deg)});
    e.target.value = ""; toast("Đã thêm lớp. Kiểm tra lại E, Rku, chiều dày và loại vật liệu.");
    return;
  }
  const alt = e.target.closest && e.target.closest(".alt");
  if (alt) {
    if (e.target.dataset && e.target.dataset.k === "tier") {
      const dot = e.target.closest("tr")?.querySelector(".tier-dot");
      if (dot) {
        const isMat = e.target.value === "mat";
        dot.classList.toggle("is-mat", isMat);
        dot.classList.toggle("is-mong", !isMat);
        dot.title = isMat ? "Tầng mặt" : "Tầng móng";
      }
    }
    updateAltPreview(alt);
  }
});
document.addEventListener("input", e => {
  const alt = e.target.closest && e.target.closest(".alt");
  if (alt && e.target.dataset && ["h", "name", "Ev", "Et", "Eku", "Rku"].includes(e.target.dataset.k)) {
    updateAltPreview(alt);
  }
});

function collect(){
  const info = {}; document.querySelectorAll("#info [data-k]").forEach(i => info[i.dataset.k] = i.value);
  const project = {brief: $("#brief").value}; document.querySelectorAll("#project [data-k]").forEach(i => project[i.dataset.k] = i.value);
  const vehicles = [...document.querySelectorAll("#veh tbody tr")].map(tr => { const o={}; tr.querySelectorAll("[data-k]").forEach(i=>o[i.dataset.k]=i.value); return o; })
     .filter(v => v.name || v.n);
  const alternatives = [...document.querySelectorAll(".alt")].map(div => ({
    name: div.querySelector("[data-k=altname]").value,
    layers: [...div.querySelectorAll("tbody tr")].map(tr => { const o={}; tr.querySelectorAll("[data-k]").forEach(i=>o[i.dataset.k]=i.value); return o; })
  }));
  const comparison = {construction: $("#cmp_construction").value, environment: $("#cmp_environment").value, conclusion: $("#cmp_conclusion").value};
  return {info, project, vehicles, alternatives, comparison};
}
function fill(d){
  renderInfo(d.info||{});
  renderProject(d.project||{});
  renderVeh(d.vehicles||[]);
  renderAlts(d.alternatives||[]);
  const c = d.comparison||{};
  $("#cmp_construction").value = c.construction||"";
  $("#cmp_environment").value = c.environment||"";
  $("#cmp_conclusion").value = c.conclusion||"";
}

// Điền sẵn họ tên / lớp / MSSV của sinh viên đang đăng nhập vào trang bìa (chỉ ô còn trống).
function applyProfile(){
  const u = window.ME; if (!u || u.role !== "student") return;
  const set = (k, v) => { const el = document.querySelector(`#info [data-k=${k}]`); if (el && v && !el.value) el.value = v; };
  set("svth", u.name); set("lop", u.class_name); set("mssv", u.mssv);
}
async function loadDefaults(){ fill(await (await fetch("/api/defaults")).json()); applyProfile(); toast("Đã nạp số liệu mẫu (bài tập lớn)."); scheduleCalc(); }
function saveFile(){
  const b = new Blob([JSON.stringify(collect(), null, 2)], {type:"application/json"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "du_lieu_BTL.json"; a.click();
}
function openFile(inp){
  const f = inp.files[0]; if (!f) return;
  const r = new FileReader();
  r.onload = () => { fill(JSON.parse(r.result)); toast("Đã mở " + f.name); calc({auto: true}); };
  r.readAsText(f, "utf-8"); inp.value = "";
}

const f = (x, n=2) => (x===null||x===undefined) ? "–" : Number(x).toFixed(n).replace(".", ",");
const okc = b => b ? `<span class="ok">Đạt</span>` : `<span class="bad">Không đạt</span>`;
async function post(url, body){
  const r = await fetch(url, {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(body || collect())});
  if (!r.ok) { const e = await r.json().catch(()=>({error:r.statusText})); const er = new Error(e.error || "Lỗi"); er.issues = e.issues; throw er; }
  return r;
}
function figHtml(b){
  const cols = ["#2b3a5c", "#3d4f78", "#f3e6c4", "#ead8a8"];
  const dark = [true, true, false, false];
  const fmt = v => (v===null||v===undefined) ? "" : String(v).replace(".", ",");
  const rows = (b.layers || []).map((L, i) => {
    const px = Math.max(Number(L.h) || 0, 4) * 4;
    return `<div class="fig-layer" style="height:${px}px;background:${cols[i % cols.length]};color:${dark[i % cols.length] ? "#f5f7fb" : "#1f2a44"}">
      <span class="fig-h">${esc(fmt(L.h))} cm</span>
      <span class="fig-name">${esc(L.name)} (E = ${esc(fmt(L.Ev))} MPa)</span>
    </div>`;
  }).join("");
  const soil = `<div class="fig-soil"><span class="fig-soil-lbl">Nền đất E<sub>0</sub> = ${esc(fmt(b.E0))} MPa</span></div>`;
  return `<div class="fig-xsec">${rows}${soil}</div>`;
}
function renderBlocks(blocks){
  if (!Array.isArray(blocks) || !blocks.length) return "";
  return `<div class="blocks">` + blocks.map(b => {
    if (!b || b.k === "pb") return "";
    if (b.k === "h1") return `<h1>${b.html || ""}</h1>`;
    if (b.k === "h2") return `<h2>${b.html || ""}</h2>`;
    if (b.k === "h3") return `<h3>${b.html || ""}</h3>`;
    if (b.k === "p") return `<p class="blk-p">${b.html || ""}</p>`;
    if (b.k === "note") return `<p class="blk-note">${b.html || ""}</p>`;
    if (b.k === "eq") return `<div class="blk-eq">${b.html || ""}</div>`;
    if (b.k === "res") return `<div class="blk-res">${b.html || ""}</div>`;
    if (b.k === "check") return `<div class="blk-check ${b.ok ? "is-ok" : "is-bad"}">${b.html || ""}</div>`;
    if (b.k === "concl") return `<div class="blk-concl ${b.ok ? "is-ok" : "is-bad"}">${b.html || ""}</div>`;
    if (b.k === "fig") return figHtml(b);
    if (b.k === "table") {
      const head = (b.head_html || []).map(c => `<th>${c}</th>`).join("");
      const rows = (b.rows_html || []);
      const body = rows.map((r, idx) => {
        const cls = (b.total && idx === rows.length - 1) ? ` class="total-row"` : "";
        return `<tr${cls}>${r.map(c => `<td>${c}</td>`).join("")}</tr>`;
      }).join("");
      return `<div class="blk-tbl-wrap"><table class="blk-tbl"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
    }
    return "";
  }).join("") + `</div>`;
}
function toggleCheckRow(tr){
  const next = tr.nextElementSibling;
  if (!next || !next.classList.contains("step-row")) return;
  const open = next.hidden;
  next.hidden = !open;
  const c = tr.querySelector(".caret");
  if (c) c.textContent = open ? "▾" : "▸";
  tr.classList.toggle("open", open);
}
function toggleAllSteps(btn, open){
  const card = btn.closest(".alt-card");
  if (!card) return;
  card.querySelectorAll("tr.chk-row").forEach(tr => {
    const next = tr.nextElementSibling;
    if (!next || !next.classList.contains("step-row")) return;
    next.hidden = !open;
    const c = tr.querySelector(".caret");
    if (c) c.textContent = open ? "▾" : "▸";
    tr.classList.toggle("open", open);
  });
}
function updateSidebarResultBadge(alts){
  const badge = $("#nav-res-badge");
  if (!badge) return;
  if (!alts || !alts.length) {
    badge.className = "nav-badge";
    badge.textContent = "";
    return;
  }
  const allOk = alts.every(a => a.ok), clean = alts.every(a => !a.nIss);
  badge.className = "nav-badge " + (!allOk ? "is-bad" : clean ? "is-ok" : "is-warn");
  badge.textContent = !allOk ? "Chưa đạt" : clean ? "Đạt" : "Còn lỗi";
}
const LV = {nhap: ["Nhập sai – phải sửa mới tính được", "is-nhap"], loi: ["Lỗi theo TCCS 38 / lưu ý của thầy – nên sửa trước khi nộp", "is-loi"], canh_bao: ["Nên xem lại", "is-cb"]};
let ISSUES = [];
function issuesHtml(list){
  ISSUES = list || [];
  if (!ISSUES.length) return `<div class="iss-box is-clean"><b>✓ Không phát hiện lỗi nhập liệu hay lỗi cấu tạo theo các lưu ý của thầy.</b></div>`;
  let h = `<div class="iss-box"><div class="iss-title">Kiểm tra số liệu và cấu tạo: ${ISSUES.length} mục</div>`;
  for (const lv of ["nhap", "loi", "canh_bao"]) {
    const items = ISSUES.map((x, i) => [x, i]).filter(([x]) => x.level === lv);
    if (!items.length) continue;
    h += `<div class="iss-grp ${LV[lv][1]}"><div class="iss-grp-h">${LV[lv][0]} (${items.length})</div><ul>` +
      items.map(([x, i]) => `<li><span class="iss-src">${esc(x.src || "")}</span>${esc(x.msg)}` +
        ((x.alt !== undefined && x.alt !== null) || x.field || x.veh !== undefined ? ` <a href="#" class="iss-go" onclick="goIssue(${i});return false">→ đến ô</a>` : "") + `</li>`).join("") +
      `</ul></div>`;
  }
  return h + `</div>`;
}
function issueTarget(x){
  let row = null, el = null;
  if (x.alt !== undefined && x.alt !== null) {
    const alt = document.querySelectorAll("#alts .alt")[x.alt];
    if (alt) {
      row = (x.layer !== undefined && x.layer !== null) ? alt.querySelectorAll("tbody tr")[x.layer] : null;
      el = row && x.field ? row.querySelector(`[data-k="${x.field}"]`) : (row || alt);
    }
  } else if (x.veh !== undefined && x.veh !== null) {
    row = [...document.querySelectorAll("#veh tbody tr")].filter(tr => [...tr.querySelectorAll("[data-k]")].some(i => i.value))[x.veh];
    el = row && x.field ? row.querySelector(`[data-k="${x.field}"]`) : row;
  } else if (x.field) {
    el = document.querySelector(`#project [data-k="${x.field}"]`);
  }
  return {row, el};
}
function markIssues(list){
  document.querySelectorAll(".iss-row, .iss-in").forEach(e => { e.classList.remove("iss-row", "iss-in", "is-nhap", "is-loi", "is-cb"); if (e.dataset.iss) e.removeAttribute("title"); e.removeAttribute("data-iss"); });
  document.querySelectorAll(".iss-legend").forEach(e => e.remove());
  if ((list || []).length) document.querySelectorAll("#alts .alt").forEach(a => a.querySelector(".tbl-wrap").insertAdjacentHTML("afterend",
    `<div class="iss-legend">Ô tô màu = số liệu/cấu tạo sai so với TCCS 38 hoặc lưu ý của thầy (khác với kết quả kiểm toán cường độ). Rê chuột vào ô để xem lý do.<i style="background:#e65100"></i>nên sửa<i style="background:#b38f00"></i>nên xem lại</div>`));
  (list || []).forEach(x => {
    const {row, el} = issueTarget(x);
    const cls = LV[x.level][1];
    const put = (e) => {   // giữ màu của lỗi nặng nhất
      const rank = c => ["is-nhap", "is-loi", "is-cb"].indexOf(c);
      const cur = ["is-nhap", "is-loi", "is-cb"].find(c => e.classList.contains(c));
      if (!cur || rank(cls) < rank(cur)) { if (cur) e.classList.remove(cur); e.classList.add(cls); }
    };
    if (row) { row.classList.add("iss-row"); put(row); }
    if (el && el !== row && el.matches("input,select")) {
      el.classList.add("iss-in"); put(el);
      el.title = (el.dataset.iss ? el.dataset.iss + "\n" : "") + "• " + x.msg; el.dataset.iss = el.title;
    }
  });
}
function goIssue(i){
  const {row, el} = issueTarget(ISSUES[i]);
  const t = el || row; if (!t) return;
  t.scrollIntoView({behavior: "smooth", block: "center"});
  if (t.focus) setTimeout(() => t.focus(), 400);
}
function showInputIssues(err){
  if (err.issues && err.issues.length) {
    $("#results").innerHTML = `<div class="sec-head"><span class="sec-num">6</span><div class="sec-head-text"><h2>Kết quả</h2><p class="sec-desc">Chưa tính được vì số liệu nhập có lỗi.</p></div></div>` + issuesHtml(err.issues);
    markIssues(err.issues);
    if (!err.auto) toast(err.message, 6000);
  } else if (!err.auto) toast("Lỗi: " + err.message, 8000);
  else $("#results").innerHTML = `<div class="iss-box"><div class="iss-grp is-nhap"><div class="iss-grp-h">Chưa tính được</div>${esc(err.message)}</div></div>`;
}
document.addEventListener("input", e => { if (e.target.classList && e.target.classList.contains("iss-in")) e.target.classList.remove("iss-in", "is-nhap", "is-loi", "is-cb"); });
const CL_ST = {dat: ["Đạt", "cl-dat"], chua: ["Chưa đạt", "cl-chua"], xem: ["Nên xem lại", "cl-xem"], na: ["Không áp dụng", "cl-na"]};
function checklistHtml(rows, common, withCommon){
  const all = (withCommon ? (common || []).map(x => Object.assign({}, x, {title: x.title + " (chung)"})) : []).concat(rows || []);
  if (!all.length) return "";
  const nC = all.filter(x => x.status === "chua").length, nD = all.filter(x => x.status === "dat").length;
  return `<div class="cl-wrap"><div class="cl-head">Đối chiếu lưu ý của thầy <span class="cl-sum">${nD} đạt · <b class="${nC ? "bad" : "ok"}">${nC} chưa đạt</b></span></div>
    <table class="cl-table"><thead><tr><th>#</th><th class="th-txt">Lưu ý</th><th>Kết quả</th><th class="th-txt">Chi tiết</th></tr></thead><tbody>` +
    all.map((x, i) => `<tr class="${CL_ST[x.status][1]}"><td>${i + 1}</td><td>${esc(x.title)}<div class="cl-src">${esc(x.src)}</div></td>
      <td><span class="cl-badge">${CL_ST[x.status][0]}</span></td>
      <td>${x.msgs && x.msgs.length ? `<ul>${x.msgs.map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : esc(x.note || "")}</td></tr>`).join("") +
    `</tbody></table></div>`;
}
/* ----- tự tính lại ----- */
let CALC_BUSY = false, CALC_AGAIN = false, AUTO_T = null;
function setStatus(txt, busy){ const s = $("#res-status"); if (s) { s.textContent = txt; s.classList.toggle("busy", !!busy); } }
function paneState(){
  const r = $("#results");
  return {top: r.scrollTop,
    det: [...r.querySelectorAll("details")].map(d => d.open),
    steps: [...r.querySelectorAll("tr.step-row")].map(x => !x.hidden)};
}
function restorePane(st){
  if (!st) return;
  const r = $("#results");
  r.querySelectorAll("details").forEach((d, i) => { if (st.det[i] !== undefined) d.open = st.det[i]; });
  r.querySelectorAll("tr.step-row").forEach((x, i) => { if (st.steps[i]) { x.hidden = false; const c = x.previousElementSibling; c?.classList.add("open"); const k = c?.querySelector(".caret"); if (k) k.textContent = "▾"; } });
  r.scrollTop = st.top;
}
function scheduleCalc(){
  if (!$("#autocalc")?.checked) { setStatus("Chưa tính lại"); return; }
  clearTimeout(AUTO_T); setStatus("Đang chờ…", true);
  AUTO_T = setTimeout(() => calc({auto: true}), 700);
}
document.addEventListener("input", e => {
  const t = e.target; if (!t.closest) return;
  if (t.closest("#info, #k65box, .cmp-stack") || t.id === "brief" || t.id === "autocalc") return;
  if (t.closest("main")) scheduleCalc();
});
document.addEventListener("change", e => {
  const t = e.target; if (!t.closest) return;
  if (t.matches("select") && t.closest("main") && !t.classList.contains("matpick")) scheduleCalc();
  if (t.id === "autocalc" && t.checked) calc({auto: true});
});
async function calc(opts = {}){
  const auto = !!opts.auto;
  if (CALC_BUSY) { CALC_AGAIN = true; return; }
  CALC_BUSY = true;
  const btn = $("#btn-calc");
  if (!auto) { setBtnBusy(btn, true); toast("Đang tính…", 1500); }
  setStatus("Đang tính…", true);
  const st = paneState();
  try {
    const inputAlts = collect().alternatives || [];
    const d = await (await post("/api/calc")).json();
    const t = d.traffic, e = d.eyc, m = d.model || {};
    const alts = m.alts || [];


    let h = `<div class="sec-head">
      <span class="sec-num">6</span>
      <div class="sec-head-text">
        <h2>Kết quả</h2>
        <p class="sec-desc">Tổng hợp lưu lượng tính toán, mô đun đàn hồi yêu cầu và kiểm toán các phương án kết cấu.</p>
      </div>
    </div>`;
    h += issuesHtml(d.issues); markIssues(d.issues);
    const nIss = idx => (d.issues || []).filter(x => x.alt === idx && x.level !== "canh_bao" && x.src !== "Kết quả kiểm toán").length;
    const badge = (alt, idx) => !alt.ok ? `<span class="badge bad-pill">KHÔNG ĐẠT</span>`
      : nIss(idx) ? `<span class="badge warn-pill" title="Kiểm toán cường độ đạt, nhưng cấu tạo/vật liệu còn lỗi – xem khung Kiểm tra ở trên">ĐẠT KIỂM TOÁN · CÒN ${nIss(idx)} LỖI CẤU TẠO</span>`
      : `<span class="badge ok-pill">ĐẠT</span>`;
    alts.forEach((a, i) => a.nIss = nIss(i));

    if (alts.length >= 2) {
      h += `<div class="cmp-strip">` + alts.map((alt, idx) => {
        const src = inputAlts[idx] || inputAlts.find(a => a.name === alt.name);
        const totalH = src ? (src.layers || []).reduce((s, L) => s + (parseNum(L.h) || 0), 0) : 0;
        const hTxt = totalH > 0 ? f(totalH, totalH % 1 === 0 ? 0 : 1) + " cm" : "–";
        const ratios = (alt.checks || [])
          .filter(c => c.ratio !== null && c.ratio !== undefined && isFinite(Number(c.ratio)))
          .map(c => (Number(c.ratio) - 1) * 100);
        const minR = ratios.length ? Math.min(...ratios) : null;
        const minTxt = minR === null ? "–" : ((minR >= 0 ? "+" : "") + minR.toFixed(1).replace(".", ",") + " %");
        const minCls = minR === null ? "" : (minR >= 0 ? "ok" : "bad");
        return `<div class="cmp-card ${!alt.ok ? "is-bad" : alt.nIss ? "is-warn" : "is-ok"}">
          <div class="cmp-top">
            <span class="cmp-name">${esc(alt.name)}</span>
            ${badge(alt, idx)}
          </div>
          <div class="cmp-metrics">
            <div>Tổng chiều dày<strong>${esc(hTxt)}</strong></div>
            <div>Dự trữ nhỏ nhất<strong class="${minCls}">${esc(minTxt)}</strong></div>
          </div>
        </div>`;
      }).join("") + `</div>`;
    }

    h += `<div class="kpi">
      <div class="kpi-card"><span class="kpi-lbl">Lưu lượng N<sub>tk</sub></span><b>${f(t.Ntk,2)}</b><span class="kpi-unit">trục/ngđ</span></div>
      <div class="kpi-card"><span class="kpi-lbl">Tính toán N<sub>tt</sub></span><b>${f(t.Ntt,2)}</b><span class="kpi-unit">trục/làn.ngđ</span></div>
      <div class="kpi-card"><span class="kpi-lbl">Tích luỹ N<sub>e</sub> (${t.years} năm)</span><b>${(t.Ne/1e6).toFixed(3).replace(".",",")}·10⁶</b><span class="kpi-unit">trục tiêu chuẩn</span></div>
      <div class="kpi-card"><span class="kpi-lbl">E<sub>yc</sub> Bảng 9</span><b>${f(e.table_value,2)}</b><span class="kpi-unit">MPa</span></div>
      <div class="kpi-card kpi-primary"><span class="kpi-lbl">E<sub>yc</sub> chọn</span><b>${f(e.Eyc,2)}</b><span class="kpi-unit">MPa (min ${f(e.emin,0)})</span></div>
    </div>`;

    h += `<details><summary>Số liệu giao thông và Eyc (xem các bước)</summary><div class="det-body">${renderBlocks(m.traffic)}${renderBlocks(m.eyc)}</div></details>`;
    alts.forEach((alt, aIdx) => {
      const introBlocks = (alt.intro || []).filter(b => b.k !== "h1");
      const outroBlocks = (alt.outro || []).filter(b => b.k !== "table" && b.k !== "h2");
      const CL = ((d.checklist || {}).alts || [])[aIdx] || [];
      const ech3 = CL.find(x => x.key === "ech3");
      const rowsHtml = (alt.checks || []).map(chk => {
        const unit = chk.unit ? " " + esc(chk.unit) : "";
        let resvHtml = "–";
        if (chk.ratio !== null && chk.ratio !== undefined && isFinite(Number(chk.ratio))) {
          const r = Number(chk.ratio);
          const wPct = Math.max(0, Math.min(r, 2) / 2 * 100);
          const pct = (r - 1) * 100;
          const txt = (pct >= 0 ? "+" : "") + pct.toFixed(1).replace(".", ",") + " %";
          resvHtml = `<span class="resv"><span class="resv-bar"><span class="resv-fill ${chk.ok ? "is-ok" : "is-bad"}" style="width:0%" data-w="${wPct.toFixed(1)}%"></span></span><span class="resv-txt">${txt}</span></span>`;
        }
        return `<tr class="chk-row" onclick="toggleCheckRow(this)">
          <td><span class="caret">▸</span>${esc(chk.title)}</td>
          <td>${chk.cond_html || ""}</td>
          <td>${esc(chk.vL)}${unit}</td>
          <td>${esc(chk.vR)}${unit}</td>
          <td>${resvHtml}</td>
          <td>${chk.key === "dv" && chk.ok && ech3 && ech3.status === "chua" ? `<span class="warnc" title="Thầy khống chế Ech không vượt Kdv·Eyc quá 3 %">Đạt, nhưng dư &gt; 3 %</span>` : okc(chk.ok)}</td>
        </tr>
        <tr class="step-row" hidden><td colspan="6"><div class="step-box">${renderBlocks(chk.blocks)}</div></td></tr>`;
      }).join("");
      h += `<div class="alt-card">
        <div class="alt-card-head">
          <h3>${esc(alt.name)}</h3>
          ${badge(alt, aIdx)}
        </div>
        <details><summary>Kết cấu và số liệu các lớp</summary><div class="det-body">${renderBlocks(introBlocks)}</div></details>
        <div class="chk-actions">
          <button type="button" class="small" onclick="toggleAllSteps(this, true)" title="Mở toàn bộ chi tiết bước tính của phương án này">Mở tất cả bước tính</button>
          <button type="button" class="small" onclick="toggleAllSteps(this, false)" title="Thu gọn toàn bộ chi tiết bước tính">Thu gọn</button>
        </div>
        <div class="blk-tbl-wrap">
          <table class="chk-table">
            <thead><tr><th class="th-txt">Kiểm toán</th><th>Điều kiện</th><th>Tính toán</th><th>Cho phép</th><th>Dự trữ</th><th>KQ</th></tr></thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>
        ${checklistHtml(CL, (d.checklist || {}).common, aIdx === 0)}
        ${renderBlocks(outroBlocks)}
        ${CL.some(x => x.status === "chua") ? `<div class="blk-concl is-warn">Tuy đạt kiểm toán cường độ, phương án này còn <b>${CL.filter(x => x.status === "chua").length}</b> lưu ý của thầy chưa đạt (xem bảng “Đối chiếu lưu ý của thầy” ở trên). Cần sửa trước khi nộp.</div>` : ""}
      </div>`;
    });
    if (Array.isArray(m.compare) && m.compare.length) {
      h += `<details><summary>So sánh các phương án</summary><div class="det-body">${renderBlocks(m.compare)}</div></details>`;
    }
    $("#results").innerHTML = h;
    updateSidebarResultBadge(alts);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      document.querySelectorAll("#results .resv-fill[data-w]").forEach(el => {
        el.style.width = el.dataset.w;
      });
    }));
    restorePane(st);
    setStatus("Đã cập nhật " + new Date().toLocaleTimeString("vi-VN"));
  } catch (err) {
    err.auto = auto; showInputIssues(err);
    setStatus(err.issues ? "Số liệu có lỗi" : "Lỗi");
  } finally {
    setBtnBusy(btn, false);
    CALC_BUSY = false;
    if (CALC_AGAIN) { CALC_AGAIN = false; calc({auto: true}); }
  }
}
async function exportDocx(){
  const btn = $("#btn-docx");
  setBtnBusy(btn, true);
  toast("Đang tạo file Word…", 3000);
  try {
    const r = await post("/api/docx"); const b = await r.blob();
    const a = document.createElement("a"); a.href = URL.createObjectURL(b);
    const sv = (collect().info.svth || "BTL").trim().replace(/\s+/g, "_");
    a.download = `BTL_ao_duong_${sv}.docx`; a.click(); toast("Đã tạo file Word.");
  } catch (err) {
    showInputIssues(err);
  } finally {
    setBtnBusy(btn, false);
  }
}

/* Sidebar active section tracking */
(function initSidebarObserver(){
  const links = [...document.querySelectorAll("#sidenav .nav-item")];
  const secs = links.map(a => document.getElementById(a.dataset.sec)).filter(Boolean);
  if (!secs.length || typeof IntersectionObserver === "undefined") return;
  const setActive = id => links.forEach(a => a.classList.toggle("active", a.dataset.sec === id));
  const vis = new Map();
  const io = new IntersectionObserver(entries => {
    entries.forEach(e => vis.set(e.target.id, e.isIntersecting ? e.intersectionRatio : 0));
    let bestId = null, bestScore = 0;
    secs.forEach(s => {
      const r = vis.get(s.id) || 0;
      if (r > bestScore) { bestScore = r; bestId = s.id; }
    });
    if (bestId) setActive(bestId);
  }, { rootMargin: "-15% 0px -55% 0px", threshold: [0, 0.1, 0.3, 0.6] });
  secs.forEach(s => io.observe(s));
  links.forEach(a => a.addEventListener("click", () => setActive(a.dataset.sec)));
})();

(async () => {
  await window.sessionReady;            // chờ kiểm tra đăng nhập (session.js)
  OPT = await (await fetch("/api/options")).json();
  try { MATS = await (await fetch("/api/materials")).json(); } catch(e) { MATS = []; }
  try { RANGES = (await (await fetch("/api/ranges")).json()).items || []; } catch(e) { RANGES = []; }
  try { SOILS = await (await fetch("/api/soils")).json(); } catch(e) { SOILS = []; }
  await k65Init();
  await loadDefaults();
  calc({auto: true});
})();
