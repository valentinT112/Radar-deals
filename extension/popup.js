import {settings, call} from "./api.js";
const main = document.getElementById("main");
const h = (tag, attrs, ...kids) => { const [n, ...c] = tag.split("."), e = document.createElement(n); if (c.length) e.className = c.join(" "); for (const [k, v] of Object.entries(attrs || {})) v == null || v === false || (k.startsWith("on") ? e.addEventListener(k.slice(2), v) : k === "value" ? e.value = v : e.setAttribute(k, v === true ? "" : v)); e.append(...kids.flat(5).filter(x => x != null && x !== false)); return e; };
const num = v => Number(v).toLocaleString("ro-RO", {maximumFractionDigits: 1}), lei = v => v == null ? "—" : Math.round(v).toLocaleString("ro-RO") + " lei", plus = v => v == null ? "—" : (v > 0 ? "+" : "") + lei(v);
const GRADE = {A: "Ofertă excelentă", B: "Ofertă bună", C: "De verificat", D: "Risc prea mare", REJECT: "Nu merită la prețul ăsta"};
const show = (...k) => main.replaceChildren(...k.flat(5).filter(Boolean));
const field = (t, e) => h("label", {}, t, e), fact = (k, v) => h("div", {}, h("span", {}, k), h("b", {}, v));

function form(x) {
  const t = h("input", {value: x.title, required: true, maxlength: 160}), p = h("input", {value: x.price ?? "", required: true, inputmode: "decimal"}), c = h("select", {}, h("option", {value: "RON"}, "lei"), h("option", {value: "EUR"}, "euro")), s = h("select", {}, [["folosit", "Folosit"], ["nou", "Nou, sigilat"], ["resigilat", "Resigilat"], ["defect", "Defect"]].map(([v, n]) => h("option", {value: v}, n))), d = h("textarea", {maxlength: 3000}), err = h("p.err", {role: "alert"}), b = h("button.main", {}, "Analizează");
  c.value = x.currency === "EUR" ? "EUR" : "RON"; s.value = x.state || "folosit"; d.value = x.description;
  const f = h("form", {}, !x.price || !x.currency || x.currency === "ALTA" ? h("p.note", {}, x.currency === "ALTA" ? "Prețul e în altă monedă. Scrie-l în lei." : !x.price ? "Nu am găsit prețul. Scrie-l tu." : "Nu scrie moneda. Verifică.") : null, field("Produsul", t), h("div.two", {}, field("Prețul", p), field("Moneda", c)), field("Starea", s), field("Descrierea care se trimite", d), err, b);
  f.addEventListener("submit", async e => { e.preventDefault(); b.disabled = true; b.textContent = "Analizez…"; err.textContent = "";
    try { result(await call("import/analyze", {title: t.value, price: p.value.replace(/[.\s](?=\d{3}\b)/g, "").replace(",", "."), currency: c.value, state: s.value, description: d.value, location: x.location, url: x.url}), x); } catch (y) { err.textContent = y.message; } finally { b.disabled = false; b.textContent = "Analizează"; } });
  show(f);
}
function result(r, x) {
  const done = r.verdict === "analizat", save = h("button.main", {}, "Salvează la Urmărite"), err = h("p.err", {role: "alert"});
  save.addEventListener("click", async () => { save.disabled = true; try { await call("deals", {title: r.title, url: r.url || x.url, asked: r.price, est_profit: r.profit ?? null, est_resale: r.prices?.revanzare ?? null, status: "saved"}); save.textContent = "Salvată"; } catch (y) { save.disabled = false; err.textContent = y.message; } });
  show(h("h1", {}, done ? GRADE[r.grade] : "Nu pot spune un preț"), h("p.mut", {}, r.title), done ? h("div.facts", {}, fact("Preț cerut", lei(r.price)), fact("Cerut de obicei", lei(r.prices.cerut)), fact("Câștig estimat", plus(r.profit)), fact("Randament", num(r.roi) + "%"), fact("Cumpără cu cel mult", lei(r.max_buy)), fact("Anunțuri la fel", num(r.n))) : h("p.note", {}, r.message),
    done && r.need.length ? h("b", {}, r.grade === "REJECT" ? "De ce nu" : r.grade === "B" ? "De ce nu e „excelentă”" : "De lămurit") : null, done && r.need.length ? h("ul", {}, r.need.slice(0, 4).map(y => h("li", {}, y))) : null, done ? h("p.mut", {}, "Estimat din prețuri cerute, nu din vânzări.") : null, err, h("div.acts", {}, save, h("button", {onclick: () => form(x)}, "Corectează")));
}
async function start() {
  const {url, key} = await settings();
  if (!url || !key) return show(h("h1", {}, "Leagă extensia"), h("p", {}, "Îi trebuie adresa Radar și o cheie, o singură dată."), h("button.main", {onclick: () => chrome.runtime.openOptionsPage()}, "Leagă acum"));
  const [tab] = await chrome.tabs.query({active: true, currentWindow: true});
  if (!/^https?:/.test(tab?.url || "")) return show(h("p", {}, "Deschide întâi un anunț, apoi apasă din nou."));
  try { const [{result: x}] = await chrome.scripting.executeScript({target: {tabId: tab.id}, files: ["read.js"]}); form(x); }
  catch { show(h("p", {}, "Browserul nu lasă extensiile pe pagina asta.")); }
}
start();
