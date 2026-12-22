"""Crédito del autor en los modelos de terceros con permiso (web, reels, Mercado Libre).

El dueño tiene guardados los permisos de los autores (22/12/2026) y pidió no frenar la publicación mientras pasa los
nombres. `autor_original: PENDIENTE` en info.yaml = falta el nombre: se publica con el crédito genérico y se completa
después. Nunca se muestra la palabra PENDIENTE ni se inventa un nombre.
"""
GENERICO = "Diseño de un autor independiente, con su permiso"


def pendiente(info):
    return str(info.get("autor_original") or "").strip().upper() == "PENDIENTE"


def linea(info):
    """Texto del crédito sin punto final, o None si el diseño es propio."""
    if not info.get("autor_original"):
        return None
    return GENERICO if pendiente(info) else f"Diseño original de {info['autor_original']}, con permiso"
