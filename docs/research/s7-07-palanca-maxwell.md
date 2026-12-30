# S7-07: la palanca Maxwell para 3× (el *driver* y el compilador)

Estudio de sólo lectura del 9 de diciembre de 2026. Revisión `63868c5`, 4u-native `cd1b36ed`, NXVK `a5841f80`. No hubo cambios de código ni corridas en la consola.

Marcas: **[V]** verificado contra el código o los registros; **[I]** inferido; **[P]** predicción, sin medir.

## Resumen

| Pregunta | Respuesta |
|---|---|
| ¿Qué es? | Bajar el costo por píxel a 3× aprovechando mejor la GPU de la Switch (Maxwell GM20B): qué hacen el *driver* (NXVK) y su compilador (NAK) con nuestros *shaders*. **No es ingeniería inversa:** nouveau y deko3d ya documentaron Maxwell |
| ¿En qué se diferencia de lo que hacemos hoy? | Hoy recortamos **qué** le pedimos a la GPU: pases, copias, memoria, CPU. Esta palanca cambia **cómo** la GPU ejecuta lo mismo. Mismos dibujos y misma imagen, o casi; menos ciclos por píxel y menos píxeles sombreados que quedan tapados |
| ¿Cuánto podría ganar? | [P] 3–6 ms de los ~30 ms de GPU del campo a 3×; en el mejor caso, 8–10 |
| ¿3× a 60 en portátil? | [P] Improbable. Pide el mejor caso de cada palanca, sin suavizado, y que la CPU también entre (§5) |
| ¿Qué va primero? | **M0 y M1:** leer NXVK y medir la escena. Sin eso, el resto es una hipótesis |

## 1. Hoy y con la palanca Maxwell

```
            HOY                                   CON LA PALANCA MAXWELL
            ───                                   ──────────────────────
  estado de la PICA de cada dibujo         estado de la PICA de cada dibujo
              │                                        │
  generator.cpp: GLSL, todo en fp32         generator.cpp: GLSL, el TEV en fp16 (M2)
              │                                        │
  glslang → SPIR-V                          glslang → SPIR-V
              │                                        │
  NAK → código de Maxwell                   NAK → código de Maxwell
  (no sabemos cuántas instrucciones)        (medido en M1; parcheado si hace falta, M4)
              │                                        │
  GPU GM20B a 460,8 MHz                     GPU GM20B a 460,8 MHz
  · el TEV al ritmo de fp32                 · el TEV al ritmo doble de fp16
  · píxeles con discard o gl_FragDepth:     · menos píxeles tapados sombreados (M3)
    se sombrean aunque queden tapados
  · ZCULL y compresión: sin verificar       · ZCULL y compresión, si faltan (M4)
              │                                        │
  escena ~22 ms + suavizado ~3,8            escena ~16–19 ms [P] + suavizado
  + enderezar ~1,3 (campo a 3×)             + enderezar
```

El edificio, la GPU, es el mismo. Lo que cambia es cómo se aprovecha.

## 2. Lo que sabemos

- **[V] El punto de partida.** En el campo a 3× con suavizado, la GPU va en 30,1–30,3 ms por cuadro y el juego en 30,8–31,3 cuadros/s (E191, sin sondas). En la aldea a 3×: 22,5–23,1 ms y 39 cuadros/s. En la entrada al campo la GPU sube a 32–33 ms (E181).
- **[V] El reparto en el campo a 3×** (sesión 11): escena 22,2 ms, suavizado 3,8 y enderezar 1,3.
- **[V] La escena depende del sombreado por píxel, no de la memoria.**
  - Crece ×2,07 cuando los píxeles crecen ×2,25 (sesión 11).
  - Con la memoria un 20 % más rápida, la escena baja sólo un 2 % (E173).
- **[V] El *driver* de la consola** es NVK de Mesa 26.2.2 (`a5841f80`) con el compilador NAK, y anuncia `VK_KHR_shader_float16_int8` y `VK_EXT_attachment_feedback_loop_layout` (S6-10, `artifacts/S6-10-20261128/console-1.log`, líneas 98, 127 y 218). El bit `shaderFloat16` no está en ese volcado.
- **[V] El generador de 4u-native ya evita lo obvio** (`native/src/gpu/fragment/generator.cpp`):
  - el recorte en modo Include va por el rectángulo del dibujo, sin `discard` (`:467-475`);
  - una profundidad identidad no escribe `gl_FragDepth` (`:459-465`).
- **[V] Lo que queda con `discard` o con `gl_FragDepth`:**
  - con `discard`: la prueba de alfa (`:681-683`) y el recorte en modo Exclude;
  - con `gl_FragDepth`: las profundidades que no son la identidad;
  - el *ubershader*, el respaldo mientras se compila una clave, escribe las dos cosas siempre.

  El propio código avisa (`:460`, `:469`) que esos *shaders* pierden la prueba de profundidad temprana.
- **[I] La GM20B hace FP16 empaquetado al doble del ritmo de FP32**, según la especificación pública de la Tegra X1. No se verificó que NAK genere esas instrucciones para SM53.
- **[I] ZCULL y la compresión:** no se sabe si NXVK los programa en la GM20B. La fuente no se leyó porque Docker estaba apagado.
- **Lo que falta:** no hay contadores de hardware de Maxwell en homebrew, ni Nsight ni RenderDoc en la consola. Todo se decide con A/B y marcas de tiempo.

## 3. Paquetes de trabajo

Cada paquete se puede asignar por separado. Los que no dependen de nada (M0, M1 y M6) pueden arrancar ya.

| ID | Qué | Depende de | Dónde y tamaño | Criterio de aceptación |
|---|---|---|---|---|
| **M0** | **Leer NXVK**, sólo lectura, en `/work/nxvk` del volumen `mh4g-g03` ([receta](../platform/dekopon-nxvk.md)). Cinco preguntas: (a) ¿NAK genera FP16 empaquetado (`HADD2`, `HMUL2`, `HFMA2`) para SM50/53? (b) ¿con qué condición enciende `shaderFloat16`? (c) ¿programa ZCULL? (d) ¿pide páginas comprimibles para los *targets*? (e) ¿qué decide la profundidad temprana o tardía ante `discard` y `gl_FragDepth`? | Nada | PC · chico | Una tabla en `docs/platform/` con fichero y línea para cada respuesta |
| **M1** | **Medir la escena.** Sondas apagadas por defecto:<br>• las estadísticas de NAK (instrucciones, registros, *warps* por SM, *spills*) de los ~10 *pipelines* que cubren más píxeles;<br>• el tiempo por *target* o por grupo de dibujos dentro de la escena;<br>• el censo de dibujos y píxeles con `discard`, con `gl_FragDepth` o del *ubershader*, con consultas de oclusión precisas;<br>• el bit `shaderFloat16` en la línea de arranque | Nada; va en paralelo con M0 | PC y una sesión de consola · mediano | La tabla "a dónde van los ~22 ms de la escena", en la aldea y en el campo a 3×. El costo de las sondas se mide aparte, y los cuadros/s salen de una corrida sin sondas (E189) |
| **M2** | **El TEV en FP16.** El generador escribe los combinadores del TEV en `f16`, detrás de un interruptor apagado por defecto | M0 (a) y (b) | PC y consola · mediano | Menos GPU de escena en un A/B en la consola. La imagen no va a ser idéntica bit a bit: se miden en la PC la diferencia máxima y los píxeles distintos, y decide el director |
| **M3** | **Menos píxeles tapados sombreados,** sólo si el censo de M1 dice que pesan. De más barato a más caro:<br>• más casos sin `discard` ni `gl_FragDepth` cuando el estado prueba que el resultado es el mismo;<br>• que el *ubershader* no aparezca al jugar, con la caché precalentada;<br>• ZCULL, en M4 | M1 | PC y consola · mediano a grande | Menos píxeles sombreados en el censo y menos GPU de escena, con la misma imagen |
| **M4** | **Parchear NXVK y NAK:** ZCULL, compresión, o FP16 para SM53 si falta | M0 y M1 | PC y consola · grande | A/B en la consola con la misma imagen; cada cambio con su interruptor. Los cambios a Mesa siguen su licencia ([PLAN §18](../PLAN.md)) |
| **M5** | **FSR 1 en FP16.** FSR 1 de AMD trae versiones de media precisión de EASU y RCAS [I: falta ver si el puerto las tiene]. Hoy FSR a 2× cuesta ~6,1 ms (E189) | M0 (b) | PC y consola · chico a mediano | Menos GPU de FSR a 2× en la consola, con la imagen comparada contra FSR en fp32 |
| **M6** | **E81 en la consola.** El [mapa de S7-05](s7-05-mejoras-gpu-nativo.md) la daba por imposible de probar porque lavapipe no trae la extensión, pero la consola sí la anuncia [V] | Nada | PC y consola · mediano | El criterio de la §3.5 del mapa |

## 4. Cómo convive con las otras palancas

- **La CPU** (bloque 14: el candado de la memoria, el de `ComposeDraw`, el frente): son ficheros distintos y no chocan. Pero para 60 la CPU también tiene que entrar (§5).
- **E85 y E59**, las mejoras de GPU del híbrido que el nativo todavía no tiene, tocan `generator.cpp` y la iluminación, igual que M2 y M3. Hay dos formas de trabajar:
  - un solo dueño de `generator.cpp` por vez;
  - o en orden: primero E85 y después M2, porque E85 saca el redondeo por etapa y M2 cambia el tipo de esos mismos valores.
- **El suavizado, enderezar y FSR** son pases de pantalla completa. Si FP16 rinde, M5 puede compartir ese trabajo.
- **Las reglas de siempre:**
  - cada cambio detrás de un interruptor, apagado hasta que lo confirme la consola;
  - los cuadros/s, de una corrida sin sondas;
  - la misma imagen en las puertas, o decide el director;
  - el código del juego y los registros quedan privados.

## 5. Predicción [P]

Supuestos: el campo a 3× con suavizado, en portátil a 460,8 MHz, partiendo de los 30,2 ms de GPU de E191.

**Cada palanca por separado.** Las ganancias no se suman tal cual: con menos píxeles, FP16 tiene menos que ahorrar.

| Palanca | Ganancia [P] | De qué depende |
|---|---|---|
| E85 y E59 (no son Maxwell) | 2–5 ms | En el híbrido daban −4 y −2,7 a −5,5 ms. El nativo ya hace parte de ese trabajo |
| El TEV en FP16 (M2) | 1–3 ms | Qué parte de la escena es aritmética del TEV. Sin medir; se supone 20–35 % |
| Menos píxeles tapados (M3, M4) | 0–4 ms | El censo de M1 |
| Ajustar lo que genera NAK | 0–3 ms | Si NAK genera entre 0 y 15 % más de lo necesario |
| La compresión (M4) | 0–1 ms | E173 dice que la escena no depende de la memoria. Algo en el suavizado y en enderezar |
| E81 en la consola (M6) | 0–1,5 ms | En el híbrido daba −2,4; el nativo ya alterna dos imágenes |

**Escenarios.** Total de Maxwell: realista 3–6 ms, optimista 8–10 ms.

| Escenario (campo a 3×) | GPU por cuadro [P] | Cuadros/s, límite de la GPU [P] |
|---|---|---|
| Hoy | 30,2 ms [V] | ~31 [V] |
| Con E85 y E59 | 25–28 ms | 36–40 |
| Más Maxwell realista | 19–25 ms | 40–52 |
| Más Maxwell realista, sin suavizado | 15–21 ms | 47–60 |
| Más Maxwell optimista | 15–20 ms | 50–60 |
| Más Maxwell optimista, sin suavizado | 11–16 ms | 60 |
| **Lo que pide 60** | **≤ 16,7 ms en cada cuadro** | 60 |

**Lectura de la tabla:**

- **3× a 30 parejos:** muy probable sólo con E85 y E59. Maxwell da margen.
- **3× a 40–50:** realista con Maxwell.
- **3× a 60 parejos en portátil: improbable.** Hay tres razones:
  1. Pide el extremo bueno de los escenarios. 60 parejos quiere decir que **el peor cuadro** baje de 16,7 ms, no la mediana. La entrada al campo va 2–3 ms por encima de la mediana (E181), así que la mediana tendría que quedar cerca de 14 ms.
  2. La CPU también tiene que entrar. A 2× en el campo, el *renderer* ya está al límite (59,6 cuadros/s, E191). Su costo depende de los dibujos, no de los píxeles [I]. La aldea a 60 nunca se midió.
  3. Los cuadros duran exactamente 2 o 3 VBlanks (E114–E120): un cuadro que se pasa cae a 30, no a 55.
- **En dock sí sería posible.** La GPU va a 768 MHz, ×1,67. Con la eficiencia de E79 (de 307 a 460,8 MHz, la GPU bajó de 49 a 34 ms), 3× hoy quedaría en ~19 ms, y con la palanca, debajo de 16,7.
- **"Que parezca 3× a 60" en portátil:** el camino más probable es 2× con FSR en FP16 (M5). Hoy: 14,1 ms de escena a 2× más 6,1 de FSR, 20,2 ms y 45 cuadros/s (E189). Si FSR baja a ~3 ms, quedaría en ~17 ms, cerca de 60. La imagen es mejor que 2× pero no llega a 3× (E154).

## Fuentes

- Del repositorio: [EXPERIMENTOS](../EXPERIMENTOS.md) (E79, E114–E120, E154, E173, E181, E189, E191), [SPRINT-07](../roadmap/SPRINT-07.md), [mapa de S7-05](s7-05-mejoras-gpu-nativo.md), [opción B](s7-06-motor-dibujo-opcion-b.md), [costo por vértice y estadísticas de NAK](s4-02-costo-por-vertice.md), [NXVK](../platform/dekopon-nxvk.md), [PLAN §7.3 y §18](../PLAN.md).
- Código: `upstream/4u-native/mh4n/native/src/gpu/fragment/generator.cpp` (`cd1b36ed`).
- Registros: `artifacts/S6-10-20261128/console-1.log` (el volcado de Vulkan de la consola).
- De la web: [deko3d](https://github.com/devkitPro/deko3d), [NXVK](https://github.com/PalindromicBreadLoaf/nxvk/tree/switch/switch), [Hardware de Switch](https://switchbrew.org/wiki/Hardware).
