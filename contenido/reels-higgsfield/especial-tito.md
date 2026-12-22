# Reel especial para promocionar: "Carpi y Tito"

Pedido del dueño (21/12/2026): un reel con historia, varias escenas y dos personajes, para ponerle plata en Instagram.
Aprobado el 21/12. Va en la fila de videos justo después del Reel 8. La prueba de Higgsfield termina el 22/12 23:57 (AR).

- **Carpi**: el golfista ideal, tranquilo. **Tito**: un peludo (armadillo) principiante y ansioso, que rompe el pasto.
- **Largo**: unos 45 s; del mismo material sale otra versión de 15 a 20 s para comparar en el anuncio.
- **Regla**: el hándicap baja por practicar, nunca por comprar un producto (no se prometen resultados en un anuncio).
- **Productos**: se muestran con nuestras imágenes reales (la IA los deforma). No van en el prompt del video.

## Escenas

| # | Video | Lugar | Qué pasa | Voz |
|---|---|---|---|---|
| 1 | A | Cancha | Tito le pega al piso y vuela el pasto; Carpi pega un tiro perfecto | Tito: "¡Otra vez! Carpi, ¿cómo hacés para jugar así?" |
| 2 | A | Cancha | Carpi apoya el palo y le habla a Tito | Carpi: "Con calma... y con GolfCraft3D. Vení, te muestro." |
| 3 | B | Living | Imágenes: `entrenador-de-alineacion-zwing` uso-2, `rampa-de-putt-con-retorno` uso-1 | Carpi: "Con esto practico el plano del swing. Y con la rampa, el putt en el living: la bola vuelve sola." |
| 4 | B | Living | Imágenes: `marcador-de-bola` uso-1, `pack-de-8-tees-de-golf` uso-2 | Carpi: "Para la cancha, mi marcador y los tees, siempre a mano." |
| 5 | B | Living | Imágenes: `maceta-pelota-de-golf` uso-1, `exhibidor-modular-de-pelotas` uso-2 | Carpi: "Y en casa... se respira golf." |
| 6 | B | Living | Los dos en el sillón | Tito: "¿Y el hándicap?" / Carpi: "Practico un rato todos los días... y va bajando." |
| 7 | C | Green | Tito emboca un putt y festeja | Tito: "¡Entró! ¡Entró!" / Carpi: "¿Viste? El swing se hace con calma." |
| 8 | - | Cierre | Logo + "Elegí el tuyo en la web" | - |

## Mensaje 1 para el chat (imagen de Tito y las dos voces)

> Quiero un reel ESPECIAL y tiene prioridad sobre los demás. Seguí usando siempre `use_unlim: true` y nunca gastes créditos; si algo los pide, frená y avisame.
>
> **1) Imagen del personaje nuevo.** Con `generate_image`, modelo `nano_banana_pro`, `aspect_ratio: 9:16`, `resolution: 2k`, `use_unlim: true`, medias `[{"role":"image_references","value":"ae3cc8c2-466b-47a4-a693-346c60d23968"}]`. Hacé 2 versiones con este prompt:
> "Personaje nuevo de animación 3D tipo película, en el MISMO estilo, material y luz que el carpincho de la imagen 1, pero es otro animal: Tito, un peludo (armadillo sudamericano) simpático y torpe, parado en dos patas, más bajo y redondito que el carpincho. Caparazón de placas marrón claro con pelitos, hocico largo, orejas chicas paradas, ojos grandes y expresivos, cara ansiosa y divertida. Lleva una visera amarilla lisa un poco torcida y una chomba celeste lisa, con un poco de pasto pegado. Sostiene un palo de golf con las dos manos. Cuerpo entero, de tres cuartos, fondo gris claro liso. Un solo personaje, el carpincho no aparece. Sin textos, sin logos, sin marcas."
>
> **2) Dos voces**, antes que las de los reels 14 y 15, con `generate_audio`, modelo `seed_audio`, `use_unlim: true`, `format: mp3`, `sample_rate: 44100`:
> - **Voz de Carpi**: `speech_rate: -5`, medias `[{"role":"audio_references","value":"1cf8724b-88c8-4b5a-836c-2eb01dc473d1"}]`. Prompt: "Usá la voz de @Audio 1: voz masculina grave, tranquila y simpática, acento argentino rioplatense. Son 6 frases sueltas; hacé una pausa de un segundo y medio entre cada una. Texto: Con calma... y con Golf Craft Tres D. Vení, te muestro. // Con esto practico el plano del swing. Y con la rampa, el putt en el living: la bola vuelve sola. // Para la cancha, mi marcador y los tees, siempre a mano. // Y en casa... se respira golf. // Practico un rato todos los días... y va bajando. // ¿Viste? El swing se hace con calma."
> - **Voz de Tito**: `speech_rate: 5`, sin medias. Prompt: "Voz masculina joven, aguda, ansiosa y graciosa de personaje de película animada, acento argentino rioplatense. Son 3 frases sueltas; hacé una pausa de un segundo y medio entre cada una. Texto: ¡Otra vez! Carpi, ¿cómo hacés para jugar así? // ¿Y el hándicap? // ¡Entró! ¡Entró!"
>
> **3) Videos:** cuando termine el del Reel 8, los que siguen son los 3 del especial; te paso los pedidos en un rato. Si el Reel 8 termina y todavía no te los pasé, seguí con el Reel 5 para no frenar la fila.
>
> Mostrame las 2 imágenes de Tito y pasame los job_id de todo.

## Mensaje 2 para el chat (videos A, B y C)

Falta reemplazar `<TITO>` por el job_id de la versión que elija el dueño.

> Elegí la versión de Tito `<TITO>`. Mandá ahora los 3 videos del ESPECIAL, de a uno, en este orden y antes que cualquier otro reel. Los tres con `generate_video`: modelo `seedance_2_5` y `resolution: 720p` (lo mismo que funcionó sin gastar en el Reel 8), `mode: omni_reference`, `use_unlim: true`, `aspect_ratio: 9:16`, `generate_audio: true`. Medias: `image_references` = [ae3cc8c2-466b-47a4-a693-346c60d23968, bc2809ac-2723-4031-8669-d62a35a25172, <TITO>] y `audio_references` = [el audio de cada video]. No gastes créditos.
>
> Para los tres: Carpi es el carpincho de las imágenes 1 y 2, IGUAL en todos los cuadros (gorra verde oscura, chomba blanca). Tito es el peludo de la imagen 3, IGUAL en todos los cuadros (visera amarilla, chomba celeste). Estilo animación 3D tipo película, luz cálida, cámara suave. Diálogo en español argentino con @Audio 1: la voz aguda y ansiosa es la de Tito, la voz grave y tranquila es la de Carpi; cada boca se mueve solo cuando habla ese personaje. Sin textos, sin logos, sin personas, sin otros personajes.
>
> **VIDEO A** (audio `446a9826-18e1-41fa-a563-bf31efd5b38e`, `duration: 13`): "Cancha de golf argentina al atardecer. 0 a 2,5 s: Tito, concentradísimo, hace un swing exagerado, le pega al piso, salta un pedazo grande de pasto y la pelota ni se mueve; cara de desastre. 2,5 a 5 s: Carpi hace un swing perfecto, lento y elegante; la pelota vuela y cae al lado de la bandera. 5 a 7,7 s: Tito, con pasto en la visera, le habla a Carpi agitando los brazos. 8 a 12,5 s: Carpi apoya el palo, le responde tranquilo con media sonrisa y le hace seña para que lo siga."
>
> **VIDEO B** (audio `5138cef0-7d76-4e37-a843-9770fc3255ac`, `duration: 21`): "Living cálido de una casa, sillón, madera y plantas, luz de tarde. 0 a 14,5 s: Carpi, de pie, le habla a cámara y señala con calma hacia los costados como mostrando su casa; Tito, sentado en el sillón, lo mira con la boca abierta y asiente. 15 a 16 s: primer plano de Tito, pregunta ansioso. 16 a 20 s: primer plano de Carpi, responde tranquilo y sonríe. Sin aparatos ni productos de golf raros en la escena."
>
> **VIDEO C** (audio `a23d267c-2b9f-4087-8cef-cff846c78552`, `duration: 9`): "Green de golf al atardecer. 0 a 3 s: Tito patea un putt corto, contiene la respiración y la pelota entra en el hoyo. 3 a 6 s: Tito salta y festeja con los brazos en alto. 6 a 9 s: Carpi, apoyado en su putter, mira a cámara y habla tranquilo con media sonrisa; Tito sigue festejando atrás, desenfocado."
>
> Si alguno sale con un personaje cambiado o la voz en la boca equivocada, rehacelo una vez. Después seguí con los reels 5, 6, 7, 9, 10, 11, 12 y 13.

## Tiempos de las voces (para el armado)

- **A:** Tito 5,2-7,6; Carpi 8,3-12,1.
- **B:** entrenamiento 0,6-6,7; accesorios 7,5-10,9; decoración 11,7-14,2; Tito 15,0-15,7; Carpi 16,4-19,8.
- **C:** Tito 3,1-4,0; Carpi 6,1-8,3.

## Cambios del dueño (22/12/2026)

- El golpe de Tito del video A se veía sin palo ("todo es invisible"): se reemplazó el principio por `tito-golpe.mp4`
  (imagen `tito-golpe.jpg` hecha en Magnific gratis y animada en Higgsfield con MAGI-2, 4 s, los 10 créditos de prueba).
  Después sigue el primer plano de Tito con el pasto en la visera (video A desde 1,25 s).
- Música distinta («Sneaky Snitch») y más baja: `MUSICA_DB` pasó de -20 a -27 dB para todos los reels nuevos.
- **Regla:** en cada golpe se tienen que ver el palo y la bola; ningún reel especial sale sin que el dueño lo apruebe.
