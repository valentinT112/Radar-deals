// Piese comune. Textul din anunțuri intră în pagină doar ca text, niciodată ca HTML.
export const h = (tag, attrs, ...kids) => {
  const [name, ...cls] = tag.split("."), e = document.createElement(name || "div");
  if (cls.length) e.className = cls.join(" ");
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "href") { if (/^(https?:\/\/|#|\/)/.test(v)) e.setAttribute("href", v); if (/^https?:/.test(v)) { e.target = "_blank"; e.rel = "noopener noreferrer"; } }
    else if (k === "value") e.value = v; else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false).map(x => x instanceof Node ? x : String(x)));
  return e;
};
const S = "http://www.w3.org/2000/svg";
export const s = (tag, attrs, ...kids) => { const e = document.createElementNS(S, tag); for (const k in attrs || {}) e.setAttribute(k, attrs[k]); e.append(...kids.flat()); return e; };
const ICONS = {home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z", live: "M4 13h4l2-7 4 12 2-5h4", search: "M11 18a7 7 0 100-14 7 7 0 000 14zM16 16l4 4", price: "M4 19V5M4 19h16M8 15l3-4 3 2 5-7", save: "M6 4h12v16l-6-4-6 4z", box: "M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8", deal: "M4 8h13l-3-3M20 16H7l3 3", money: "M3 7h18v10H3zM12 14.5a2.5 2.5 0 100-5 2.5 2.5 0 000 5z",
  ai: "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z", globe: "M12 21a9 9 0 100-18 9 9 0 000 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18", plug: "M9 3v5M15 3v5M6 8h12v3a6 6 0 01-12 0zM12 17v4", gear: "M12 15a3 3 0 100-6 3 3 0 000 6zM12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2 2M16.4 16.4l2 2M18.4 5.6l-2 2M7.6 16.4l-2 2", plus: "M12 5v14M5 12h14", more: "M5 12h.01M12 12h.01M19 12h.01"};
export const icon = n => s("svg", {class: "i", viewBox: "0 0 24 24", "aria-hidden": "true"}, s("path", {d: ICONS[n]}));
export const lei = v => v == null ? "—" : Math.round(v).toLocaleString("ro-RO") + " lei";
export const num = v => v == null ? "—" : Number(v).toLocaleString("ro-RO", {maximumFractionDigits: 1});
export const pct = v => v == null ? "—" : num(v) + "%";
export const plus = v => v == null ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + lei(Math.abs(v));
export const tone = v => v == null ? "" : v >= 0 ? "up" : "down";
export const n1 = (n, one, many) => `${num(n)} ${n === 1 ? one : (n % 100 >= 20 || n > 0 && n % 100 === 0 ? "de " : "") + many}`;
export const ago = t => { if (!t) return "niciodată"; const m = Math.max(0, Math.round((Date.now() / 1000 - t) / 60)); return m < 1 ? "acum" : m < 60 ? `acum ${n1(m, "minut", "minute")}` : m < 2880 ? `acum ${n1(Math.round(m / 60), "oră", "ore")}` : `acum ${n1(Math.round(m / 1440), "zi", "zile")}`; };
export const date = t => t ? new Date(t * 1000).toLocaleDateString("ro-RO", {day: "numeric", month: "short", year: "numeric"}) : "—";
export const days = d => d == null ? "—" : n1(Math.round(d), "zi", "zile");
let timer;
export const toast = t => { const e = document.getElementById("toast"); e.textContent = t; e.classList.add("on"); clearTimeout(timer); timer = setTimeout(() => e.classList.remove("on"), 3800); };
export async function api(path, body, method) {
  let r;
  try { r = await fetch("/api/" + path, {method: method || (body === undefined ? "GET" : "POST"), headers: {"X-Radar": "1", ...(body === undefined ? {} : {"Content-Type": "application/json"})}, body: body === undefined ? undefined : JSON.stringify(body)}); }
  catch { throw new Error("Nu ajung la server. Verifică internetul și încearcă din nou."); }
  const j = await r.json().catch(() => ({}));
  if (r.status === 401 && !["login", "setup", "password"].includes(path)) dispatchEvent(new Event("radar-out"));
  if (!r.ok) throw Object.assign(new Error(j.error || "Ceva nu a mers. Încearcă din nou."), {code: r.status});
  return j;
}
export const busy = (btn, fn) => async ev => { ev?.preventDefault?.(); const was = btn.textContent; btn.disabled = true; btn.textContent = "Lucrez…"; try { await fn(); } catch (e) { toast(e.message); } finally { btn.disabled = false; btn.textContent = was; } };
export const button = (text, fn, cls = "") => { const b = h("button.btn" + cls, {type: "button"}, text); b.addEventListener("click", busy(b, fn)); return b; };
export const sheet = (title, ...kids) => { const d = document.getElementById("sheet"); d.replaceChildren(h("h3", {}, title), ...kids.flat()); d.onclick = e => { if (e.target === d) d.close(); }; d.showModal(); return () => d.close(); };
export const empty = (text, ...act) => h("div.empty", {}, h("p", {}, text), ...act);
export const kpi = (name, value, sub, cls) => h("div.card.kpi", {}, h("span", {}, name), h("b" + (cls ? "." + cls : ""), {}, value), sub && h("i", {}, sub));
export const facts = rows => h("div.facts", {}, rows.filter(Boolean).map(([k, v, c]) => h("div", {}, h("span", {}, k), h("b" + (c ? "." + c : ""), {}, v))));
export const field = (label, input) => h("label", {}, label, input);
export const select = (opts, value, on) => { const e = h("select", on ? {onchange: () => on(e.value)} : {}, opts.map(([v, t]) => h("option", {value: v}, t))); e.value = value ?? opts[0]?.[0]; return e; };
export const table = (head, rows) => h("div.scroll", {}, h("table", {}, h("thead", {}, h("tr", {}, head.map(([t, n]) => h("th" + (n ? ".num" : ""), {scope: "col"}, t)))), h("tbody", {}, rows.map(r => h("tr", {}, r.map((c, i) => h("td" + (head[i][1] ? ".num" : ""), {}, c)))))));
export const more = (title, ...kids) => h("details", {}, h("summary", {}, title), ...kids);
export const list = (items, limit, draw) => { const box = h("div.list"); let n = limit; const show = () => { box.replaceChildren(...items.slice(0, n).map(draw)); if (items.length > n) box.append(h("button.btn", {type: "button", onclick: () => { n += limit; show(); }}, `Arată încă ${Math.min(limit, items.length - n)}`)); }; show(); return box; };

export function line(points, label, unit = lei) {          // points: [[text, valoare]]
  const W = Math.max(300, Math.min(640, innerWidth - 60)), H = 200, L = 62, B = 24, v = points.map(p => p[1]), lo = Math.min(...v), hi = Math.max(...v), pad = (hi - lo || hi * .1 || 1) * .12, a = lo - pad, z = hi + pad;
  const x = i => L + i * (W - L - 10) / Math.max(1, points.length - 1), y = k => 8 + (z - k) * (H - B - 8) / (z - a);
  const g = s("svg", {class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${label}: de la ${unit(v[0])} la ${unit(v.at(-1))}`});
  for (const k of [lo, (lo + hi) / 2, hi].filter((k, i, all) => all.indexOf(k) === i)) { g.append(s("line", {x1: L, x2: W - 10, y1: y(k), y2: y(k), stroke: "var(--line)"})); const t = s("text", {x: L - 6, y: y(k) + 4, "text-anchor": "end"}); t.textContent = num(Math.round(k)); g.append(t); }
  g.append(s("polyline", {points: points.map((p, i) => `${x(i)},${y(p[1])}`).join(" "), fill: "none", stroke: "var(--b)", "stroke-width": 2, "stroke-linejoin": "round"}));
  points.forEach((p, i) => { const c = s("circle", {cx: x(i), cy: y(p[1]), r: points.length > 40 ? 2.5 : 4, fill: "var(--b)", stroke: "var(--card)", "stroke-width": 1.5}), t = s("title"); t.textContent = `${p[0]}: ${unit(p[1])}`; c.append(t); g.append(c); });
  [0, points.length - 1].forEach((i, k) => { const t = s("text", {x: x(i), y: H - 6, "text-anchor": k ? "end" : "start"}); t.textContent = points[i][0]; if (!k || i) g.append(t); });
  return g;
}
export function bars(labels, sets, unit = num) {           // sets: [[nume, culoare, valori]], una peste alta
  const W = Math.max(300, Math.min(640, innerWidth - 60)), H = 190, L = 34, B = 24, tot = labels.map((_, i) => sets.reduce((a, x) => a + (x[2][i] || 0), 0)), top = Math.max(1, ...tot), w = (W - L - 6) / Math.max(1, labels.length);
  const g = s("svg", {class: "chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": sets.map(x => x[0]).join(", ")});
  for (const k of [0, top]) { const y = 8 + (1 - k / top) * (H - B - 8), t = s("text", {x: L - 6, y: y + 4, "text-anchor": "end"}); t.textContent = num(k); g.append(s("line", {x1: L, x2: W - 4, y1: y, y2: y, stroke: "var(--line)"}), t); }
  labels.forEach((l, i) => {
    let y = H - B; const c = s("g"), t = s("title"); t.textContent = `${l}: ` + sets.map(x => `${x[0]} ${unit(x[2][i] || 0)}`).join(", "); c.append(t);
    sets.forEach(x => { const k = (x[2][i] || 0) / top * (H - B - 8); if (k) { y -= k; c.append(s("rect", {x: L + i * w + w * .15, width: w * .7, y: y + 1, height: Math.max(1, k - 2), rx: 2, fill: x[1]})); } });
    g.append(c); if (i === 0 || i === labels.length - 1) { const q = s("text", {x: L + i * w + w / 2, y: H - 6, "text-anchor": i ? "end" : "start"}); q.textContent = l; if (!i || labels.length > 1) g.append(q); }
  });
  return h("div", {}, h("div.legend", {}, sets.map(x => h("span", {}, Object.assign(h("span"), {style: `display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;background:${x[1]}`}), x[0]))), g);
}
