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
4. Registrar lo que muestra la pantalla. La opción `-s` deja nxlink escuchando la salida estándar en el puerto TCP 28771 del PC. Sólo sirve si la app llama a `socketInitializeDefault()` y `nxlinkStdio()`; la sonda actual no lo hace. La primera vez puede aparecer una regla del firewall de Windows para esa conexión entrante.
5. Al salir de la app, hbmenu vuelve a la lista normal. El netloader **no** se reactiva solo, así que hay que pulsar Y antes de cada envío.

## Encontrar la IP de la consola

En la consola: Configuración de la consola → Internet → Estado de la conexión. También aparece en la pantalla del netloader. Desde el PC, después de cualquier tráfico, `arp -a` muestra la IP junto a la MAC de la consola.
