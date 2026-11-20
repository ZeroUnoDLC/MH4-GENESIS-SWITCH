# nxlink no alcanza la consola: aislamiento de clientes Wi-Fi

**Síntoma (2026-11-20).** El PC y la consola estaban en la misma red Wi-Fi, con la misma banda, el mismo canal, la misma subred y la misma puerta de enlace. hbmenu esperaba en el netloader. Aun así:

- `ping <IP_CONSOLA>` respondía `Host de destino inaccesible` desde la propia IP del PC.
- `arp -a` mostraba el router, pero nunca la consola.
- `nxlink` sin `-a` respondía `No response from Switch!`. Con `-a <IP>` respondía `Connection to <IP> failed`.

**Diagnóstico.** `Host de destino inaccesible` desde la IP propia indica que ARP no resolvió la dirección: nadie contestó en la capa 2. El firewall de Windows y una VPN sin puerta de enlace por defecto no bloquean ARP. Como el PC y la consola alcanzaban el router, pero no podían verse entre sí, la causa más probable es el **aislamiento de clientes inalámbricos** (AP isolation) del router.

**Prueba que lo discrimina.** El PC crea su propia red con el hotspot móvil de Windows y la consola se conecta a ella. Con el router fuera del camino, el ping respondió y nxlink completó el envío (E06).

**Soluciones, de más limpia a más rápida.**

1. Desactivar el aislamiento de clientes en el router. Algunos routers del proveedor no exponen esa opción.
2. Conectar el PC al router por cable. Muchos routers sólo aíslan Wi-Fi contra Wi-Fi. No se ha probado en esta red.
3. Hotspot móvil de Windows. Compartir la conexión Wi-Fi, no la de una VPN. Usarlo sólo si el bloqueo de Nintendo vive en la consola: ver los requisitos de [lanzamiento remoto](../testing/lanzamiento-remoto.md).
