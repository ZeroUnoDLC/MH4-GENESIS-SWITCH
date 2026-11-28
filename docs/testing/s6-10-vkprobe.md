# S6-10: lo que NXVK le da a plume, medido en la consola

NRO de prueba de [ADR-005](../decisions/ADR-005-port-runtime-nativo-horizon.md): `mh4n_vkprobe` de `native` (`4115c4e`) con NXVK enlazado de forma estática. Imprime por `nxlink` los valores que la fila "Vulkan" de [native en Horizon](../research/native-en-horizon.md) deja como **Pendiente**. **Compilado en la PC; no se ejecutó nada en la consola.** El protocolo de la sesión (qué hace el director, en qué orden va con S6-06) está en [s6-06-sonda-arena.md](s6-06-sonda-arena.md); aquí sólo lo propio de este NRO.

## Compilación

Receta de `tools/s6_native.sh`, etapa `vkprobe` (parches `0020`–`0023`; necesita `prepare` hecho y el volumen `mh4g-g03` con NXVK compilado):

```bash
W=$(pwd -W); IMG=mh4g-nxvk:a5841f80; A=artifacts/S6-10-20261128; mkdir -p "$A"
MSYS_NO_PATHCONV=1 docker run --rm -e JOBS=8 -v mh4g-s6:/work -v "$W/tools:/tools:ro" \
  --mount type=volume,src=mh4g-g03,dst=/nxvk,volume-subpath=nxvk,readonly \
  -v "$W/$A:/out" $IMG bash /tools/s6_native.sh vkprobe
```

Salida: `artifacts/S6-10-20261128/mh4n_vkprobe.nro` y su copia `send/dekopon-game.nro` (el único nombre con que se envía un NRO a la consola), más `SHA256SUMS` y el registro. 15 194 309 B (el ELF, 38 MB), SHA-256 `5eba6b1af09e56c6f6877a8a7d645639c6d9023ea4778ed4549241807bab1e96`; es el NRO con el registro en `sdmc:/switch/dekopon/`. El enlace trae `libnvk.a` entera y las 17 bibliotecas de soporte, en el orden de Dekopon; el ELF no define `dlopen`.

## Cómo lanzarlo

Con la consola en `hbmenu` y la red del protocolo de S6-06, el agente corre en segundo plano y sin límite de tiempo:

```bash
nxlink -a <IP> -s send/dekopon-game.nro
```

La pantalla queda **negra**: no se presenta ningún cuadro. El programa termina solo al acabar las tres partes (segundos). Si queda colgado, HOME (o mantener HOME y cerrar el software). Copia del texto en `sdmc:/switch/dekopon/mh4g-vkprobe.log`, la carpeta de Dekopon que ya existe en la SD: se sobrescribe en cada ejecución y no deja nada en la raíz. Cada línea se vacía al escribirla, así que un cuelgue conserva lo anterior.

## Qué imprime

Tres partes, en este orden (la más arriesgada va al final):

| Parte | Contenido |
|---|---|
| `==== dump ====` | Líneas `clave: valor`: `instance.extension`, `device[0].extension`, `device[0].feature.<nombre>` (los de `native`, `robustness2.nullDescriptor`, interlock, `presentWait`, `presentId`), `limit.*`, `memory.*`, `format.<NOMBRE>` con los bits y su lectura, `queue[i]` con banderas y `present_to_vi`, `surface.*` y un bloque `summary.*`. |
| `==== table ====` | La tabla propia de `mh4n_vkprobe`: cada rasgo que `native` pide, "yes", "no (fallback: …)" o "unknown". |
| `==== rhi ====` | plume sobre NXVK con la superficie VI: las líneas `rhi <campo>: <valor>` de la máscara de capacidades (`rhi masked`), `rhi extension: …`, `rhi driver: …` (avisos y errores del controlador al crear el dispositivo) y `rhi queue_family_index`. |

Muestra del formato esperado (los valores son de ejemplo, no medidos):

```
==== dump ====
instance.api_version: 1.3.xxx
device[0].extension_count: NN
device[0].feature.vertexPipelineStoresAndAtomics: yes
device[0].feature.robustness2.nullDescriptor: yes|no|n/a (its extension is absent)
device[0].format.D24_UNORM_S8_UINT: optimal=0x... [SAMPLED|...|DEPTH_STENCIL_ATT|...] linear=0x... buffer=0x...
device[0].queue[0]: flags=0x... [GRAPHICS|COMPUTE|TRANSFER] count=N ... present_to_vi=yes
device[0].summary.D24_UNORM_S8_UINT: depth_stencil_attachment=yes sampled=yes
==== dump exit status 0 ====
==== rhi ====
rhi d24s8: true
rhi masked: none
```

## Cómo leerlo contra la tabla

Filas "Vulkan" de [native en Horizon](../research/native-en-horizon.md), pendientes → línea que las responde (todas `device[0].summary.*`):

| Pendiente | Línea | Qué decide |
|---|---|---|
| D24S8 | `summary.D24_UNORM_S8_UINT`, `summary.D32_SFLOAT_S8_UINT` (y `rhi d24s8`) | `depth_stencil_attachment=yes sampled=yes` en D24S8: `native` lo usa tal cual; si no, `ChooseFormat` lo cambia a D32S8 (el D32S8 debe decir `yes`). |
| `nullDescriptor` | `summary.robustness2_nullDescriptor` | `yes`: el backend puede habilitarla (la toma sólo si el dispositivo la ofrece, `device.cpp:362-365`). `no (… ABSENT)` o `no`: el renderer no puede contar con descriptores nulos; es un dato para S6-12. |
| *Interlock* (se espera ausente) | `summary.fragment_shader_interlock` | `ABSENT` confirma lo supuesto: la sombra usa `imageAtomicCompSwap`; `rhi interlock: false`. |
| Familias de cola | `summary.queue_families_graphics_compute_transfer_and_present_to_vi` | Debe listar al menos un índice: el selector de `native` (`device.cpp:205-220`) exige gráfica + cómputo + transferencia **y** presentar. `none` bloquea a plume en la Switch. |
| `present_wait` | `summary.present_wait`, `summary.present_id`, `rhi present_wait` | Extensión y característica `yes`: la presentación se mide con el WSI. `ABSENT`: el pacing es del anfitrión. |
| `VK_GOOGLE_display_timing` | `summary.google_display_timing` | `present` o `ABSENT`. |
| Exigencias del dispositivo | `summary.required_by_native` | `fragmentStoresAndAtomics` y `vertexPipelineStoresAndAtomics` deben ser `yes` (`device.cpp:374-375`). |

Más: `summary.requested_by_native` (geometryShader, logicOp, shaderClipDistance, samplerAnisotropy, imageCubeArray, textureCompressionBC: lo que falte, `native` lo apaga en su máscara), `summary.api_version`, `summary.present_modes` y `surface.*`.

Si `rhi` termina con estado 3, el primer mensaje de `rhi driver:` o de la salida de error es la causa (extensión requerida que falta, ninguna cola que presente, característica obligatoria `no`). Eso es un resultado, no un fallo de la prueba.

## Qué no cubre

- No crea una cadena de intercambio ni presenta: eso es lo que prueba `nvk_vi_swapchain` de NXVK; aquí sólo se comprueba que plume crea su dispositivo sobre la superficie VI.
- `--rhi` no necesitó glslang ni los módulos del renderer: usa sólo `gpu/backend/core` y `plume`. Los *shaders* y la tubería (`shader`, glslang en ejecución) siguen sin compilarse.
- Tres instancias de Vulkan seguidas (el volcado, la tabla y plume) en un mismo proceso con NXVK no se habían probado; si una falla al crear la segunda, es un dato sobre NXVK y las partes anteriores ya están impresas.
- Los tiempos (creación del dispositivo, pila de `std::thread`) no se miden aquí.
