"""Une los datos que calculó renders.yml con la ficha ACTUAL del producto (lo corre ese workflow).

El render puede tardar 20 minutos y parte de una copia vieja del info.yaml: si se copia entero, borra lo que se
cambió mientras tanto (pasó el 21/12/2026: se perdió la categoría de Mercado Libre). Acá solo se pasan los datos
que calcula agente/renders.py.

    python herramientas/unir_info_renders.py artefactos/<...>/productos/<slug>/info.yaml productos/<slug>/info.yaml
"""
import sys

import yaml

CALCULADOS = ("medidas_mm", "colores_png", "gramos", "tiempo", "gramos_verificados")


def unir(render, actual):
    cambio = False
    for k in CALCULADOS:
        # gramos y tiempo solo se recalculan junto con gramos_verificados (productos de MakerWorld)
        if k in ("gramos", "tiempo") and (actual.get("gramos_verificados") or not render.get("gramos_verificados")):
            continue
        if k in render and render[k] != actual.get(k):
            actual[k] = render[k]
            cambio = True
    return cambio


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        nuevo = yaml.safe_load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        ficha = yaml.safe_load(f)
    if unir(nuevo, ficha):
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            yaml.safe_dump(ficha, f, allow_unicode=True, sort_keys=False)
        print(f"{sys.argv[2]}: datos del render sumados")
