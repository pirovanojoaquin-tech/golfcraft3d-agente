"""Cliente mínimo de la API de Instagram (Instagram API with Instagram Login).

Docs: https://developers.facebook.com/docs/instagram-platform/content-publishing
"""
import re
import time

import requests

HOST = "https://graph.instagram.com"


class ErrorInstagram(Exception):
    pass


class Instagram:
    def __init__(self, token, api_version="v23.0"):
        self.token = token
        self.base = f"{HOST}/{api_version}"
        self._user_id = None

    def _req(self, metodo, ruta, intentos=3, **params):
        """Llama a la API; reintenta los errores temporales de Instagram (is_transient / 5xx)."""
        for n in range(intentos):
            try:
                return self._req_una_vez(metodo, ruta, **params)
            except ErrorInstagram as e:
                if ("'is_transient': True" not in str(e) and "-> 5" not in str(e)) or n == intentos - 1:
                    raise
                time.sleep(20 * (n + 1))

    def _req_una_vez(self, metodo, ruta, **params):
        params["access_token"] = self.token
        if metodo == "GET":
            r = requests.get(f"{self.base}/{ruta}", params=params, timeout=60)
        else:
            r = requests.post(f"{self.base}/{ruta}", data=params, timeout=60)
        datos = r.json() if r.content else {}
        if r.status_code >= 400 or "error" in datos:
            raise ErrorInstagram(f"{metodo} {ruta} -> {r.status_code}: {datos.get('error', datos)}")
        return datos

    @property
    def user_id(self):
        if self._user_id is None:
            self._user_id = self._req("GET", "me", fields="user_id,username")["user_id"]
        return self._user_id

    def cuenta(self):
        return self._req("GET", "me", fields="user_id,username,account_type,media_count")

    def _esperar(self, contenedor_id, intentos=30):
        for _ in range(intentos):
            estado = self._req("GET", contenedor_id, fields="status_code")["status_code"]
            if estado == "FINISHED":
                return
            if estado in ("ERROR", "EXPIRED"):
                raise ErrorInstagram(f"El contenedor {contenedor_id} quedó en estado {estado}")
            time.sleep(5)
        raise ErrorInstagram(f"El contenedor {contenedor_id} no terminó de procesarse")

    def _publicar(self, contenedor_id, intentos=4):
        self._esperar(contenedor_id)
        for n in range(intentos):
            try:
                return self._req("POST", f"{self.user_id}/media_publish", creation_id=contenedor_id)["id"]
            except ErrorInstagram as e:
                # Instagram a veces responde "The requested resource does not exist" (code 24) si se publica
                # apenas el contenedor quedó listo, o "The media is not ready" (code 9007, 28/12/2026): esperamos y reintentamos.
                if not re.search(r"'code': (24|9007)\b", str(e)) or n == intentos - 1:
                    raise
                time.sleep(15 * (n + 1))

    def publicar_imagen(self, url, caption):
        c = self._req("POST", f"{self.user_id}/media", image_url=url, caption=caption)["id"]
        return self._publicar(c)

    def publicar_carrusel(self, urls, caption):
        if not 2 <= len(urls) <= 10:
            raise ValueError("Un carrusel necesita entre 2 y 10 imágenes")
        hijos = []
        for url in urls:
            h = self._req("POST", f"{self.user_id}/media", image_url=url, is_carousel_item="true")["id"]
            self._esperar(h)
            hijos.append(h)
        c = self._req("POST", f"{self.user_id}/media", media_type="CAROUSEL",
                      children=",".join(hijos), caption=caption)["id"]
        return self._publicar(c)

    def publicar_historia(self, url):
        c = self._req("POST", f"{self.user_id}/media", image_url=url, media_type="STORIES")["id"]
        return self._publicar(c)

    def contenedor_reel(self, url, caption, miniatura_ms=1500):
        """Crea el contenedor del reel y espera a que Instagram procese el video (sin publicarlo)."""
        c = self._req("POST", f"{self.user_id}/media", media_type="REELS", video_url=url, caption=caption,
                      share_to_feed="true", thumb_offset=str(miniatura_ms))["id"]
        self._esperar(c, intentos=72)  # el video tarda más que una foto: hasta 6 minutos
        return c

    def publicar_reel(self, url, caption):
        return self._publicar(self.contenedor_reel(url, caption))

    def limite_publicacion(self):
        return self._req("GET", f"{self.user_id}/content_publishing_limit", fields="quota_usage,config")


def listar_publicaciones(token, salida=None):
    """Todas las publicaciones de la cuenta (21/12/2026): sirve para encontrar productos que están en Instagram
    pero no en el catálogo del agente (publicaciones hechas a mano o antes del agente). Guarda solo datos
    públicos: id, fecha, tipo, link y texto."""
    import json
    from pathlib import Path
    ig = Instagram(token)
    ruta = f"{ig.user_id}/media"
    params = {"fields": "id,caption,timestamp,media_type,permalink,thumbnail_url,media_url", "limit": 50}
    todas, despues = [], None
    for _ in range(40):
        if despues:
            params["after"] = despues
        r = ig._req("GET", ruta, **params)
        todas += r.get("data", [])
        despues = (r.get("paging") or {}).get("cursors", {}).get("after")
        if not (r.get("paging") or {}).get("next"):
            break
    raiz = Path(__file__).resolve().parent.parent
    cal = json.loads((raiz / "contenido" / "calendario.json").read_text(encoding="utf-8"))
    del_agente = {str(i.get("ig_media_id")) for i in cal if i.get("ig_media_id")}
    for p in todas:
        p["del_agente"] = p["id"] in del_agente
    destino = Path(salida) if salida else raiz / "contenido" / "ig-publicaciones.json"
    destino.write_text(json.dumps(todas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ajenas = [p for p in todas if not p["del_agente"]]
    print(f"{len(todas)} publicaciones, {len(ajenas)} no las publicó el agente:")
    for p in ajenas:
        print(f"- {p['timestamp'][:10]} {p['media_type']} {p['permalink']} :: {(p.get('caption') or '').splitlines()[0][:90] if p.get('caption') else ''}")
    return todas


if __name__ == "__main__":
    import os
    import sys
    if sys.argv[1:2] == ["listar"]:
        listar_publicaciones(os.environ["IG_ACCESS_TOKEN"])
