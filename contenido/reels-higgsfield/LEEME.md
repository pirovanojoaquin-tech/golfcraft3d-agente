# Reels de Carpi para la prueba de Higgsfield (preparado el 19/12/2026)

Pedido del dueño (19/12): **todos los reels nuevos van con Carpi hablando y animado**. Los créditos de ElevenLabs
no alcanzan hasta el 30/12, así que se adelanta la prueba gratis de 3 días de Higgsfield. El dueño la activa el
20 o 21/12. Todo lo de esta carpeta se preparó sin gastar nada; la generación arranca cuando él avise.

## Importante (20/12/2026): las generaciones ilimitadas NO funcionan desde Claude Code
Higgsfield solo las permite desde Claude chat, Claude Cowork o ChatGPT. Por eso:
1. Claude Code sube las referencias a la cuenta de Higgsfield del dueño (ya están: Carpi 3/4, Carpi de frente,
   muestras de voz y una foto en uso de cada producto) y arma `para-el-chat.md`.
2. El dueño pega `para-el-chat.md` en Claude chat (claude.ai, con Higgsfield conectado) o en ChatGPT, y ahí se
   generan la voz y el video de cada reel.
3. Claude Code trae los resultados desde la cuenta de Higgsfield y edita los reels acá: cortes con las fotos reales
   del producto, subtítulos, música, cierre de marca. Después los agenda.

## Del video crudo al reel (Claude Code)
`python -m agente.reel_higgsfield armar <n.º o slug> --video crudo.mp4 [--voz voz.mp3] --agendar`
- Corta el video de Carpi en sus tramos y mete en el medio las fotos reales del producto: el video retoma en el
  segundo exacto, así la boca sigue sincronizada. Está probado el 20/12.
- Subtítulos con el texto exacto del guion y tiempos sacados de la voz (faster-whisper). Música del ambiente con
  ducking, cortes secos, cierre con el render real y el crédito al autor original.
- `--agendar` crea la entrada REEL en el calendario a las 19:00 de `fecha_sugerida`, con su caption.
- Voces ya generadas: `assets/mascota/reels/higgsfield/r01-voz.mp3` (reel 1, 20 s) y `r02-voz.mp3` (reel 2, 16 s).
  Las dos dicen el texto exacto.

## Antes de generar (obligatorio, en este orden)
1. Que el dueño avise que activó la prueba.
2. **Cancelar enseguida la renovación automática** con `cancel_trial_auto_renewal` (lo decidió el dueño el
   19/12). El acceso sigue los 3 días y no se cobran los $79.
3. `show_usage_limits`: ver cuánto uso diario gratis hay y qué modelos entran.
4. `get_memory` una vez. Después, generar en este orden: los reels de `guiones.yaml` según su `prioridad`.

## Cómo se arma cada reel (unos 18 a 22 s, vertical 9:16)
Mismo armado que `agente/reel_ia.py`: escenas, textos de marca, subtítulos, música con ducking, -14 LUFS, cierre.
- **Voz de Carpi.** Primero se intenta clonar su voz en Higgsfield (`create_voice`) con las muestras
  `assets/mascota/voz/carpi-muestra.mp3` y `assets/mascota/reels/2026-12-21-soporte-navidad/voz.mp3`, y con
  esa voz se genera la `narracion` (`generate_audio`). Si la voz clonada no suena como Carpi (tranquilo,
  argentino, grave y simpático), se usa la voz más parecida y se anota. Nunca una voz en off sin cara.
- **Planos de Carpi hablando** (`tipo: carpi_habla`): **Higgsfield Intone**, con la imagen de Carpi
  (`assets/mascota/referencias-3d/carpi-tres-cuartos.png` o `carpi-frente.png`, las que tienen logo), el
  lugar descrito en `lugar` y el tramo de audio de ese plano. La boca sincronizada con la voz, gestos tranquilos.
- **Planos de Carpi en acción** (`tipo: carpi_accion`): **Seedance 2.6** en modo `omni_reference`, con Carpi
  y la foto real del producto como `image_references`, sin audio. Cámara lenta y suave.
- **Planos del producto** (`tipo: producto_real`): **siempre la foto real** (`productos/<slug>/fotos/uso-*.jpg`
  o `colores-*.jpg`) con zoom suave hecho por nosotros con ffmpeg (gratis y exacto). La IA no puede inventar
  ni cambiar el producto.
- **Cierre**: el de siempre (`cierre` de `reel_ia.py`), con el render real del producto.

## Control de calidad (cada clip, antes de usarlo)
- Carpi igual a la hoja de diseño (`assets/mascota/carpi-hoja-de-diseno.jpg`): gorra verde #016040 con la pelota
  blanca al frente, chomba blanca con el logo en el pecho, cara y proporciones iguales, sin deformarse en
  ningún cuadro (revisá 1 cuadro por segundo). Si el logo sale mal, se rehace el clip.
- La boca acompaña la voz. Sin manos de más, sin texto inventado ni marcas de otros.
- El producto exacto: si un clip de IA lo cambia, ese plano va con la foto real.
- Si un clip falla 2 veces, se cambia a un plano más simple (Carpi de frente hablando).

## Al terminar cada reel
- Video en `contenido/media/<fecha>/reel.mp4` y la entrada en `contenido/calendario.json` (tipo REEL,
  `mascota: carpi`, `fuente: higgsfield`), en la fecha del producto (Colección Golf desde el 24/12, uno por día)
  o como reel extra del catálogo, sin pisar lo que ya está agendado.
- Clips crudos y voz en `assets/mascota/reels/<fecha>-<slug>/` (como los anteriores), con `guion.yaml`.
- Anotar lo que se gastó en `contenido/creditos.json` (plan Higgsfield: prueba).
- Al final de los 3 días: resumen al dueño por Telegram, cuántos reels salieron y cuáles son para publicidad paga.

**Título sin tapar nada (21/12/2026):** el gancho va solo los primeros ~2,5 s (se parte la primera escena de Carpi en
dos tramos seguidos) para que no le quede sobre los ojos. En las fotos del producto, si el título tapa el producto,
usar `texto_y: 1400` en la escena (altura del título; por defecto 230).
