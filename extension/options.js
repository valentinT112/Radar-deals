import {settings, safe, call} from "./api.js";
const $ = id => document.getElementById(id), now = await settings();
$("url").value = now.url || "";
$("f").addEventListener("submit", async e => {
  e.preventDefault(); $("err").className = "err"; $("err").textContent = "";
  const url = safe($("url").value.trim()), key = $("key").value.trim();
  if (!url) return void ($("err").textContent = "Adresa trebuie să înceapă cu https://");
  if (!/^rd_[\w-]{20,}$/.test(key)) return void ($("err").textContent = "Cheia începe cu rd_ și se copiază întreagă din Setări.");
  const origins = [new URL(url).protocol + "//" + new URL(url).hostname + "/*"];     // acces doar la serverul tău
  if (!await chrome.permissions.request({origins})) return void ($("err").textContent = "Fără acces la adresa asta extensia nu poate trimite anunțul.");
  try { await call("import/parse", {text: "Probă 100 lei"}, {url, key}); } catch (x) { return void ($("err").textContent = x.message); }
  const old = (await chrome.permissions.getAll()).origins.filter(o => !origins.includes(o)); if (old.length) await chrome.permissions.remove({origins: old});
  await chrome.storage.local.set({url, key}); $("key").value = ""; $("err").className = "ok"; $("err").textContent = "Legată. Deschide un anunț și apasă pe extensie.";
});
