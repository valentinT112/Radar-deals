import {h, icon, api, toast, ago, busy, field} from "./ui.js";
import {views, state} from "./views.js";
const NAV = [["overview", "Acasă", "home"], ["live", "Oferte", "live"], ["search", "Caută produs", "search"], ["import", "Import", "plus"], ["prices", "Prețuri", "price"], ["watch", "Urmărite", "save"], ["portfolio", "Portofoliu", "box"], ["resale", "Tranzacții", "deal"], ["money", "Profit și pierdere", "money"], ["insights", "Idei", "ai"], ["research", "Cercetare", "globe"], ["sources", "Surse", "plug"], ["settings", "Setări", "gear"]];
const FOOT = ["overview", "live", "import", "resale"], app = document.getElementById("app");
let main, fresh, turn = 0;

const here = () => { const [k, q] = location.hash.slice(1).split("?"); return [views[k] ? k : "overview", new URLSearchParams(q || "")]; };
const link = ([k, name, i], short) => h("a", {href: "#" + k, "data-k": k}, icon(i), short || name);

function frame() {
  fresh = h("span.fresh");
  main = h("main", {tabindex: "-1"});
  app.replaceChildren(h("div.shell", {}, h("nav.side", {"aria-label": "Secțiuni"}, h("b", {}, "Radar Deals"), NAV.map(n => link(n))), h("header.top", {}, h("b", {}, "Radar Deals"), fresh), main,
    h("nav.foot", {"aria-label": "Secțiuni principale"}, NAV.filter(n => FOOT.includes(n[0])).map(n => link(n)), h("a", {href: "#more", "data-k": "more"}, icon("more"), "Toate"))));
}
views.more = async () => [h("h2", {}, "Toate secțiunile"), h("div.card.more", {}, NAV.map(n => link(n)))];

async function show() {
  const [k, q] = here(), mine = ++turn;
  document.querySelectorAll("nav a").forEach(a => a.dataset.k === k ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  main.replaceChildren(h("p.boot", {}, "Se încarcă…"));
  let out;
  try { out = await views[k](q, show); } catch (e) { if (e.code === 401) return; out = [h("div.empty", {}, h("p", {}, e.message), h("button.btn", {type: "button", onclick: show}, "Încearcă din nou"))]; }
  if (mine !== turn) return;
  main.replaceChildren(...[out].flat(3).filter(Boolean));
  scrollTo(0, 0);
}
async function pulse() {
  try {
    const x = state.status = await api("status"), t = x.bot_last;
    fresh.textContent = x.error ? "Date vechi: " + x.error : t ? "Botul a scanat " + ago(t) : "Aștept memoria botului";
    fresh.classList.toggle("old", !!x.error || !!t && Date.now() / 1000 - t > 5400);
    if (x.loaded !== state.loaded) { if (state.loaded && ["overview", "live"].includes(here()[0])) toast("Au venit date noi"); state.loaded = x.loaded; state.data = null; }
  } catch { /* rămâne textul dinainte */ }
}
function door(setup) {
  const pass = h("input", {type: "password", autocomplete: setup ? "new-password" : "current-password", required: true, minlength: setup ? 10 : 1}), code = h("input", {autocomplete: "off", autocapitalize: "off", required: true}), err = h("p.err", {role: "alert"}), btn = h("button.btn.main", {type: "submit"}, setup ? "Pune parola" : "Intră");
  const form = h("form.form", {}, setup && field("Codul afișat de server la pornire", code), field(setup ? "Parolă nouă, cel puțin 10 caractere" : "Parola", pass), err, btn);
  form.addEventListener("submit", busy(btn, async () => { err.textContent = ""; try { await api(setup ? "setup" : "login", setup ? {code: code.value, password: pass.value} : {password: pass.value}); start(); } catch (e) { err.textContent = e.message; } }));
  app.replaceChildren(h("div.login", {}, h("h1", {}, "Radar Deals"), h("p.lead", {}, setup ? "Prima pornire. Alege parola cu care vei intra." : "Intră ca să vezi ofertele și tranzacțiile tale."), form));
}
let clock;
async function start() {
  clearInterval(clock);
  let me;
  try { me = await api("me"); } catch (e) { app.replaceChildren(h("div.login", {}, h("h1", {}, "Radar Deals"), h("p.lead", {}, e.message), h("button.btn", {type: "button", onclick: start}, "Încearcă din nou"))); return; }
  if (!me.in) return door(me.setup);
  const p = new URLSearchParams(location.search);                       // trimis din alt telefon: „Partajează → Radar”
  if (p.has("x") || p.has("u") || p.has("t")) { state.shared = [p.get("t"), p.get("x"), p.get("u")].filter(Boolean).join("\n"); history.replaceState(null, "", "/#import"); }
  frame(); await pulse(); clock = setInterval(pulse, 60000); show();
}
addEventListener("hashchange", () => main && show());
addEventListener("radar-out", () => { clearInterval(clock); document.getElementById("sheet").close(); state.data = null; door(false); });
const theme = (() => { try { return localStorage.getItem("tema"); } catch { return null; } })();
if (theme) document.documentElement.dataset.theme = theme;
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
start();
