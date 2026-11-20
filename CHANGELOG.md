# Historial

## 2026-11-20 · G02c, salida remota con nxlink

Lanzada con `nxlink -s`, la sonda envía su línea JSON al PC y vuelve sola a hbmenu. Se corrigió un fatal 2168-0002 al salir: stdout y stderr seguían apuntando a un socket cuyo dispositivo ya se había eliminado. La causa se localizó con el crash report simbolizado, y el arreglo se verificó en hardware. [E07](docs/EXPERIMENTOS.md) · [Incidencia](docs/troubleshooting/nxlink-stdio-fatal-2168-0002.md)

## 2026-11-20 · G02b en portátil

Primera ejecución en Switch 1. El NRO de E05 se lanzó con nxlink en modo portátil y mostró 14 comprobaciones y cero fallos, el mismo resultado que en Windows. **+** volvió a hbmenu. El dock se pospuso a la fase gráfica. [E06](docs/EXPERIMENTOS.md) · [Lanzamiento remoto](docs/testing/lanzamiento-remoto.md)

## 2026-11-20 · G02a, NRO sintético

Compilación cruzada de la sonda ABI a `abi_probe.nro` en un contenedor devkitA64 fijado por digest. Hash `bfccc891…0d7bf9`, sin avisos, reproducible byte a byte en la misma ruta. La ejecución en consola está pendiente (G02b). [E05](docs/EXPERIMENTOS.md)

## 2026-11-20 · Relevo de planificación

Plan de ingeniería, auditoría de fuentes fijadas y primer sprint con encargos para agentes económicos. Se registraron una sonda de escritorio de 14 comprobaciones, la ejecución de dos funciones emitidas por MH4UltimateDC y diez pruebas upstream aprobadas. [Resultados y límites](docs/EXPERIMENTOS.md)
