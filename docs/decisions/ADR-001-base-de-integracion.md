# ADR 001 · Base de integración para Switch 1

**Estado:** propuesta para el director técnico. El sprint autoriza ensayos reversibles para comparar las rutas. La elección del runtime de producción sigue abierta.

**Contexto.** MH4UltimateDC main dispone de un backend recompilado comprobable en PC. Dekopon ya aporta una plataforma Switch con Vulkan/NXVK, audio y controles. MH4UltimateDC native dispone de un runtime independiente en desarrollo que incorpora supuestos distintos de memoria y plataforma.

**Propuesta.** Usar el runner de PC como referencia funcional. En la primera integración conservar un único kernel de Dekopon, registrar código sintético de forma estática y sustituir sólo el ejecutor. Comparar con la ruta directa de native mediante el mismo programa, el mismo guion de servicios y una medida de memoria en hardware. La decisión evita invertir el primer sprint en un nuevo renderizador y mantiene un camino para retirar el core genérico.

**Alternativas.** Optimizar Dekopon puro entrega un control físico, aunque conserva su CPU emulada. Portar native desde el primer día podría acortar la independencia si caben su reserva plana de 4 GiB virtuales y su renderizador. Rehacer kernel, audio y GPU en paralelo quitaría la referencia que permite localizar la primera divergencia.

**Revisión.** Al cerrar G06 y G07, comparar fallbacks, salida por hilo, arranque, memoria física y virtual, cambios necesarios y tiempo de diagnóstico. La decisión del director debe indicar la rama elegida y el experimento que podría hacerla cambiar. [Evidencia de MH4UltimateDC](../research/mh4ultimatedc.md) · [Evidencia de Dekopon](../research/dekopon-azahar.md)
