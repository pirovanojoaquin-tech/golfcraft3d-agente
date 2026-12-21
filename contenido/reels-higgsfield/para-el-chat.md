Hola. Tenés conectado Higgsfield y estoy en la prueba gratis de 3 días: usá SIEMPRE las generaciones ilimitadas (`use_unlim: true`) y nunca gastes créditos. Si algún paso pide créditos, frená y avisame.

Quiero que generes los reels de Carpi, la mascota de mi marca GolfCraft3D (productos de golf impresos en 3D). Carpi es un carpincho 3D animado, tranquilo y simpático, con gorra verde oscura (#016040) con un parche blanco y una pelota de golf al frente, y chomba blanca con la pelota en el pecho. Tiene que salir IGUAL a las imágenes de referencia en todos los cuadros. Las imágenes y la voz ya están subidas a mi cuenta de Higgsfield (los IDs están abajo).

Para CADA reel, en orden:
1. **Voz** con `generate_audio`: modelo `seed_audio`, `use_unlim: true`, `format: mp3`, `sample_rate: 44100`, `speech_rate: -10`, medias `[{"role":"audio_references","value":"1cf8724b-88c8-4b5a-836c-2eb01dc473d1"}]` y como prompt: "Usá la voz de @Audio 1: voz masculina grave, tranquila y simpática, acento argentino rioplatense, habla pausado. Texto: <TEXTO DEL REEL>". Esperá que termine y anotá cuántos segundos dura.
2. **Video** con `generate_video`: modelo `seedance_2_6`, `mode: omni_reference`, `use_unlim: true`, `aspect_ratio: 9:16`, `resolution: 1080p`, `generate_audio: true`, `duration` = segundos de la voz redondeado para arriba + 1 (máximo 30). Medias: `image_references` = [ae3cc8c2-466b-47a4-a693-346c60d23968 (Carpi 3/4), bc2809ac-2723-4031-8669-d62a35a25172 (Carpi de frente), <ID DEL PRODUCTO>] y `audio_references` = [el job_id de la voz del paso 1]. Prompt: el que te paso en cada reel.
3. Esperá con `jobs_wait` y mostrame el resultado.

**Empezá solo con el REEL 1** y mostrámelo. Si Carpi sale igual a la referencia y la boca se mueve con la voz, seguí con todos los demás sin preguntarme. Si un video sale con Carpi deformado, el producto cambiado o texto raro, rehacelo una vez cambiando un poco el prompt. Al final dame una lista: número de reel, job_id de la voz y job_id del video.

Reglas para todos los videos: vertical, luz linda y cálida, cámara suave, estilo animación 3D tipo película. Carpi habla en español sincronizando la boca con @Audio 1, gestos tranquilos. El producto tiene que ser EXACTAMENTE el de la imagen 3 (misma forma y color), nunca inventado. Sin textos en pantalla, sin logos de otras marcas, sin personas.

---
### REEL 1: soporte-de-celular-caddie
- ID del producto: `547e6570-46ce-4343-8881-113a6037a2b4`
- Texto de la voz: "Grabé mi swing... y para verlo tenía que sostener el celu con una mano y el mate con la otra. No da. Así que ahora lo apoyo en el Caddie: queda parado, inclinado, y lo miro tranqui. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en escritorio de madera en un living cálido, luz de tarde; Carpi habla a cámara en mismo escritorio, plano más cerrado, Carpi niega con la cabeza; Carpi, sentado al escritorio, mira tranquilo un celular parado en un soporte blanco con forma de bolsa de golf y asiente sonriendo, mate en la mano; Carpi habla a cámara en mismo escritorio, Carpi mira a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 2: portabebidas-bolsa-de-golf
- ID del producto: `f2758fc7-5d6d-4509-94dd-6d063ed08055`
- Texto de la voz: "Navidad, cuarenta grados... y la lata se me calienta en la mano antes del brindis. Por eso uso el portalatas con forma de bolsa de golf. La agarrás del asa, no moja la mesa, y queda divino en el quincho. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en patio con quincho, guirnaldas de Navidad, mucho sol de verano; Carpi levanta un portalatas blanco con forma de bolsa de golf agarrándolo del asa y brinda tranquilo, patio con guirnaldas navideñas; Carpi habla a cámara en mismo patio, Carpi sonríe a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 3: rampa-de-putt-con-retorno
- ID del producto: `389f82dc-eeac-4331-b92a-8080d0e5a303`
- Texto de la voz: "Practico putt en el living... y me paso más tiempo buscando la bola debajo del sillón que pateando. Con la rampa de retorno, embocás... y la bola vuelve sola. Vos solo te preocupás por el putt. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en living con una alfombra de putt verde en el piso, Carpi con un putter; Carpi patea suave con el putter una bola blanca sobre una alfombra de putt verde hacia una rampa blanca en el piso del living; cámara baja; Carpi habla a cámara en mismo living, Carpi apoyado en el putter; Carpi habla a cámara en mismo living, Carpi mira a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 4: hoyo-flotante-con-bandera-para-pileta
- ID del producto: `893a382a-ed14-4b9c-8cfa-77f32864c186`
- Texto de la voz: "Este verano no me alcanza con la cancha... así que puse un hoyo en la pileta. Es un flotador de cloro: le ponés la pastilla, le enroscás la bandera, y va clorando de a poco mientras flota. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en borde de una pileta celeste en verano, Carpi con anteojos de sol y una toalla; Carpi flota tranquilo en un inflable en una pileta celeste; al lado flota un green verde redondo con una bandera roja; agua con reflejos de sol; Carpi habla a cámara en Carpi en el inflable mira a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 5: lapicero-bolsa-de-golf-clasica
- ID del producto: `f8701b4b-1d1e-4f6f-abce-ff789114a70d`
- Texto de la voz: "En la oficina las biromes desaparecen. Por eso tengo el lapicero bolsa de golf: cuatro compartimentos, como los separadores de una bolsa de verdad. Cada lápiz en su lugar, como cada palo. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en oficina luminosa a la mañana, escritorio desordenado con papeles; Carpi pone un lápiz en un lapicero negro con forma de bolsa de golf sobre su escritorio, como quien guarda un palo en la bolsa; Carpi habla a cámara en mismo escritorio, ahora ordenado; Carpi habla a cámara en mismo escritorio, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 6: maceta-pelota-de-golf
- ID del producto: `dd727b7b-8326-402c-8937-4d598c30b04c`
- Texto de la voz: "Perdí tantas pelotas en el lago... que a esta la puse a trabajar de maceta. Tiene los hoyuelos de verdad, una suculenta adentro, y no se me va a ningún lado. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en al lado de una ventana con plantas, luz suave de mañana, Carpi con una regadera chiquita; Carpi riega con mucho cuidado una suculenta en una maceta blanca con forma de pelota de golf sobre una repisa de madera; Carpi habla a cámara en misma ventana, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 7: cuenco-green
- ID del producto: `584be874-c494-4309-ad06-eeb4c4ac0dd6`
- Texto de la voz: "Llegué al primer hoyo... y los tees en casa. Desde que tengo el cuenco green en la entrada, dejo todo ahí: pelotas, tees, marcador y las llaves. Salís, agarrás, y listo. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en Carpi en el tee del primer hoyo revisando los bolsillos vacíos, campo al amanecer; Carpi deja las llaves y una pelota en un cuenco blanco con hoyuelos sobre la mesa de la entrada de una casa; Carpi habla a cámara en entrada de la casa, Carpi con la bolsa al hombro; Carpi habla a cámara en misma entrada, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 8: portabebidas-pelota-con-asa
- ID del producto: `7a4e076b-ad4b-4766-91ea-21e06f86178c`
- Texto de la voz: "Para el brindis de fin de año... la lata va en la pelota. El asa es un tee, la lata no se calienta y todos te preguntan de dónde lo sacaste. Feliz año, y ya sabés: el swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en terraza de noche con luces cálidas de fin de año; Carpi levanta un portalatas blanco con forma de pelota de golf, con un tee como asa, y brinda; luces de fin de año de fondo; Carpi habla a cámara en misma terraza, Carpi a cámara, sonriendo. El producto es exactamente el de la imagen 3."

---
### REEL 9: estuche-de-cartas-con-cierre
- ID del producto: `c49b1ca4-016e-4ccc-9a1a-b45d6e9aeb3f`
- Texto de la voz: "Después del golf, partida de cartas en el club... y siempre aparecen dobladas en el fondo del bolso. Con este estuche van separadas, con tapa y dos trabas. Lo abrís, repartís, y a jugar. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en mesa de madera en un club house, luz cálida; Carpi abre las trabas de un estuche negro sobre la mesa y saca un mazo de cartas sin marcas; Carpi habla a cámara en misma mesa, Carpi reparte cartas; Carpi habla a cámara en misma mesa, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 10: exhibidor-modular-de-pelotas
- ID del producto: `7928a859-b43c-40ad-a5a1-21cb92c2ac2e`
- Texto de la voz: "Tengo una pelota de cada cancha que jugué... y todas en un cajón. Ahora están en el exhibidor: estantes que se encastran, en la pared o en el mueble. Cada pelota, una historia a la vista. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en estudio con biblioteca de madera, Carpi abre un cajón lleno de pelotas de golf blancas sin marcas; Carpi pone una pelota de golf blanca sin marcas en el último hueco de un exhibidor negro de estantes en la pared y lo mira orgulloso; Carpi habla a cámara en mismo estudio, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 11: lapicero-bolsa-de-golf-compacta
- ID del producto: `b0e50f06-13f9-4364-8800-825c2c8a6f40`
- Texto de la voz: "¿Buscás un regalo chiquito para un golfista? Este lapicero es una bolsa de golf en miniatura: las biromes quedan paradas, como los palos. Entra en cualquier escritorio. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en escritorio en casa con una caja de regalo envuelta; Carpi saca de una caja de regalo un lapicero chico negro con forma de bolsa de golf y lo pone sobre el escritorio con unas biromes; Carpi habla a cámara en mismo escritorio, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 12: devolucion-de-bola-para-el-putt
- ID del producto: `d8fcf9f5-e380-4785-8173-b593180e1207`
- Texto de la voz: "En la pausa de la oficina practico putt... pero levantarme a buscar la bola cada vez me sacaba las ganas. Con la devolución de bola, la bola vuelve sola a tus pies. Diez minutos y volvés al trabajo con otra cabeza. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en oficina moderna, Carpi con camisa y un putter apoyado en el escritorio; Carpi patea una bola con el putter sobre la alfombra de la oficina y la bola vuelve rodando sola hacia él; cámara baja y lenta; Carpi habla a cámara en misma oficina, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 13: porta-guante-de-golf
- ID del producto: `16ae0dfd-ad14-4202-9bbc-93e3d0e0d043`
- Texto de la voz: "Mi guante vivía hecho un bollo en el bolsillo... y duraba dos rondas. Con el porta guante queda estirado, se seca, y va colgado de la bolsa. Te dura el doble. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en cancha a la mañana, Carpi saca un guante arrugado del bolsillo; Carpi cuelga de su bolsa de golf un porta guante con el guante estirado, en la cancha a la mañana; Carpi habla a cámara en misma cancha, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 14: marcadores-de-bola-con-tu-inicial-x4
- ID del producto: `d02be330-a2e9-4519-8be3-be3f478eafac`
- Texto de la voz: "En el green somos cuatro... y los cuatro marcamos con una moneda. ¿De quién es cuál? Ni idea. Por eso ahora cada uno tiene su marcador con su inicial. Y si querés, te lo hacemos con tu logo. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en green de golf a la mañana, Carpi agachado mirando cuatro monedas iguales en el pasto; Carpi apoya un marcador redondo con una letra en relieve detrás de su pelota en el green y levanta la pelota con calma; Carpi habla a cámara en mismo green, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
### REEL 15: arco-de-putting
- ID del producto: `8613f6c3-5bdc-4220-9bab-d27ad9d35b3d`
- Texto de la voz: "El putt no se entrena en la cancha: se entrena en casa, de noche, con calma. Pongo el arco en la alfombra y apunto a pasar la bola justo por el medio. Si pasa limpia, la línea está bien. El swing se hace con calma."
- Prompt del video: "Video vertical de varias tomas con Carpi (imágenes 1 y 2) hablando con la voz de @Audio 1, boca sincronizada. Tomas en orden: Carpi habla a cámara en living de noche con lámpara cálida, alfombra de putt; Carpi patea con el putter una bola que pasa justo por el medio de un pequeño arco sobre la alfombra de putt; cámara baja; Carpi habla a cámara en mismo living, Carpi a cámara. El producto es exactamente el de la imagen 3."

---
## Voces de la segunda tanda (21/12)
- **Reel 12:** voz `337421dc-0fae-40e9-981c-df71d29ccdb6`, 22,4 s → video de **24 s**.
- **Reel 13:** la voz original (18028a13) inventó frases en el medio. Usar la recortada, ya subida:
  `5da92e21-b57b-4f8f-a56d-da4ddeeee99a` (audio), 12,7 s → video de **14 s**. También se quitó "Te dura el doble" (no hay un dato que lo respalde).
