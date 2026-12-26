---
name: lanzar-web
description: Control obligatorio antes de publicar o cambiar una web o app de la marca (tienda, Club o una nueva). Reúne contenido y buscadores, seguridad, y qué pasa si un día entra mucha gente. Usala al crear páginas, sumar formularios o antes de promocionar.
---

# Antes de publicar una web

Sale de tres videos que mandó el dueño el 25/12/2026. Se aplica lo que corresponde y se anota lo que no, con el motivo.

## 1. Contenido y buscadores
En la tienda lo controla `python -m agente.revisar_web CARPETA`.
- Título, descripción e imagen para compartir **propios en cada página**. Un producto = una dirección.
- Botón principal y precio visibles sin bajar; en celular, botón fijo abajo.
- Migas de pan, enlaces entre páginas, preguntas frecuentes, página 404 propia y página de gracias.
- `robots.txt`, mapa del sitio, datos estructurados (producto, tienda, preguntas) y texto alternativo en las fotos.
- Privacidad, términos y botón de arrepentimiento.
- **Solo con material real:** reseñas, casos de clientes, foto del taller y del equipo, y el tiempo de respuesta que el dueño confirme. Nunca se inventan ni se ponen de relleno.
- No corresponde: mapa y dirección. No hay local ni retiro en persona.

## 2. Seguridad
- Ninguna clave en el código ni en lo publicado. Los secretos van en GitHub o en el servidor.
- Formularios con tope por persona y por conexión, y validados en el servidor.
- Consultas a la base con parámetros; nunca texto pegado.
- Lo que escribe la gente se muestra como texto. Política de contenido activa.
- Contraseñas cifradas, segundo paso para el dueño, cookies `HttpOnly`, `Secure` y `SameSite`.
- HTTPS obligatorio. Dependencias en versión exacta y revisadas (`npm audit`, `pip-audit`).

## 3. Si se hace viral
- **Base de datos:** toda columna por la que se busca tiene índice (en el Club lo cuida `tests/carga.test.ts`).
- **No armar dos veces lo mismo:** guardar lo listo. Medir antes de sumar piezas: si leer tarda menos de 1 ms, no hace falta Redis.
- **Archivos:** imágenes y descargas grandes con dirección versionada, ya comprimidas y guardadas en el celular. Con dominio propio, Cloudflare delante.
- **Cookies:** solo la sesión y lo mínimo (menos de 1 KB en total). Las preferencias van en el navegador o en la base.
- Probar con carga en una copia local, **nunca** contra la web publicada.
