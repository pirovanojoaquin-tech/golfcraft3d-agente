"""Compone el logo REAL de GolfCraft3D sobre imágenes de Carpi: parche blanco con el logo en el frente de la gorra
y logo verde "estampado" en el pecho izquierdo de la chomba (toma la luz de la tela). La IA no dibuja bien el logo:
generá con la referencia sin logo y pegalo después con esto.

    from agente.mascota_logo import procesar, pegar_gorra, pegar_pecho
    # (cx, cy, diámetro, aplastado_x) por gorra; (cx, cy, ancho, aplastado_x) por pecho; coordenadas de la imagen original
    procesar("in.jpg", "out.jpg", 1.0, gorras=[(406, 559, 38, 1.0)], pechos=[(460, 855, 30, 1.0)])

Ubicá los centros con una grilla sobre la imagen. En perfil y espalda no va logo (no se ve el frente de la gorra
ni el pecho izquierdo).
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .calendario import RAIZ

LOGO = Image.open(RAIZ / 'assets' / 'logo.png').convert('RGBA')
VERDE = np.array([1, 96, 64], float)


def emblema_gorra(diam, squash=1.0):
    """Disco blanco (como un parche bordado) con el logo verde adentro."""
    k = 4
    D = diam * k
    im = Image.new('RGBA', (D, D), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, D - 1, D - 1), fill=(246, 244, 238, 255))
    # leve sombreado de abajo para que parezca un parche
    sh = Image.new('L', (D, D), 0)
    ImageDraw.Draw(sh).ellipse((0, D * 0.15, D - 1, D * 1.15), fill=40)
    sh = sh.filter(ImageFilter.GaussianBlur(D * 0.08))
    base = np.asarray(im).astype(float)
    m = np.asarray(sh).astype(float)[..., None] / 255
    base[..., :3] = base[..., :3] * (1 - m * 0.6)
    im = Image.fromarray(base.clip(0, 255).astype('uint8'))
    lw = round(D * 0.74)
    lg = LOGO.resize((lw, round(LOGO.height * lw / LOGO.width)), Image.LANCZOS)
    im.alpha_composite(lg, ((D - lg.width) // 2, (D - lg.height) // 2))
    im = im.resize((max(2, round(diam * squash)), diam), Image.LANCZOS)
    return im


def pegar_gorra(img, cx, cy, diam, squash=1.0):
    e = emblema_gorra(diam, squash)
    img.alpha_composite(e, (round(cx - e.width / 2), round(cy - e.height / 2)))


def pegar_pecho(img, cx, cy, ancho, squash=1.0):
    """Logo verde 'estampado' en la chomba: toma la luz y sombra de la tela."""
    k = 4
    lg = LOGO.resize((ancho * k, round(LOGO.height * ancho * k / LOGO.width)), Image.LANCZOS)
    lg = lg.resize((max(2, round(ancho * squash)), round(lg.height / k)), Image.LANCZOS)
    x0, y0 = round(cx - lg.width / 2), round(cy - lg.height / 2)
    reg = np.asarray(img.crop((x0, y0, x0 + lg.width, y0 + lg.height))).astype(float)
    lum = reg[..., :3].mean(axis=2, keepdims=True) / 238.0
    a = np.asarray(lg).astype(float)[..., 3:4] / 255 * 0.95
    col = (VERDE * lum).clip(0, 255)
    reg[..., :3] = reg[..., :3] * (1 - a) + col * a
    img.paste(Image.fromarray(reg.astype('uint8')), (x0, y0))


def procesar(src, dst, esc, gorras, pechos):
    im = Image.open(src).convert('RGBA')
    im = im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)
    for cx, cy, diam, sq in gorras:
        pegar_gorra(im, cx * esc, cy * esc, round(diam * esc), sq)
    for cx, cy, ancho, sq in pechos:
        pegar_pecho(im, cx * esc, cy * esc, round(ancho * esc), sq)
    im = im.convert('RGB')
    if dst.endswith('.png'):
        im.save(dst)
    else:
        im.save(dst, quality=93)
    return im
