// Cheia stă doar în acest browser (storage.local), nu în contul Google.
export const settings = () => chrome.storage.local.get(["url", "key"]);
export const safe = url => { let u; try { u = new URL(url); } catch { return null; } return u.protocol === "https:" || u.protocol === "http:" && ["localhost", "127.0.0.1"].includes(u.hostname) ? u.origin : null; };
export async function call(path, body, at) {
  const {url, key} = at || await settings(); let r;
  try { r = await fetch(url + "/api/" + path, {method: "POST", headers: {"Content-Type": "application/json", "X-Radar": "1", Authorization: "Bearer " + key}, body: JSON.stringify(body), credentials: "omit", redirect: "error"}); }
  catch { throw new Error("Nu ajung la Radar. Verifică dacă serverul merge."); }
  const j = await r.json().catch(() => ({}));
  if (r.status === 401) throw new Error("Cheia nu mai e bună. Fă una nouă în Setări și leag-o din nou.");
  if (!r.ok) throw new Error(j.error || "Ceva nu a mers. Încearcă din nou.");
  return j;
}
