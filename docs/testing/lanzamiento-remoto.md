# Lanzamiento remoto con nxlink

Protocolo para enviar un NRO desde el PC y ejecutarlo en Switch 1 sin mover la tarjeta SD. Se verificó en E06. Lo necesitan G02b y las pruebas físicas posteriores.

## Requisitos

- Consola con Atmosphère y hbmenu, con el bloqueo de servidores de Nintendo configurado **en la consola**, por ejemplo con el archivo `hosts` de dns.mitm. Así el bloqueo se aplica en cualquier red. Si el bloqueo depende del router o del DNS de una red concreta, no conectar la consola a otra red.
- `nxlink` en el PC. Viene con switch-tools, dentro de devkitPro. En Windows está en `C:\devkitPro\tools\bin\nxlink.exe`. El devkitPro nativo sólo se usa para nxlink: los NRO que van al registro se compilan en el contenedor fijado de E05.
- PC y consola deben verse en la red local. Comprobarlo con `ping`. Si el router aísla los clientes Wi-Fi, ver la [incidencia](../troubleshooting/nxlink-aislamiento-wifi.md).

## Pasos

1. Comprobar el hash del NRO con `sha256sum` y compararlo con el registro.
2. En la consola, abrir hbmenu y pulsar **Y**. Aparece `Waiting for nxlink to connect...` junto a la IP y el puerto 28280.
3. En el PC: `nxlink -a <IP_DE_LA_CONSOLA> -r 5 <archivo.nro>`. Esperar `Sending <archivo>, <n> bytes`, el recuento comprimido y el código de salida 0. El porcentaje que imprime es la proporción comprimida, no un envío parcial.
4. Con `-s`, nxlink queda escuchando en el puerto TCP 28771 del PC y muestra lo que la app escribe en stdout y stderr. La sonda lo admite desde G02c: imprime la línea JSON en el PC y vuelve sola a hbmenu. Al terminar, nxlink imprime `exiting ...` y `socket error 0x0 on poll`, que es el cierre normal (código 0). La primera vez puede aparecer el firewall de Windows pidiendo permitir la conexión entrante.
5. Al salir de la app, hbmenu vuelve a la lista normal. El netloader **no** se reactiva solo, así que hay que pulsar Y antes de cada envío. El netloader también guarda el NRO recibido en la SD, en `sdmc:/switch/<nombre>.nro`, y queda en la lista de hbmenu para lanzarlo a mano. Si se envía otra vez con el mismo nombre, lo sobrescribe y no ocupa espacio extra. Con `-p <ruta>` se puede elegir otra ruta, pero hbmenu no crea carpetas: si no existe, muestra `open: err=2` / `No such file or directory` y nxlink termina en un segundo sin enviar nada ni imprimir error (S2-06).

## Encontrar la IP de la consola

La IP puede cambiar entre conexiones, también dentro del hotspot. Conviene buscarla en cada sesión por la MAC de la consola. En la consola está en Configuración de la consola → Internet → Estado de la conexión, y también en la pantalla del netloader.

En el hotspot de Windows, `arp -a` muestra las entradas de los clientes como **estáticas**: siguen ahí aunque la consola se haya desconectado. Una MAC en la tabla no prueba que la consola esté conectada. Primero hay que hacer un barrido y después quedarse sólo con la IP que responde al ping. En Git Bash, para la subred por defecto del hotspot, poniendo la MAC de la consola en minúsculas y con guiones:

```bash
MAC=<mac-de-la-consola>
for i in $(seq 2 254); do ping -n 1 -w 400 192.168.137.$i >/dev/null 2>&1 & done; wait
for c in $(arp -a | grep -i "$MAC" | grep -o "192\.168\.137\.[0-9]*"); do
  ping -n 1 -w 1500 "$c" | grep -q "TTL=" && { echo "$c"; break; }
done
```

Con `-a`, nxlink intenta la conexión una sola vez. `-r` no lo hace esperar a que el netloader se active, así que cada envío necesita su propia Y y su propio comando.

## Hotspot de Windows

Si no queda ningún dispositivo conectado, por ejemplo mientras la consola se reinicia, Windows apaga el hotspot pasados unos minutos. La consola vuelve entonces a otra red guardada. Para evitarlo, desactivar el ahorro de energía en la página del hotspot. Si la consola entra en reposo, también puede volver a otra red guardada. Antes de cada sesión, comprobar que el PC tiene la dirección `192.168.137.1`, que la página del hotspot muestra un dispositivo conectado y que la consola responde al ping.

## Si la app se cuelga o crashea

Conservar el ELF de cada NRO que se prueba. Para leer y simbolizar el informe de Atmosphère, seguir la [incidencia de E07](../troubleshooting/nxlink-stdio-fatal-2168-0002.md).
