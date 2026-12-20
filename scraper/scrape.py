#!/usr/bin/env python3
"""Recoge la programación de teatros de Valencia desde sus webs oficiales y la guarda en data.json.

Uso:  python scraper/scrape.py
Si no consigue ningún espectáculo, termina con error y NO sobrescribe data.json.
"""
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

DAYS = 45          # días que se publican, empezando por hoy
PAUSE = 1.5        # segundos de espera entre peticiones
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data.json"
DEBUG = ROOT / "debug"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; teatros-personal/1.0)",
           "Accept-Language": "es-ES,es;q=0.9"}

IVC = "https://ivc.gva.es/val/escena-val/programacio-escena/"

# fuente: "ibermedia" (Olympia y Talía) o "ivc" (Rialto y Principal). Sin fuente = pendiente de añadir.
VENUES = [
    {"id": "artea",    "n": "Artea Espai"},
    {"id": "talia",    "n": "Teatre Talia",       "z": "Valencia, c/ Caballeros", "web": "https://www.teatretalia.es/programacion",
     "fuente": "ibermedia"},
    {"id": "olympia",  "n": "Teatro Olympia",     "z": "Valencia, c/ San Vicente Mártir", "web": "https://www.teatro-olympia.com/programacion",
     "fuente": "ibermedia"},
    {"id": "arts",     "n": "Les Arts"},
    {"id": "micalet",  "n": "Teatre El Micalet"},
    {"id": "principal", "n": "Teatro Principal",  "z": "Valencia (programación en el Teatre Martín i Soler)",
     "web": IVC + "teatre-principal-de-valencia-escena", "fuente": "ivc"},
    {"id": "rialto",   "n": "Teatro Rialto",      "z": "Valencia, plaza del Ayuntamiento",
     "web": IVC + "teatre-rialto-de-valencia-escena", "fuente": "ivc"},
    {"id": "rambleta", "n": "La Rambleta"},
    {"id": "russafa",  "n": "Sala Russafa"},
    {"id": "carme",    "n": "Sala Carme Teatre"},
    {"id": "off",      "n": "La Off Artes Escénicas"},
    {"id": "flumen",   "n": "Teatro Flumen"},
    {"id": "carolina", "n": "Teatro Carolina"},
    {"id": "escalante", "n": "Teatro Escalante"},
]

MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
         "gener": 1, "febrer": 2, "març": 3, "marc": 3, "maig": 5, "juny": 6, "juliol": 7, "agost": 8,
         "setembre": 9, "novembre": 11, "desembre": 12}
MESES_ALT = "|".join(sorted(MESES, key=len, reverse=True))
# 0 = domingo ... 6 = sábado (como en JavaScript)
DIAS = {"domingo": 0, "diumenge": 0, "lunes": 1, "dilluns": 1, "martes": 2, "dimarts": 2,
        "miércoles": 3, "miercoles": 3, "dimecres": 3, "jueves": 4, "dijous": 4,
        "viernes": 5, "divendres": 5, "sábado": 6, "sabado": 6, "dissabte": 6}
DIAS_ALT = "|".join(sorted(DIAS, key=len, reverse=True))


def log(*a):
    print(*a, flush=True)


def get(sess, url):
    time.sleep(PAUSE)
    try:
        return sess.get(url, timeout=30)
    except requests.RequestException as e:
        log("   error de red:", e)
        return None


def fecha(d, m, y):
    try:
        return dt.date(int(y), MESES[m.lower()], int(d))
    except (KeyError, ValueError):
        return None


def get_retry(sess, url, intentos=3):
    """Pide una página y reintenta si no responde bien (algunas webs fallan a ratos)."""
    r = None
    for i in range(intentos):
        r = get(sess, url)
        if r is not None and r.ok and len(r.text) > 2000:
            return r
        log(f"   intento {i + 1}: " + ("sin respuesta" if r is None else f"código {r.status_code}, {len(r.text)} caracteres"))
        time.sleep(5 * (i + 1))
    return r


# ---------- Plataforma de Olympia y Talía ----------
RE_FECHA_ES = re.compile(rf"(\d{{1,2}})\s+(?:de\s+)?({MESES_ALT})(?:\s+(?:de\s+)?(\d{{4}}))?", re.I)
RE_TODOS = re.compile(rf"todos\s+los\s+({DIAS_ALT})", re.I)


def fechas_es(txt, hoy):
    """Devuelve la lista de fechas que aparecen en un texto como '10 diciembre 2026 - 10 enero 2027'."""
    cruda = [(m.group(1), m.group(2), m.group(3)) for m in RE_FECHA_ES.finditer(txt)]
    res = []
    for i, (d, m, y) in enumerate(cruda):
        if not y:   # sin año: el del siguiente, o el actual
            y = next((c[2] for c in cruda[i + 1:] if c[2]), str(hoy.year))
        f = fecha(d, m, y)
        if f:
            res.append(f)
    if len(res) == 2 and res[0] > res[1]:
        res[0] = res[0].replace(year=res[0].year - 1)
    return res


def parse_ibermedia(html, hoy):
    soup = BeautifulSoup(html, "html.parser")
    eventos, h3 = [], None
    for el in soup.find_all(["h3", "h6"]):
        txt = el.get_text(" ", strip=True)
        if el.name == "h3":
            h3 = el
            continue
        if h3 is None:
            continue
        titulo = h3.get_text(" ", strip=True)
        fs = fechas_es(txt, hoy)
        todos = RE_TODOS.search(txt)
        if not fs and not todos:
            continue
        ev = {"t": titulo}
        if fs:
            ev["s"], ev["e"] = fs[0].isoformat(), fs[-1].isoformat()
        else:
            ev["s"] = hoy.date().isoformat()
            ev["e"] = (hoy.date() + dt.timedelta(days=DAYS)).isoformat()
            ev["w"] = [DIAS[todos.group(1).lower()]]
        comprar = h3.find_next("a", string=re.compile("COMPRAR", re.I))
        if comprar and comprar.find_previous("h3") is h3 and comprar.get("href"):
            ev["u"] = comprar["href"]
        eventos.append(ev)
        h3 = None
    return eventos


# ---------- IVC (Teatro Rialto y Teatro Principal) ----------
RE_RANGO = re.compile(rf"del\s+(\d{{1,2}})(?:\s+({MESES_ALT}))?\s+(?:fins\s+al|al)\s+(\d{{1,2}})\s+({MESES_ALT})\s+de\s+(\d{{4}})", re.I)
RE_UNO = re.compile(rf"(\d{{1,2}})\s+({MESES_ALT})\s+de\s+(\d{{4}})", re.I)
RE_GRUPO_DIAS = re.compile(rf"((?:{DIAS_ALT})(?:\s*(?:a|al|i|y|,|-)\s*(?:{DIAS_ALT}))*)\s*:\s*((?:\d{{1,2}}:\d{{2}}\s*h?\.?\s*(?:i|y|,|e|/)?\s*)+)", re.I)


def dias_de_grupo(texto):
    nombres = [m.group(0).lower() for m in re.finditer(DIAS_ALT, texto, re.I)]
    if re.search(rf"(?:{DIAS_ALT})\s+(?:a|al)\s+(?:{DIAS_ALT})", texto, re.I) and len(nombres) == 2:
        a, b = DIAS[nombres[0]], DIAS[nombres[1]]
        res, d = [a], a
        while d != b:
            d = (d + 1) % 7
            res.append(d)
        return res
    return [DIAS[n] for n in nombres]


def parse_ivc_evento(html):
    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    titulo = h1.get_text(" ", strip=True) if h1 else None
    cab = next((h.get_text(" ", strip=True) for h in soup.find_all("h3")
                if "·" in h.get_text() and re.search(r"\d{4}", h.get_text())), None)
    if not titulo or not cab:
        return None
    m = RE_RANGO.search(cab)
    if m:
        mes_fin = m.group(4)
        f_fin = fecha(m.group(3), mes_fin, m.group(5))
        f_ini = fecha(m.group(1), m.group(2) or mes_fin, m.group(5))
        if f_ini and f_fin and f_ini > f_fin:   # 'del 30 fins al 2 novembre'
            f_ini = f_ini.replace(month=f_ini.month - 1) if f_ini.month > 1 else f_ini.replace(year=f_ini.year - 1, month=12)
    else:
        u = RE_UNO.search(cab)
        if not u:
            return None
        f_ini = f_fin = fecha(u.group(1), u.group(2), u.group(3))
    if not f_ini or not f_fin:
        return None
    ev = {"t": titulo.capitalize() if titulo.isupper() else titulo, "s": f_ini.isoformat(), "e": f_fin.isoformat()}
    texto = re.sub(r"\s+", " ", soup.get_text(" "))
    hm = re.search(r"Horar(?:is|ios)\s*:\s*(.*?)(?:Notes?\s*:|Notas?\s*:|Comprar|Comprar entradas|$)", texto, re.I)
    if hm:
        horas = {}
        for g in RE_GRUPO_DIAS.finditer(hm.group(1)):
            tiempos = [f"{int(h):02d}:{mi}" for h, mi in re.findall(r"(\d{1,2}):(\d{2})", g.group(2))]
            for d in dias_de_grupo(g.group(1)):
                horas.setdefault(str(d), tiempos)
        if horas:
            ev["h"] = horas
    compra = soup.find("a", string=re.compile("^(Comprar|Comprar entradas)$", re.I))
    if compra and compra.get("href"):
        ev["u"] = compra["href"]
    return ev


def scrape_ivc(sess, venue, hoy):
    r = get(sess, venue["web"])
    if r is None or not r.ok:
        return [], ""
    soup = BeautifulSoup(r.text, "html.parser")
    base = venue["web"].rstrip("/") + "/"
    enlaces = []
    for a in soup.find_all("a", href=True):
        url = urljoin(venue["web"], a["href"]).split("#")[0]
        if url.startswith(base) and url.rstrip("/") != base.rstrip("/") and url not in enlaces:
            enlaces.append(url)
    eventos = []
    for url in enlaces[:60]:
        rr = get(sess, url)
        if rr is None or not rr.ok:
            continue
        ev = parse_ivc_evento(rr.text)
        if ev:
            ev.setdefault("u", url)
            eventos.append(ev)
    return eventos, r.text


def main():
    sess = requests.Session()
    sess.headers.update(HEADERS)
    hoy = dt.datetime.now(ZoneInfo("Europe/Madrid"))
    desde, hasta = hoy.date(), hoy.date() + dt.timedelta(days=DAYS)
    dias = [(desde + dt.timedelta(i)).isoformat() for i in range(DAYS)]
    eventos, informe, total = [], [], 0
    previos = []
    try:
        previos = json.loads(OUT.read_text(encoding="utf-8")).get("events", [])
    except (OSError, ValueError):
        pass
    for v in VENUES:
        if not v.get("fuente"):
            informe.append({"id": v["id"], "n": 0, "pendiente": True})
            continue
        log(f"- {v['id']} ({v['fuente']})")
        crudo, evs = "", []
        if v["fuente"] == "ibermedia":
            r = get_retry(sess, v["web"])
            if r is None:
                crudo = "sin respuesta"
            else:
                crudo = f"código {r.status_code}\n" + r.text
                if r.ok:
                    evs = parse_ibermedia(r.text, hoy)
        elif v["fuente"] == "ivc":
            evs, crudo = scrape_ivc(sess, v, hoy)
        evs = [e for e in evs if dt.date.fromisoformat(e["e"]) >= desde and dt.date.fromisoformat(e["s"]) <= hasta]
        for e in evs:
            e["v"] = v["id"]
        log(f"   {len(evs)} espectáculos")
        reutil = False
        if not evs:
            if crudo:
                DEBUG.mkdir(exist_ok=True)
                (DEBUG / f"{v['id']}.txt").write_text(crudo[:200000], encoding="utf-8")
            viejos = [e for e in previos if e.get("v") == v["id"]
                      and dt.date.fromisoformat(e["e"]) >= desde and dt.date.fromisoformat(e["s"]) <= hasta]
            if viejos:
                log(f"   no se ha podido leer: se reutilizan {len(viejos)} de la última lectura correcta")
                evs, reutil = viejos, True
        eventos += evs
        item = {"id": v["id"], "n": len(evs)}
        if reutil:
            item["reutilizado"] = True
        informe.append(item)
        total += len(evs)
    if total == 0:
        log("ERROR: no se ha conseguido ningún espectáculo. data.json no se modifica.")
        sys.exit(1)
    salida = {"generated": hoy.isoformat(timespec="minutes"), "days": dias, "venues": informe, "events": eventos}
    OUT.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"Listo: {total} espectáculos guardados en {OUT.name}")


if __name__ == "__main__":
    main()
