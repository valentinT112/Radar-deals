"""Dashboard HTML autonom, generat din baza de date și trimis privat pe Telegram (fără server, fără date publice)."""
from __future__ import annotations

import html
import json
import time

from .sources import REGISTRY, ICON, TEMPORARILY_UNAVAILABLE

CSS = """
:root{--bg:#0b0d10;--card:#13161b;--line:#222731;--txt:#e8eaed;--mut:#8b93a1;--acc:#7dd3a8;--warn:#f0b35a;--bad:#ef6b6b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 -apple-system,Segoe UI,Inter,Roboto,sans-serif}
.wrap{max-width:1100px;margin:auto;padding:20px}h1{font-size:20px;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--mut);font-size:12px;margin-bottom:18px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);margin:26px 0 10px;font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.k{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}.k b{display:block;font-size:22px;font-variant-numeric:tabular-nums}
.k span{color:var(--mut);font-size:12px}table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
td,th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;font-variant-numeric:tabular-nums}th{color:var(--mut);font-weight:500;font-size:12px}
tr:last-child td{border-bottom:0}a{color:var(--acc);text-decoration:none}.num{text-align:right}.mut{color:var(--mut)}
.pill{display:inline-block;padding:1px 8px;border-radius:99px;font-size:12px;background:#1c2129}.good{color:var(--acc)}.bad{color:var(--bad)}.warn{color:var(--warn)}
.bars{display:flex;align-items:flex-end;gap:3px;height:90px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px}
.bar{flex:1;background:#2a3140;border-radius:3px 3px 0 0;position:relative}.bar i{position:absolute;bottom:0;left:0;right:0;background:var(--acc);border-radius:3px 3px 0 0}
.scroll{overflow-x:auto}@media(max-width:600px){.wrap{padding:12px}td,th{padding:6px}.hide{display:none}}
"""


def _f(n, suf=""):
    if n is None:
        return "—"
    return f"{n:,.0f}".replace(",", ".") + suf


def render(db, health_state: dict, *, demo=False, now=None) -> str:
    now = now or time.time()
    s = db.stats(30)
    e = html.escape
    kp = [("Anunțuri procesate (30 z)", _f(s["listings"])), ("Anunțuri noi", _f(s["listings_noi"])),
          ("Oportunități trimise", _f(s["alerte"])), ("ROI mediu", _f(s["roi_mediu"], "%")),
          ("Profit potențial estimat", _f(s["profit_potential"], " lei")), ("Profit realizat", _f(s["profit_realizat"], " lei")),
          ("Precizie (👍 / 👍+👎)", _f(s["precizie"], "%")), ("Cumpărate / vândute", f"{s['cumparate']} / {s['vandute']}")]
    out = [f"<!doctype html><html lang=ro><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
           f"<title>Radar Deals</title><style>{CSS}</style><div class=wrap>",
           f"<h1>Radar Deals {'<span class=\"pill warn\">DATE DEMO</span>' if demo else ''}</h1>",
           f"<div class=sub>Generat {time.strftime('%d.%m.%Y %H:%M', time.gmtime(now + 7200))} · date reale din istoricul botului · ultimele 30 de zile</div>",
           "<div class=kpis>" + "".join(f"<div class=k><b>{v}</b><span>{k}</span></div>" for k, v in kp) + "</div>"]
    days = db.daily(30)
    if days:
        mx = max(d["analize"] for d in days) or 1
        out.append("<h2>Activitate zilnică (analize / alerte)</h2><div class=bars>" + "".join(
            f"<div class=bar style='height:{d['analize'] / mx * 100:.0f}%' title='{d['d']}: {d['analize']} analize, {d['alerte'] or 0} alerte'>"
            f"<i style='height:{(d['alerte'] or 0) / max(1, d['analize']) * 100:.0f}%'></i></div>" for d in days) + "</div>")
    out.append("<h2>Surse</h2><div class=scroll><table><tr><th>Sursă</th><th>Statut</th><th class=hide>Acces</th><th class=num>Anunțuri</th><th>Ultima OK</th></tr>")
    for src in REGISTRY.values():
        g = health_state.get(src.id, {})
        st = TEMPORARILY_UNAVAILABLE if g.get("open_until", 0) > now else src.status
        ago = f"acum {int((now - g['last_ok']) // 60)} min" if g.get("last_ok") else "—"
        out.append(f"<tr><td>{e(src.name)}</td><td>{ICON.get(st, '')} {st}</td><td class='hide mut'>{e(src.access)}</td>"
                   f"<td class=num>{_f(g.get('items'))}</td><td>{ago}{' · <span class=bad>' + str(g['consec']) + ' erori</span>' if g.get('consec') else ''}</td></tr>")
    out.append("</table></div>")
    cats = db.top_categories()
    if cats:
        out.append("<h2>Cele mai bune categorii</h2><table><tr><th>Căutare/categorie</th><th class=num>Alerte</th><th class=num>ROI mediu</th><th class=num>Profit estimat</th></tr>"
                   + "".join(f"<tr><td>{e(c['category'] or '—')}</td><td class=num>{c['alerte']}</td><td class=num>{_f(c['roi'], '%')}</td>"
                             f"<td class=num>{_f(c['profit'], ' lei')}</td></tr>" for c in cats) + "</table>")
    rec = db.recent_alerts(40)
    fbmap = {"good": "<span class=good>👍</span>", "false": "<span class=bad>👎</span>", "save": "⭐", "bought": "🛒", "ignore": "🙈"}
    out.append("<h2>Oportunități recente</h2>")
    if rec:
        out.append("<div class=scroll><table><tr><th>Produs</th><th class=num>Preț</th><th class='num hide'>Revânzare</th><th class=num>Profit</th>"
                   "<th class=num>ROI</th><th class=num>Scor</th><th class=hide>Încr.</th><th></th></tr>" + "".join(
                       f"<tr><td><a href='{e(r['url'] or '#')}'>{e((r['title'] or '')[:70])}</a><div class=mut>{e(r['search'] or '')}"
                       f" · {time.strftime('%d.%m %H:%M', time.gmtime(r['ts'] + 7200))}</div></td><td class=num>{_f(r['price'])}</td>"
                       f"<td class='num hide'>{_f(r['conservative'])}</td><td class=num>{_f(r['profit_net'])}</td><td class=num>{_f(r['roi'], '%')}</td>"
                       f"<td class=num><b>{r['score'] or '—'}</b></td><td class=hide>{round((r['confidence'] or 0) * 100)}% · {r['n_comparables']}</td>"
                       f"<td>{fbmap.get(r['fb'], '')}</td></tr>" for r in rec) + "</table></div>")
    else:
        out.append("<p class=mut>Încă nu sunt oportunități înregistrate în noul istoric.</p>")
    perf = db.source_performance(30)
    if perf:
        out.append("<h2>Performanța pe surse (30 z)</h2><table><tr><th>Sursă</th><th class=num>Analize</th><th class=num>Alerte</th>"
                   "<th class=num>👍</th><th class=num>👎</th><th class=num>Profit estimat</th></tr>" + "".join(
                       f"<tr><td>{e(p['source'] or '—')}</td><td class=num>{_f(p['analize'])}</td><td class=num>{_f(p['alerte'])}</td>"
                       f"<td class=num>{_f(p['bune'])}</td><td class=num>{_f(p['false_'])}</td><td class=num>{_f(p['profit'], ' lei')}</td></tr>"
                       for p in perf) + "</table>")
    ch = db.channel_stats(1)
    out.append("<h2>Canal public (24 h)</h2>" + ("<table><tr><th>Tip</th><th class=num>Publicate</th><th class=num>Eșuate</th></tr>" + "".join(
        f"<tr><td>{e(c['kind'])}</td><td class=num>{_f(c['ok'])}</td><td class='num{' bad' if c['erori'] else ''}'>{_f(c['erori'])}</td></tr>"
        for c in ch) + "</table>" if ch else "<p class=mut>Nicio postare în ultimele 24 de ore.</p>"))
    reasons = db.rejection_reasons(1)
    out.append("<h2>Respinse în ultimele 24 h, după motiv</h2>")
    if reasons:
        tot = sum(n for _, n in reasons) or 1
        out.append("<table><tr><th>Motiv</th><th class=num>Anunțuri</th></tr>" + "".join(
            f"<tr><td>{e(r)}</td><td class=num>{_f(n)} <span class=mut>({n * 100 // tot}%)</span></td></tr>" for r, n in reasons) + "</table>")
        rej = db.recent_rejections(20)
        out.append("<div class=scroll><table><tr><th>Anunț respins</th><th class=num>Preț</th><th>Motiv</th></tr>" + "".join(
            f"<tr><td><a href='{e(r['url'] or '#')}'>{e((r['title'] or '')[:60])}</a><div class=mut>{e(r['search'] or '')}</div></td>"
            f"<td class=num>{_f(r['price'])}</td><td class=mut>{e('; '.join(json.loads(r['reasons'] or '[]'))[:120])}</td></tr>"
            for r in rej) + "</table></div>")
    else:
        out.append("<p class=mut>Niciun anunț respins în ultimele 24 de ore.</p>")
    out.append("<h2>Performanța recomandărilor</h2><table>"
               f"<tr><td>Rata de fals pozitive</td><td class=num>{_f(s['fals_pozitive'], '%')}</td></tr>"
               f"<tr><td>Feedback total</td><td class=num>{sum(s['feedback'].values())}</td></tr>"
               f"<tr><td>Salvate</td><td class=num>{s['salvate']}</td></tr>"
               f"<tr><td>Profit estimat vs. realizat (vândute)</td><td class=num>{_f(s['profit_estimat_vandute'], ' lei')} → {_f(s['profit_realizat'], ' lei')}</td></tr>"
               f"<tr><td>Zile medii până la vânzare</td><td class=num>{s['zile_vanzare'] or '—'}</td></tr></table>")
    out.append("<div class=sub style='margin-top:20px'>Estimările se bazează pe prețuri cerute în anunțuri active, nu pe vânzări încheiate. "
               "Profitul realizat vine doar din ce ai notat cu /cumparat și /vandut.</div></div>")
    return "".join(out)
