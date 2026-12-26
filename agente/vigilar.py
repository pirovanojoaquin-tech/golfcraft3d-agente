"""Control de lo automático (lo corre el subagente `vigilador`; también sirve a mano). Solo lee, no cambia nada.

    python -m agente.vigilar

Imprime una línea por control ("BIEN" o "ATENCIÓN") y los datos de cada problema. Hace las cuentas acá para que el
modelo no tenga que leer el calendario ni los registros enteros (21/12/2026).
"""
import json
import subprocess
import urllib.request
from datetime import datetime, timedelta, timezone

from .calendario import RAIZ

WEB = "golfcraft3d/golfcraft3d.github.io"
REPO = "pirovanojoaquin-tech/golfcraft3d-agente"
ARG = timezone(timedelta(hours=-3))
DIAS_MINIMOS = 5
DIAS_QUEJAS = 8
MINUTOS_COLGADO = 60


def informe(titulo, problemas):
    print(f"{'ATENCIÓN' if problemas else 'BIEN'} · {titulo}")
    for p in problemas:
        print(f"  - {p}")


def workflows(ahora):
    r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/runs?per_page=60", "--jq",
                        ".workflow_runs[] | [.name, .id, .status, .conclusion, .created_at] | @json"],
                       capture_output=True, text=True)
    if r.returncode:
        print(f"SIN REVISAR · Workflows: {r.stderr.strip()[:200]}")
        return
    vistos, problemas = set(), []
    for nombre, id_, estado, fin, creado in map(json.loads, r.stdout.splitlines()):
        edad = ahora - datetime.fromisoformat(creado.replace("Z", "+00:00"))
        if estado != "completed" and edad > timedelta(minutes=MINUTOS_COLGADO):
            problemas.append(f"{nombre} ({id_}): {estado} hace {int(edad.total_seconds() // 60)} min")
        if estado == "completed" and fin != "cancelled" and nombre not in vistos:
            vistos.add(nombre)  # solo importa la última que terminó: una falla vieja ya resuelta no es problema
            if fin not in ("success", "skipped", "neutral"):
                problemas.append(f"{nombre} ({id_}): última corrida {fin}, {creado}")
    informe("Workflows", problemas)


def contenido(ahora):
    cal = json.loads((RAIZ / "contenido" / "calendario.json").read_text(encoding="utf-8"))
    margen = ahora - timedelta(hours=2)
    vencidas, futuros = [], set()
    for i in cal:
        cuando = datetime.fromisoformat(f"{i['fecha'][:10]}T{i.get('hora') or '23:59'}").replace(tzinfo=ARG)
        if i["estado"] == "publicado":
            continue
        if cuando < margen:
            vencidas.append(f"{i.get('id')}: {i['tipo']} de {i.get('producto')}, estado {i['estado']}")
        elif i["tipo"] != "STORY":
            futuros.add(i["fecha"][:10])
    informe("Publicaciones vencidas", vencidas)
    hoy = ahora.astimezone(ARG).date()
    huecos = [str(hoy + timedelta(days=n)) for n in range(1, DIAS_MINIMOS + 1)
              if str(hoy + timedelta(days=n)) not in futuros]
    informe(f"Post o reel en cada uno de los próximos {DIAS_MINIMOS} días", [f"sin nada: {d}" for d in huecos])


def novedades(ahora):
    limite, fallas = ahora.timestamp() - 86400, []
    ruta = RAIZ / "contenido" / "novedades.jsonl"
    for linea in ruta.read_text(encoding="utf-8").splitlines() if ruta.exists() else []:
        n = json.loads(linea)
        if n.get("tipo") == "falla" and n.get("ts", 0) >= limite:
            fallas.append(f"{n['fecha']}: {n['texto'].splitlines()[0][:160]}")
    informe("Fallas de las últimas 24 h", fallas)


def mercadolibre():
    ml = json.loads((RAIZ / "contenido" / "mercadolibre.json").read_text(encoding="utf-8"))["productos"]
    informe("Avisos de Mercado Libre", [f"{s} ({p.get('item_id')}): {p['status_ml']}" for s, p in ml.items()
            if p.get("estado") == "publicado" and p.get("status_ml") not in (None, "active")])


def quejas(ahora):
    """De qué se quejan o preguntan los clientes (lo arma agente/quejas.py los lunes, 26/12/2026)."""
    titulo = "Quejas y preguntas"
    ruta = RAIZ / "contenido" / "quejas.json"
    if not ruta.exists():
        print(f"SIN REVISAR · {titulo}: falta contenido/quejas.json (correr la acción quejas de Mercado Libre)")
        return
    q = json.loads(ruta.read_text(encoding="utf-8"))
    edad = (ahora.astimezone(ARG).date() - datetime.fromisoformat(q["fecha"]).date()).days
    viejo = edad > DIAS_QUEJAS
    if viejo:
        print(f"SIN REVISAR · {titulo}: el último informe es de hace {edad} días")
    sin_leer = [f"{c}: {e.removeprefix('sin revisar: ')}" for c, e in q["canales"].items() if e != "bien"]
    for s in sin_leer:
        print(f"SIN REVISAR · {titulo}: {s}")
    problemas = [f"{c['tema']} x{c['cantidad']} ({', '.join(f'{p} {n}' for p, n in c['productos'].items())}), "
                 f"última {c['ultima']}: {c['arreglo']}" for c in q["causas"]]
    if problemas or not (viejo or sin_leer):
        informe(titulo, problemas)


def web(ahora):
    """La web es donde caen los clientes de la publicidad: tiene que abrir y seguir actualizándose sola."""
    problemas = []
    try:
        with urllib.request.urlopen("https://golfcraft3d.github.io/", timeout=30) as r:
            html = r.read().decode("utf-8", "replace")
        if 'id="comprar"' not in html or "PRODUCTOS" not in html:
            problemas.append("abre, pero le faltan los productos o la sección Cómo comprar")
    except OSError as e:
        problemas.append(f"no abre: {e}")
    r = subprocess.run(["gh", "api", f"repos/{WEB}/actions/workflows", "--jq",
                        '.workflows[] | select(.name=="Tienda web") | [.id, .state] | @json'], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        print(f"SIN REVISAR · Actualización de la web: {r.stderr.strip()[:200]}")
    else:
        id_, estado = json.loads(r.stdout.splitlines()[0])
        u = subprocess.run(["gh", "api", f"repos/{WEB}/actions/workflows/{id_}/runs?status=success&per_page=1", "--jq",
                            ".workflow_runs[0].created_at // empty"], capture_output=True, text=True).stdout.strip()
        # GitHub apaga las tareas programadas de un repo sin commits por 60 días: hay que prenderla a mano en Actions
        if estado != "active":
            problemas.append(f"el workflow Tienda web está {estado}: el dueño lo prende en Actions > Tienda web > Enable workflow")
        elif not u or ahora - datetime.fromisoformat(u.replace("Z", "+00:00")) > timedelta(hours=26):
            problemas.append(f"la web no se actualiza desde {u or 'nunca'}")
    informe("Web", problemas)


def main():
    ahora = datetime.now(timezone.utc)
    print(f"Control del {ahora.astimezone(ARG):%Y-%m-%d %H:%M} (Argentina)")
    workflows(ahora)
    contenido(ahora)
    novedades(ahora)
    mercadolibre()
    quejas(ahora)
    web(ahora)


if __name__ == "__main__":
    main()
