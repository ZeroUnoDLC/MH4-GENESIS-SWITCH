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
5. Al salir de la app, hbmenu vuelve a la lista normal. El netloader **no** se reactiva solo, así que hay que pulsar Y antes de cada envío. El netloader también guarda el NRO recibido en la SD, y queda en la lista de hbmenu para lanzarlo a mano.

## Encontrar la IP de la consola

La IP puede cambiar entre conexiones, también dentro del hotspot. Conviene buscarla en cada sesión por la MAC de la consola. En la consola está en Configuración de la consola → Internet → Estado de la conexión, y también en la pantalla del netloader. Desde el PC, `arp -a` la muestra junto a la MAC después de cualquier tráfico. Si no aparece, un barrido de ping llena la tabla. En Git Bash, para la subred por defecto del hotspot de Windows:

```bash
for i in $(seq 2 254); do ping -n 1 -w 300 192.168.137.$i >/dev/null 2>&1 & done; wait; arp -a
```

## Hotspot de Windows

Si no queda ningún dispositivo conectado, por ejemplo mientras la consola se reinicia, Windows apaga el hotspot pasados unos minutos. La consola vuelve entonces a otra red guardada. Para evitarlo, desactivar el ahorro de energía en la página del hotspot. Antes de cada sesión, comprobar que el PC tiene la dirección `192.168.137.1` y que la consola está conectada a la red del hotspot.

## Si la app se cuelga o crashea

Conservar el ELF de cada NRO que se prueba. Para leer y simbolizar el informe de Atmosphère, seguir la [incidencia de E07](../troubleshooting/nxlink-stdio-fatal-2168-0002.md).
