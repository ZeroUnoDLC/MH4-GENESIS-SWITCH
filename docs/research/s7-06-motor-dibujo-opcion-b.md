# S7-06: el sistema de dibujo de MH4U y la opción B (un *renderer* a nivel motor)

Estudio de sólo lectura del 4 de diciembre. No hubo cambios de código ni corridas en la consola. Responde a la decisión C del director: optimizar el traductor (opción 1) después del menú, y medir en paralelo cuánto costaría la opción B. La opción B es engancharse al sistema de dibujo del motor (MT Framework Mobile) y dibujar directo en Vulkan, en lugar de traducir la GPU de la 3DS (PICA200) dibujo por dibujo.

Marcas: **[V]** verificado contra el código o los registros; **[I]** inferido.

## Resumen

| | Resultado |
|---|---|
| ¿Hay un punto único donde engancharse? | **Sí** [V]: el ejecutor de paquetes del hilo de dibujo, `sLtRender::execute` (`0x00bfa7ec`, USA v1.3.0), ve un objeto por dibujo |
| ¿Alcanza con engancharse ahí? | **No.** Esos objetos apuntan a recursos con forma de PICA, y nadie documentó cómo se traducen al estado de la GPU |
| ¿B se ahorra traducir los materiales? | **No** [I, confianza media-alta]: los materiales y *shaders* del juego están escritos como programas y estado de la PICA. Evitarlo obliga a reescribir a mano cada variante |
| Tamaño de B completo | **XL, meses**, subsistema por subsistema [I] |
| Recomendación | **Opción 1 primero.** B, si alguna vez, como híbrido angosto sobre la interfaz 2D |

## 1. El camino del dibujo [V, confianza alta]

Leído en el código del juego (USA v1.3.0; la copia es privada y no se citó nada de ella):

- **Quién arma el cuadro:**
  - `sLtRender::buildFrame` (`0x00bf5a4c`) llama a `sCamera::draw` (`0x00aee5d4`) por cada pantalla;
  - `sCamera::draw` prepara la vista (`0x00af084c`) y la escena con sus matrices y planos de recorte, en `cDraw::setScene` (`0x005e040c`) y `cDraw::setViewport` (`0x005e294c`).
- **Quién la manda a la GPU:** las unidades graban paquetes, y el hilo de dibujo los ejecuta en `sLtRender::execute`.
  - El tipo de cada paquete sale de los bits 27..24 de su primera palabra, y una tabla de 14 entradas lo despacha.
  - El estudio ubica esa tabla en `0x00bfa98c`; `widescreen.md` de MH4UltimateDC dice `0x00bfa93c`, que según el estudio es código. **La diferencia está sin resolver.**
- **Los dibujos son los tipos 0, 1 y 13.**
  - Cada uno fija el destino y la vista (`0xbf8400`) y llama a tres funciones (`0xbf6314`, `0xbf7300`, `0xbf6108`). Por lo que hacen parecen el *shader* y el material, la entrada de vértices y las texturas con el estado [I], pero no tienen nombre.
  - Después escriben registros de la PICA en el búfer de comandos.
- **Las clases** (registro de MH4UltimateDC): `nDraw::Material` con ~24 subclases, `nDraw::CommandCache`, `InputLayout`, `Texture`, los búferes de vértices e índices, y los estados de mezcla, profundidad, rasterizado y muestreo.
- **Lo que falta encontrar:**
  - quién produce los paquetes;
  - las tres funciones sin nombre;
  - los métodos de dibujo de `uModel`, `uActorModel` y `uStage`;
  - `nDraw::Material::bind`;
  - la subida de la paleta de huesos;
  - las tablas de métodos de las 992 clases.

## 2. Materiales y *shaders*

- **Los *shaders* del juego** están en un paquete de programas de la PICA. El *runtime* compila 45 programas de geometría a C, y deja 47 al intérprete [V].
- **Los materiales** son familias Std, Toon, Outline, Shadow y Constant, con variantes de mapas, luz, niebla, sombra y huesos [V]. Combinadas, explican probablemente los ~3355 *pipelines* de la lista [I].
- **Los formatos públicos** (wiki de mhff, rModel y rMaterial) tienen la mayoría de los campos en «desconocido» y no mencionan la PICA [V].

## 3. Los huesos y el camino por la CPU

- **Los huesos se aplican en el programa de vértices de la PICA**, no en la CPU del juego [I, confianza media]. Los modelos animados ya van por la GPU.
- **Un dibujo va por la CPU** cuando usa el *shader* de geometría de la PICA, cuando es inmediato, o cuando el ensamblador de primitivas no lo acepta (`cpuvertex/cpu_vertex.h`) [V].
- **Casi todos los dibujos por la CPU son la interfaz 2D de la pantalla de abajo** [V, E131]. Con la pantalla de abajo oculta, bajan de ~350 a ~39 por cuadro, y su CPU de 3,7 a 0,6 ms.

**Corrección del agente sobre el estudio:** el estudio supone que la pantalla de abajo se muestra en la Switch. **Con la configuración por defecto (`--layout single`), sus dibujos ya se dejan afuera**. Lo dice la línea `gpu bottom 1x: off (… its draws are left out already)` de las corridas de la [sesión 14](../testing/s7-06-consola-14.md). Por eso, pasar a la GPU los dibujos con *shader* de geometría **rinde poco en la Switch hoy**: del orden de 0,6 ms. Rendiría más con las dos pantallas o en pantallas cargadas de interfaz, como la lista de misiones (~7 ms).

**Corrección del 5 de diciembre ([E165](../EXPERIMENTOS.md)), a la corrección de arriba:** los ~0,6 ms valen para la aldea, no para el campo.
- **En el campo**, con la pantalla de abajo oculta, siguen pasando por la CPU ~80–100 dibujos por cuadro, y todos usan el *shader* de geometría. Cuestan **3,6–5,2 ms por cuadro** (`cpu_us`, medido con la CPU a 1785 MHz).
- **El intérprete de PICA** corre ahí 54–79 mil pasos por cuadro, contra 0,6–2 mil en la aldea. Esos pasos son de programas sin compilar: según E111, `0066` deja sin compilar 47, los que tienen bucles o saltos. Cuánto de los 3,6–5,2 ms es el intérprete y cuánto el resto del camino de la CPU (los vértices y la geometría) no está medido.
- **Qué cambia:** compilar esos programas, o llevar esos dibujos a la GPU, sí rinde en el campo. El primer bloque de la opción 1 empieza por compilarlos.

## 4. Los demás subsistemas

| Subsistema | Qué se sabe | Dificultad a nivel motor |
|---|---|---|
| Interfaz 2D (rLayout, uLayout) | Bien: el camino, ganchos, archivos documentados; falta la matriz de proyección | La más fácil |
| rGUI | En parte | Media |
| Filtros de pantalla (14 `uFilter`) | Bien: direcciones y tablas en `screen-filters.md` | Fácil a media |
| Modelos 3D (uModel, uActorModel, uStage) | Poco: las clases, no sus métodos de dibujo | Difícil |
| Partículas y efectos (22 tipos de generador) | Sólo nombres | Difícil |
| Sombras | Sólo nombres | Media a difícil |
| Terreno, pasto, agua | Sólo nombres | Difícil a muy difícil |

## 5. Lo que sirve para la opción 1

- **Las propuestas 1 a 4 de [s7-05-cpu-renderer.md](s7-05-cpu-renderer.md)** estiman ~2,9 a 3,9 ms de los ~31 ms del hilo:
  - las búsquedas de texturas en mapas ordenados;
  - una sola pasada por las listas de índices;
  - el intérprete de la lista GX;
  - memorizar las claves de *shader*: `MakeVertexShaderConfig` con `Hash`, y el atajo al último *pipeline* que hoy llega tarde.
- **El mismo documento** mide `compose_us` en 6,6 ms en la consola (10× la PC), una parte de eso es el *driver* (NXVK), y ≥13 % del hilo en la PC es *lavapipe*. **El costo de hablar con el *driver* es candidato fuerte**: menos llamadas a Vulkan, y grabar comandos en paralelo en el núcleo libre.
- **Los *shaders* de geometría en la GPU:** en la aldea valen la pena sólo para las dos pantallas o las pantallas de interfaz; en el campo cuestan 3,6–5,2 ms por cuadro (ver las dos correcciones de la sección 3).

## 6. Qué falta antes de una opción B

- Una traza por dibujo que una paquete, material y *shader*, para ver la mezcla real por familia en la aldea y en una cacería.
- Los nombres y cuerpos de las funciones sin nombre, y las tablas de métodos de las clases.
- Una forma de capturar la GPU o depurar en la PC.
- Un histograma en la consola de dibujos por familia.

## Fuentes

- Del repositorio:
  - `upstream/MH4UltimateDC/docs/research/` (`mt-classes.md`, `widescreen.md`, `screen-filters.md`, `second-screen.md`, `system-services.md`) y `config/` (`mt_classes.tsv`, `symbols.txt`, `hooks.txt`);
  - `upstream/4u-native/mh4n/`: `port/src/hooks.cpp`, `game_addr.h`, `native/src/gpu/cpuvertex/cpu_vertex.h`, `tools/pica_native.py`;
  - [s7-05-cpu-renderer.md](s7-05-cpu-renderer.md), [s4-02-costo-por-vertice.md](s4-02-costo-por-vertice.md);
  - [EXPERIMENTOS.md](../EXPERIMENTOS.md): E108, E109, E124, E131, E161.
- De la web:
  - [mhff, MH4U rModel](https://github.com/svanheulen/mhff/wiki/MH4U-rModel-Format);
  - [mhff, MH4U rMaterial](https://github.com/svanheulen/mhff/wiki/MH4U-rMaterial-Format);
  - [RT64](https://github.com/rt64/rt64): Zelda64Recomp traduce listas de dibujo, como nuestro traductor; no es un *renderer* a nivel motor.
- **Lo privado** (se leyó localmente; no se copió nada): el código del juego y el `pica_native.c` generado, en los volúmenes de Docker.
