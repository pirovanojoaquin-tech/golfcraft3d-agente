"""Control de lo automático (lo corre el subagente `vigilador`; también sirve a mano). Solo lee, no cambia nada.

    python -m agente.vigilar

Imprime una línea por control ("BIEN" o "ATENCIÓN") y los datos de cada problema. Hace las cuentas acá para que el
modelo no tenga que leer el calendario ni los registros enteros (21/12/2026).
"""
import json
import subprocess
from datetime import datetime, timedelta, timezone

from .calendario import RAIZ

REPO = "pirovanojoaquin-tech/golfcraft3d-agente"
ARG = timezone(timedelta(hours=-3))
DIAS_MINIMOS = 5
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


def main():
    ahora = datetime.now(timezone.utc)
    print(f"Control del {ahora.astimezone(ARG):%Y-%m-%d %H:%M} (Argentina)")
    workflows(ahora)
    contenido(ahora)
    novedades(ahora)
    mercadolibre()


if __name__ == "__main__":
    main()
