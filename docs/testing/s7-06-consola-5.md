# S7-06, sesión de consola 5: `0084` y el *shader* genérico en zonas nuevas

Estado: **hecha** (2 de diciembre, F8; [E137](../EXPERIMENTOS.md)). Esta guía se escribió después de la sesión, para que quede la línea y lo que se midió. El director no vio negros al entrar a zonas nuevas y no encontró tirones exagerados. Eligió dejar el respaldo encendido por defecto (`0085`).

La sesión tenía dos preguntas:

1. **¿`0084` enciende la pantalla ancha sola con `--layout single`?** Sí: sale la línea por defecto, y la de arriba se dibuja a 424×240.
2. **¿El *shader* genérico que ya existe (`MH4N_PIPELINE_FALLBACK`) quita los negros de la caché fría?** Los negros vienen de un dibujo que se saltea mientras su *pipeline* se compila. El diagnóstico está en el SPRINT, en la entrada del 2 de diciembre.

## Qué hay que tener

- **El NRO**, `artifacts/S7-06f-20261202/view/send/dekopon-game.nro`. Empieza por `344d36a8…`, lleva `0075` a `0084` y es privado.
- **La GPU a 460,8 MHz con sys-clk**.
- **El *hotspot* encendido** durante la sesión y apagado después. Sin `--shots`.
- **Una zona que el director nunca haya visitado** con este NRO, porque la caché tiene que estar fría ahí.

## La corrida F8 (~10 min)

**Arranque en frío** (HOME, **X**, **Cerrar**, **R**, **Y**). Hay que entrar a una cacería, recorrer varias zonas nuevas y fijarse en los negros, los tirones y el audio. Se envía desde `artifacts/S7-06f-20261202/view/send/`:

```
--fresh-user switch/mh4g/native/playbase switch/mh4g/native/user-h switch/mh4g/native/game --code static --user switch/mh4g/native/user-h --frames 36000 --observable switch/mh4g/native/g1/observable.txt --play --view --pipeline-dir switch/mh4g/native/cache --audio-print 600 --scale 3 --env MH4N_GPU_COUNTERS=60 --env MH4N_PIPELINE_FALLBACK=8 --layout single --set 0:single_screen=on
```

## Qué se mide

| Qué | Dónde | Contra qué |
|---|---|---|
| Dibujos salteados y claves nuevas | La línea `Pipelines: N s after the start, the last 20 s: ...` | W2 de la [sesión 3](s7-06-consola-3.md) |
| GPU por cuadro (mediana, p95, p99) y segundos por debajo de 25 cuadros/s | Las líneas `view: t=...` | W2 |
| El audio | `dsp_dry` en las líneas `view:` | W2 |
| Negros, tirones, cortes | Lo que ve el director | — |

## El resultado (E137)

- **Dibujos salteados por tramo de 20 s:** 335, 124, 34 y 2. En W2 eran entre 6000 y 18000.
- **La GPU por cuadro:**
  - mediana: 20,0 ms (W2: 18,9);
  - p95: 32,1 ms (W2: 25,5);
  - p99: 189 ms (W2: 30,1).
- **Segundos por debajo de 25 cuadros/s:** 29, contra 5 en W2.
- **El peor cuadro:** 927 ms, al entrar a una zona.
- **El audio:** no cambia.

El respaldo cambia los negros por tirones cortos, y el director los acepta.

## Privacidad (PLAN §18)

Nada de aquí lleva datos del juego. Los registros y la carpeta de la caché de *pipelines* se derivan del juego. Se quedan en `artifacts/` y en la SD.
