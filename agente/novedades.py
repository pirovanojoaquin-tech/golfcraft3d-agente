"""Novedades del agente: todo lo que cambia se anota acá y le llega al dueño por Telegram.

Pedido del dueño (17/12/2026): Telegram es el canal de noticias del negocio.
- **Aviso inmediato** solo para ventas, preguntas y fallas (`urgente=True`: sale en el momento).
- **Resumen diario a las 20:30** con todo lo demás, agrupado por tema: precios, promociones, web,
  productos nuevos publicados (Instagram, Mercado Libre, web), reportes.

Uso desde el código:
    from agente import novedades
    novedades.anotar("precios", "Filamento: $40.000 → $42.000 el kg (mediana ML). 31 precios actualizados.")
    novedades.anotar("venta", "Venta en ML: Arco de putting x5", urgente=True)   # sale ya por Telegram

Uso por consola (lo corre el workflow novedades.yml):
    python -m agente.novedades anotar <tipo> "<texto>" [--urgente]
    python -m agente.novedades resumen [--forzar]     # manda el resumen del día (una vez por día)
    python -m agente.novedades pendiente               # imprime "si" si falta mandar el resumen de hoy
    python -m agente.novedades ver                     # muestra lo que va a salir en el próximo resumen

Archivos:
- `contenido/novedades.jsonl`: una novedad por línea (JSON). Es .jsonl a propósito: con `merge=union`
  (.gitattributes) varios workflows pueden anotar a la vez sin chocar al hacer `git pull --rebase`.
- `contenido/novedades-estado.json`: hasta cuándo ya se mandó (lo escribe solo el resumen).

El repo es público: **nunca** anotes datos de compradores (nombres, direcciones, mensajes, montos de una
venta puntual). Solo el producto y la cantidad.
"""
import argparse
import json
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "novedades.jsonl"
ESTADO = RAIZ / "contenido" / "novedades-estado.json"
ARG = timezone(timedelta(hours=-3))
HORA_RESUMEN = (20, 30)
DIAS_GUARDADOS = 30

# tipo -> (título del grupo en el resumen, emoji). El orden es el del resumen.
TIPOS = {
    "venta": ("Ventas", "🛒"),
    "pregunta": ("Preguntas", "❓"),
    "falla": ("Fallas", "⚠️"),
    "producto": ("Productos nuevos publicados", "🆕"),
    "precios": ("Precios", "💲"),
    "promo": ("Promociones", "🏷️"),
    "web": ("Web", "🌐"),
    "ml": ("Mercado Libre", "🟡"),
    "instagram": ("Instagram", "📸"),
    "aprendizaje": ("Lo que aprendí (y qué cambio)", "🧠"),
    "reporte": ("Reportes", "📊"),
    "otro": ("Otros", "•"),
}
URGENTES = {"venta", "pregunta", "falla"}


def anotar(tipo, texto, urgente=None, datos=None, ya_avisado=False):
    """Anota una novedad. Las urgentes (ventas, preguntas, fallas) salen ya por Telegram.

    ya_avisado=True: el que llama ya mandó su propio aviso (ej: la venta con el detalle); solo se anota.
    Nunca frena al que la llama: si Telegram falla, la novedad queda anotada igual para el resumen."""
    tipo = tipo if tipo in TIPOS else "otro"
    if urgente is None:
        urgente = tipo in URGENTES
    nov = {"id": uuid.uuid4().hex[:10], "ts": int(time.time()),
           "fecha": datetime.now(ARG).strftime("%Y-%m-%d %H:%M"), "tipo": tipo, "texto": texto.strip()}
    if datos:
        nov["datos"] = datos
    if ya_avisado:
        nov["enviado"] = True
    elif urgente:
        try:
            from . import telegram
            telegram.enviar(f"{TIPOS[tipo][1]} {texto.strip()}")
            nov["enviado"] = True
        except (Exception, SystemExit) as e:  # sin token o sin conexión: va en el resumen
            print(f"Novedad urgente no enviada ({type(e).__name__}); va en el resumen")
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    with ARCHIVO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(nov, ensure_ascii=False) + "\n")
    print(f"Novedad [{tipo}]: {texto.strip()[:120]}")
    return nov


def cargar():
    if not ARCHIVO.exists():
        return []
    salida, vistos = [], set()
    for linea in ARCHIVO.read_text(encoding="utf-8").splitlines():
        try:
            n = json.loads(linea)
        except ValueError:
            continue  # una línea rota (ej: un merge raro) no frena el resumen
        if n.get("id") in vistos:
            continue
        vistos.add(n.get("id"))
        salida.append(n)
    return sorted(salida, key=lambda n: n.get("ts", 0))


def estado():
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"enviado_hasta": 0, "ultimo_resumen": None}


def pendiente(ahora=None):
    """True si ya pasó la hora del resumen y todavía no salió el de hoy."""
    ahora = ahora or datetime.now(ARG)
    hoy = ahora.strftime("%Y-%m-%d")
    return (ahora.hour, ahora.minute) >= HORA_RESUMEN and estado().get("ultimo_resumen") != hoy


def armar(novs, fecha):
    grupos = {}
    for n in novs:
        grupos.setdefault(n["tipo"], []).append(n)
    lineas = [f"🦫 <b>GolfCraft3D · resumen del {fecha}</b>"]
    for tipo, (titulo, emoji) in TIPOS.items():
        if tipo not in grupos:
            continue
        lista = grupos[tipo]
        lineas.append(f"\n{emoji} <b>{titulo}</b>" + (f" ({len(lista)})" if len(lista) > 2 else ""))
        for n in lista[:8]:
            lineas.append(f"• {n['texto']}" + (" <i>(avisado)</i>" if n.get("enviado") else ""))
        if len(lista) > 8:
            lineas.append(f"• … y {len(lista) - 8} más")
    return "\n".join(lineas)


def resumen(forzar=False):
    """Manda por Telegram todo lo anotado desde el último resumen, agrupado. Una vez por día."""
    from . import telegram
    est = estado()
    ahora = datetime.now(ARG)
    hoy = ahora.strftime("%Y-%m-%d")
    if not forzar and est.get("ultimo_resumen") == hoy:
        print("El resumen de hoy ya salió")
        return False
    novs = [n for n in cargar() if n.get("ts", 0) > est.get("enviado_hasta", 0)]
    if not novs:
        texto = (f"🦫 <b>GolfCraft3D · resumen del {ahora.strftime('%d/%m')}</b>\n"
                 "Día tranqui: sin cambios de precios, promos ni publicaciones nuevas. Todo sigue andando.")
    else:
        texto = armar(novs, ahora.strftime("%d/%m"))
    telegram.enviar(texto)
    est.update({"enviado_hasta": max([n.get("ts", 0) for n in novs] + [est.get("enviado_hasta", 0)]),
                "ultimo_resumen": hoy})
    ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    podar()
    print(f"Resumen enviado: {len(novs)} novedades")
    return True


def podar():
    """Borra las novedades de más de 30 días (ya se mandaron)."""
    if not ARCHIVO.exists():
        return
    limite = time.time() - DIAS_GUARDADOS * 86400
    novs = [n for n in cargar() if n.get("ts", 0) >= limite]
    ARCHIVO.write_text("".join(json.dumps(n, ensure_ascii=False) + "\n" for n in novs), encoding="utf-8")


def fusionar(ref="origin/main"):
    """Junta las novedades locales con las de `ref` (para quien hace `git reset` antes de commitear)."""
    rel = ARCHIVO.relative_to(RAIZ).as_posix()
    r = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=RAIZ, capture_output=True, text=True)
    remotas = r.stdout.splitlines() if r.returncode == 0 else []
    locales = ARCHIVO.read_text(encoding="utf-8").splitlines() if ARCHIVO.exists() else []
    if not locales:
        return
    lineas = list(dict.fromkeys(l for l in remotas + locales if l.strip()))
    ARCHIVO.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def subir(mensaje="Novedades"):
    """Commit + push de las novedades (y su estado), reintentando si otro workflow subió algo antes."""
    rutas = [str(p.relative_to(RAIZ)) for p in (ARCHIVO, ESTADO) if p.exists()]
    if not rutas:
        return
    subprocess.run(["git", "add", *rutas], cwd=RAIZ, check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=RAIZ).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", mensaje], cwd=RAIZ, check=True)
    for intento in range(5):
        subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"], cwd=RAIZ)
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=RAIZ).returncode == 0:
            return
        time.sleep(4 * (intento + 1))
    print("No se pudieron subir las novedades")


def estrenos(antes, despues):
    import yaml
    for slug in sorted(set(despues) - set(antes)):
        info = RAIZ / "productos" / slug / "info.yaml"
        nombre = yaml.safe_load(info.read_text(encoding="utf-8")).get("nombre", slug) if info.exists() else slug
        anotar("producto", f"Estreno en Instagram y en la web: <b>{nombre}</b> (Mercado Libre se publica solo enseguida)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("anotar")
    a.add_argument("tipo", choices=list(TIPOS))
    a.add_argument("texto")
    a.add_argument("--urgente", action="store_true")
    r = sub.add_parser("resumen")
    r.add_argument("--forzar", action="store_true")
    sub.add_parser("pendiente")
    sub.add_parser("ver")
    e = sub.add_parser("estrenos", help="anota los productos que salieron por primera vez en Instagram")
    e.add_argument("antes", help="JSON de slugs (python -m agente.tienda --en-ig) antes de publicar")
    e.add_argument("despues")
    args = ap.parse_args()
    if args.cmd == "anotar":
        anotar(args.tipo, args.texto, urgente=args.urgente or None)
    elif args.cmd == "resumen":
        resumen(args.forzar)
    elif args.cmd == "estrenos":
        estrenos(json.loads(args.antes or "[]"), json.loads(args.despues or "[]"))
    elif args.cmd == "pendiente":
        print("si" if pendiente() else "no")
    else:
        est = estado()
        novs = [n for n in cargar() if n.get("ts", 0) > est.get("enviado_hasta", 0)]
        print(armar(novs, datetime.now(ARG).strftime("%d/%m")) if novs else "Nada nuevo")


if __name__ == "__main__":
    sys.exit(main())
