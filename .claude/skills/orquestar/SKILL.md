---
name: orquestar
description: Cómo repartir el trabajo entre modelos para gastar menos del límite de uso sin perder calidad. Usala en cada rutina y en toda tarea que lleve leer muchos archivos o escribir bastante código o datos.
---
# Orquestar

El agente principal (Opus) piensa, decide y revisa. El trabajo pesado lo hacen modelos más económicos:

| Quién | Modelo | Para qué |
|---|---|---|
| Agente principal | Opus | Plan, criterio de producto, precios, textos que ve el cliente, elegir y mirar imágenes, revisar, commit, publicar |
| `implementador` | Sonnet | Escribir código, fichas, planes y scripts con el plan ya decidido |
| `Explore` | Haiku | Leer y buscar en muchos archivos, resumir registros largos |
| `vigilador` | Haiku | Controlar workflows, calendario, fallas y avisos de ML al empezar cada rutina |

## Cuándo delegar
- **Sí:** más de unos 5 archivos para leer, más de unas 40 líneas para escribir, o lo mismo repetido en muchos productos.
- **No:** un cambio chico o algo que ya está en contexto. Cada subagente arranca de cero, y explicarle cuesta más que hacerlo.
- De a uno o dos a la vez. Nunca una tanda grande de subagentes en paralelo: eso gasta más, no menos.

## Cómo
1. Armá el plan: qué archivos, qué cambia, qué reglas de `AGENTE.md` aplican y cómo se comprueba.
2. Pasale al subagente todo eso en el pedido: no ve esta conversación.
3. Revisá el resultado (`git diff`, imágenes) antes del commit. El que responde por la calidad es el agente principal.

Si estos agentes no aparecen en la lista, copialos con `mkdir -p ~/.claude/agents && cp .claude/agents/*.md ~/.claude/agents/`,
o usá un subagente general con `model: sonnet` o `model: haiku`.
