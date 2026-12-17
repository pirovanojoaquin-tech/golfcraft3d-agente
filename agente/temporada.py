"""Temporada del año para la estética de la web (y lo que la quiera usar).

Navidad hasta el 6/1 (Reyes), después verano, otoño, Día del Padre, invierno y primavera.
Cada temporada trae su paleta de acento (los colores de la marca no cambian: verde #016040 y crema #F4F1EA),
su frase de Carpi y las frases de la cinta.
"""
from datetime import date, timedelta


def _padre(anio):
    d = date(anio, 6, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(weeks=2)


TEMPORADAS = {
    "navidad": {"nombre": "Navidad", "acento": "#c62828", "acento2": "#d4a017",
                "titulo": "Regalos de golf <em>que se usan.</em>",
                "carpi": "¡Felices fiestas! Este año regalá algo que se usa en cada vuelta.",
                "etiqueta": "Regalos de Navidad · impresos en 3D",
                "cinta": ["Regalos de Navidad", "Impreso en 3D", "10 colores", "Comprá en Mercado Libre",
                          "Personalizados con tu nombre", "Envíos a todo el país"]},
    "verano": {"nombre": "Verano", "acento": "#00a3c4", "acento2": "#f2c200",
               "titulo": "Accesorios de golf, <em>a tu medida.</em>",
               "carpi": "Verano, mate y green. El swing se hace con calma.",
               "etiqueta": "Temporada de verano · impreso en 3D",
               "cinta": ["Temporada de verano", "Impreso en 3D", "10 colores", "Comprá en Mercado Libre",
                         "Personalizados a tu medida", "Envíos a todo el país"]},
    "otonio": {"nombre": "Otoño", "acento": "#a0784a", "acento2": "#c62828",
               "titulo": "Entrená mejor, <em>jugá tranqui.</em>",
               "carpi": "Arrancó la temporada de torneos. Tranqui: el swing se hace con calma.",
               "etiqueta": "Temporada de torneos · impreso en 3D",
               "cinta": ["Temporada de torneos", "Ayudas de entrenamiento", "Impreso en 3D", "10 colores",
                         "Comprá en Mercado Libre", "Envíos a todo el país"]},
    "padre": {"nombre": "Día del Padre", "acento": "#1e4fbf", "acento2": "#d4a017",
              "titulo": "El regalo para <em>el golfista de la casa.</em>",
              "carpi": "Para papá, algo que use en cada vuelta. Personalizado, mejor.",
              "etiqueta": "Día del Padre · regalos de golf",
              "cinta": ["Día del Padre", "Personalizados con su nombre", "Impreso en 3D", "10 colores",
                        "Comprá en Mercado Libre", "Envíos a todo el país"]},
    "invierno": {"nombre": "Invierno", "acento": "#1e4fbf", "acento2": "#8a8d91",
                 "titulo": "Practicá en casa, <em>llegá afinado.</em>",
                 "carpi": "Hace frío afuera: el putt se entrena en el living.",
                 "etiqueta": "Entrená en casa · impreso en 3D",
                 "cinta": ["Entrená en casa", "Ayudas de putt", "Impreso en 3D", "10 colores",
                           "Comprá en Mercado Libre", "Envíos a todo el país"]},
    "primavera": {"nombre": "Primavera", "acento": "#1b7a3e", "acento2": "#f2c200",
                  "titulo": "Accesorios de golf, <em>a tu medida.</em>",
                  "carpi": "Vuelve el sol, vuelven las vueltas largas. Tranqui, sin apuro.",
                  "etiqueta": "Temporada de golf · impreso en 3D",
                  "cinta": ["Temporada de golf", "Impreso en 3D", "10 colores", "Comprá en Mercado Libre",
                            "Personalizados a tu medida", "Envíos a todo el país"]},
}


def actual(hoy=None):
    hoy = hoy or date.today()
    a = hoy.year
    if hoy >= date(a, 12, 1) or hoy <= date(a, 1, 6):
        clave = "navidad"
    elif hoy < date(a, 3, 1):
        clave = "verano"
    elif hoy < date(a, 6, 1):
        clave = "otonio"
    elif hoy <= _padre(a):
        clave = "padre"
    elif hoy < date(a, 9, 21):
        clave = "invierno"
    else:
        clave = "primavera"
    return clave, TEMPORADAS[clave]
