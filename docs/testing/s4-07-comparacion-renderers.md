# S4-07 · Comparar los *renderers* en la PC

**Para qué.** Saber si el *renderer* de 4u-native cuesta claramente menos que el de Azahar, la base de Dekopon, con la misma escena, resolución y GPU. Si Azahar cuesta 1,5× o más que 4u-native, se reabre la condición 2 de [ADR-001](../decisions/ADR-001-base-de-integracion.md). Si no, el híbrido queda confirmado ([sprint 5](../roadmap/SPRINT-05.md)).

**Qué se compara**, en la PC del director, sin la consola ni el *hotspot*:
- Azahar 2126.1.1, la versión que Dekopon declara como base (`azahar-windows-msvc-2126.1.1.zip`).
- 4u-native 1.0.2 (`cd1b36ed`, `MH4U-PC-1.0.2.zip`). Sólo se ejecuta: de su código no se copia nada.

**Qué se mide:** el tiempo de GPU por cuadro del juego, con PresentMon 2.6.0. Su columna `MsGPUBusy` cuenta el tiempo en que la GPU trabaja para ese programa, con cualquier API.

## Lo que ya está listo

En `artifacts/S4-07-pc/`, carpeta privada que git no versiona, cada descarga coincide con el SHA-256 que publica GitHub:

| Carpeta | Programa |
|---|---|
| `azahar-2126.1.1/azahar-windows-msvc-2126.1.1/` | `azahar.exe` |
| `4u-native-1.0.2/MH4U/` | `MH4U.exe` |
| `presentmon-2.6.0/` | `PresentMon-2.6.0-x64.exe` |

Los scripts:
- `tools/s407_capture.ps1` hace una captura de 60 s.
- `tools/s407_gpu.py` la analiza.

4u-native acepta la copia europea con la actualización 1.1.0, aunque su guía sólo nombra la USA 1.3.0. Su tabla de versiones la marca como soportada (`eur_v110`), y su `checks.h` la describe como el mismo programa que la USA 1.3.0, corrido unos bytes.

## Preparación del director (una vez)

**Antes que nada:** la PC del director es una laptop con dos GPU, una Intel UHD integrada y una RTX 5070 Laptop. Windows puede abrir los programas en la Intel, así que los dos tienen que correr en la RTX:
- **Configuración de Windows › Sistema › Pantalla › Gráficos:** agregar `azahar.exe` y `MH4U.exe` con **Alto rendimiento**.
- **En Azahar:** **Graphics › Physical device**, la RTX.
- **En 4u-native:** **F1 › GPU**, la RTX.
- **Energía:** el cargador enchufado y el modo de energía de Windows en el de máximo rendimiento.

Mientras 4u-native arma el código del juego, se puede hacer todo lo demás.

1. **Juego para 4u-native.**
   - Crear `artifacts\S4-07-pc\juego\`.
   - Copiar ahí el `.3ds` y el `.cia` de la actualización, los mismos que usa Dekopon.
2. **Código del juego de 4u-native.**
   - Abrir `MH4U.exe` y elegir la carpeta `juego`.
   - Pulsar **Build the game code on this PC** y después **Build**.
   - Tarda 10–40 min y la primera vez baja Python y Zig (~90 MB).
   - Mientras trabaja, no abrir Azahar: el armado usa todos los núcleos menos uno.
   - Lo que genera (`mh4u_code_native.dll`) es código del título, así que queda en esa carpeta.
3. **Partida para Azahar.**
   - Crear la carpeta `user` dentro de `azahar-windows-msvc-2126.1.1`.
   - Copiar ahí las carpetas `sdmc` y `nand` de `switch/dekopon/` de la SD de la Switch.
   - Con `user` al lado de `azahar.exe`, Azahar la usa y no toca la carpeta de AppData.
   - Esa `sdmc` ya trae la actualización instalada, así que Azahar sólo necesita el `.3ds`.
4. **Ajustes de Azahar.** En **Emulation › Configure › Graphics**:
   - **API:** Vulkan.
   - **Internal resolution:** 2×.
   - **Asynchronous shader compilation:** encendida.
   - Sin **Texture filter** y sin **Post-processing shader**.
   - Lo demás queda como viene, incluida la multiplicación exacta.
   - Se juega en pantalla completa (**View › Fullscreen**), con las dos pantallas.
5. **Ajustes de 4u-native**, con el código armado. En **F1**:
   - **System › Your game › Import save:** elegir la carpeta `user` de Azahar del paso 3.
   - **Graphics & Audio**, primero lo que queda apagado:
     - Low-end mode **Off**;
     - antialiasing apagado, porque Azahar no lo tiene;
     - Fast scaling apagado;
     - generación de cuadros apagada;
     - filtros de color, PS1 y Brick apagados;
     - Single-screen mode apagado, para que la pantalla táctil se dibuje al lado.
   - **Graphics & Audio**, lo que queda encendido o fijo:
     - sombras encendidas;
     - los filtros del juego encendidos: *bloom*, *motion blur*, *depth of field*, *radial blur* y *heat haze*;
     - **Effects** encendido;
     - **Upscale filter** en Smooth, no FSR 1.
   - **3D resolution:** el porcentaje que muestra **[2x]**.
   - **Frame rate limit** 30, **VSync** apagado y **Steady frame rate** apagado.

## Medición (~25 min)

Cerrar antes lo que use la GPU, como un navegador con video. Cada captura se hace así:
1. En el juego, quedate quieto en el lugar.
2. En una PowerShell abierta en la carpeta del proyecto, corré:

   ```
   powershell -ExecutionPolicy Bypass -File tools\s407_capture.ps1 <nombre>
   ```
3. Aceptá el permiso de administrador.
4. En los 15 s siguientes, hacé clic en la ventana del juego y no toques nada.
5. A los ~75 s suenan dos pitidos. La ventana dice cuántos cuadros vio y cuánto trabajó la GPU. Enter la cierra.

**En Azahar**, durante cada captura, anotá el número de **"App: N FPS"** de la barra de abajo: son los cuadros que dibuja el juego.

| # | Dónde | Resolución | Nombre en Azahar | Nombre en 4u-native |
|---|---|---|---|---|
| 1 | Aldea, recién cargada la partida, sin moverte | 2× | `azahar-aldea-2x` | `4un-aldea-2x` |
| 2 | El mismo lugar | 3× | `azahar-aldea-3x` | `4un-aldea-3x` |
| 3 | El mismo lugar | 6× | `azahar-aldea-6x` | `4un-aldea-6x` |
| 4 | Punto fijo del mapa grande | 2× | `azahar-fijo-2x` | `4un-fijo-2x` |
| 5 | El mismo lugar | 3× | `azahar-fijo-3x` | `4un-fijo-3x` |

Primero las cinco de Azahar y después las cinco de 4u-native. Al final, se repite la primera de Azahar como `azahar-aldea-2x-b`. Si difiere más de un 10 % de la primera, la laptop cambió de ritmo por temperatura y hay que repetir. La resolución se cambia en el mismo menú, sin moverse. Si 4u-native pide reiniciar, reiniciá y volvé al mismo lugar: la partida te deja donde aparece siempre. La captura a 6× existe porque una GPU de PC mucho más rápida que la X1 podría quedar casi ociosa a 2×, y entonces mandarían los costos fijos. A 6×, el costo por píxel pesa como en la consola.

**Al terminar:** pasale al agente los FPS de Azahar de cada captura.

## Análisis (agente)

```
python3 tools/s407_gpu.py --fps azahar-aldea-2x=30 --fps azahar-aldea-3x=30 … artifacts/S4-07-pc/capturas
```

Ms de GPU por cuadro del juego = ms de GPU ocupada por segundo ÷ cuadros del juego por segundo.
- **En 4u-native**, con el tope en 30 y sin generación de cuadros, cada cuadro presentado es un cuadro del juego.
- **En Azahar**, se presenta en cada VBlank de la 3DS, haya dibujado el juego o no, así que sus cuadros salen del contador "App".

El script empareja las capturas de la misma escena y resolución e imprime la proporción Azahar / 4u-native. El resultado va a [EXPERIMENTOS](../EXPERIMENTOS.md) sólo con números: sin nombres de archivos del juego ni rutas personales.

## Límites conocidos

- **La GPU de la PC no es la X1.** Lo que vale es la proporción entre los dos programas, no los milisegundos.
- **Azahar de PC es la base sin lo nuestro.** Multiplica con la regla de Azahar, no con `zero`. En las GPU que tienen baricéntricas evita el *geometry shader* a su manera, sin los vectores de E59. En la X1 el híbrido usa `zero` y vectores, así que una proporción cercana a 1,5 se mira con ese descuento.
- **4u-native presenta con OpenGL sobre Vulkan.** `MsGPUBusy` cuenta las dos APIs, porque mide por proceso.
- **NVIDIA:** las notas de 4u-native 1.0.2 dicen que todavía no se probó en esas GPU. Si falla en la RTX, se guarda su log (**F1 › System**) y se para.
- **Laptop con dos GPU:** si la pantalla está conectada a la Intel, cada cuadro se copia de la RTX a la Intel para mostrarse. Esa copia la pagan los dos programas por igual. Las GPU de laptop además cambian de reloj con la temperatura, y por eso se repite la primera captura al final.
- **Privacidad:** las copias del juego y de la partida, el código generado y los CSV quedan en `artifacts/`, que no se versiona.
