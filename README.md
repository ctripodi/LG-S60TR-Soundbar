# LG S60TR para Home Assistant

Integración personalizada para controlar una barra **LG S60TR** desde Home Assistant por **Bluetooth clásico (RFCOMM/SPP)**. El control funciona de forma local y no necesita una cuenta de LG ni mantener ThinQ abierta.

[Descargar la última release](https://github.com/ctripodi/LG-S60TR-Soundbar/releases/latest)

## Compatibilidad y estado

El protocolo de control se probó con una **LG S60TR**, **Home Assistant Core 2026.11.3** sobre **Home Assistant OS** en una VM de **Proxmox**, y un adaptador **Intel AX211** asignado a la VM por USB. Se verificaron el emparejamiento, la lectura de estado, el cambio de volumen y la selección de **Optical / HDMI ARC** desde Home Assistant.

| Entidad | Funciones |
| --- | --- |
| Reproductor multimedia | Volumen 0–100, silencio, selección de entrada y modo de sonido |
| Woofer level | Nivel del subwoofer, de −15 a +6 |
| Center level | Nivel del canal central, de −6 a +6 |
| Rear level | Nivel de los canales traseros, de −6 a +6 |
| Night mode | Interruptor de modo nocturno |
| Connected | Abre o libera la conexión de control Bluetooth |

Home Assistant leyó el modo de sonido y los niveles de los parlantes. La escritura de esos ajustes y la selección de las demás entradas requieren pruebas adicionales en la S60TR. El menú hereda opciones de otros modelos, entre ellas **HDMI In**. Para el puerto HDMI ARC de la S60TR, usá **Optical / HDMI ARC**. [Especificaciones de LG](https://gscs-manual.lge.com/PNZ/S60TRUSv4/English/content24.html)

## Instalación

### Home Assistant Marketplace

[![Open marketplace repository on my HA](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=ctripodi&repository=LG-S60TR-Soundbar&category=integration)

1. En Home Assistant **2026.11 o posterior**, abrí el botón y elegí tu instancia. Aceptá agregar el repositorio personalizado si Marketplace te lo pide. Para este paso, tu instancia tiene que estar conectada a GitHub.
2. En la ficha **LG S60TR Soundbar**, seleccioná **Instalar**. Si Marketplace te pide reiniciar Core, hacelo.
3. Seguí los pasos de [configuración desde Home Assistant](#configuración-desde-home-assistant). Si ya tenés esta integración configurada, conservá la entrada existente.

También podés agregar manualmente el repositorio `https://github.com/ctripodi/LG-S60TR-Soundbar` desde **Configuración → Marketplace**, con la categoría **Integración**. [Documentación oficial de Marketplace](https://www.home-assistant.io/integrations/marketplace)

El botón de silencio lleva el volumen a 0. Al desactivarlo, recupera el nivel previo durante la misma ejecución de Core. Si no hay un nivel guardado, vuelve a 1. El deslizador y la acción `media_player.volume_set` siguen disponibles.

**Prueba en Home Assistant con la v0.2.3.** Con la barra física, mute bajó el volumen de **6 % a 0 %** y al desactivarlo volvió al **6 %**. En la tarjeta nativa, **−** bajó de 6 % a 0 % y **+** subió de 0 % a 5 %. Finalmente, `media_player.volume_set` devolvió la barra al **6 %** original.

## Requisitos

- **Home Assistant sobre Linux**. Se verificó el protocolo con **Core 2026.11.3** en Home Assistant OS. El acceso directo mediante el botón usa **Marketplace**, disponible desde **2026.11**.
- **BlueZ y un adaptador Bluetooth Classic (BR/EDR)** local en el equipo que ejecuta Home Assistant. En una VM, asigná el adaptador a la máquina invitada. Un proxy ESPHome retransmite BLE y no puede abrir el canal RFCOMM de esta barra.
- **Acceso al bus D-Bus de sistema**. En Home Assistant Container, el host Linux debe ejecutar BlueZ y compartir el socket D-Bus con el contenedor. Confirmá desde el sistema que ejecuta Home Assistant que `bluetoothctl list` muestra el adaptador. [Requisitos Bluetooth de Home Assistant](https://www.home-assistant.io/integrations/bluetooth/#requirements-for-linux-systems)
- La **barra encendida**, al alcance del adaptador. Para el primer emparejamiento, activá el modo Bluetooth en la barra. Si el escaneo falla, podés ingresar la MAC o usar el emparejamiento manual.

### Si usás Proxmox

1. En el nodo Proxmox, ejecutá `lsusb` e identificá el adaptador Bluetooth. El AX211 de la instalación probada figuraba como `8087:0033`.
2. En el hardware de la VM de HAOS, agregá el adaptador como **USB Device**. En la instalación probada funcionó **Use USB Port** con el puerto físico del adaptador. Identificá el puerto en tu propio nodo.
3. En la consola de HAOS, ejecutá `bluetoothctl list` y `bluetoothctl show`. Antes de seguir, verificá que aparezca el controlador local y que indique `Powered: yes`.

## Configuración desde Home Assistant

1. Encendé la barra. Si aún no está emparejada, pulsá el botón Bluetooth del control hasta que los dos LED parpadeen en blanco. Cerrá ThinQ si está conectada a la barra. [Manual de LG](https://gscs-manual.lge.com/PNZ/COV37836329/English/content23.html)
2. En **Configuración → Dispositivos y servicios → Añadir integración**, buscá **LG S60TR Soundbar** e iniciá la búsqueda.
3. Elegí la barra en la lista o escribí su dirección Bluetooth. Home Assistant intenta emparejarla si hace falta, la marca de confianza y verifica la sesión RFCOMM antes de guardarla.
4. En el dispositivo, activá **Connected** para dejar abierto el canal de control. También podés abrirlo con una acción del reproductor, por ejemplo, seleccionando **Optical / HDMI ARC**.

Desde la v0.2.2, al cargar la integración se intenta abrir el canal automáticamente si la primera comprobación de presencia detecta la barra. Si la barra está apagada, la sesión queda cerrada. Las configuraciones bajo demanda buscan la barra aproximadamente una vez por minuto mientras el canal está cerrado. La búsqueda no abre RFCOMM. Los controles de niveles y modo nocturno requieren la sesión abierta. Si desactivás **Connected**, se libera el canal sin apagar la barra. Al abrir el canal, la integración intenta restaurar la entrada si detecta que la conexión la movió a Bluetooth. Las entradas existentes conservan su reconexión anterior al iniciar Core.

## Emparejamiento manual

Usá este procedimiento si BlueZ no completa el emparejamiento desde Home Assistant. Después de emparejar, volvé al flujo de configuración y elegí la barra o ingresá su dirección.

1. Encendé la barra y pulsá el botón de emparejamiento Bluetooth del control remoto. Los dos LED parpadean en blanco. Si ThinQ está conectada desde el teléfono, cerrala durante la prueba. [Manual de LG](https://gscs-manual.lge.com/PNZ/COV37836329/English/content23.html)
2. Desde la consola del sistema de Home Assistant, abrí `bluetoothctl` y ejecutá estos comandos. Esperá a que aparezca **LG S60TR(XX)** y anotá su dirección.

   ```text
   power on
   agent KeyboardDisplay
   default-agent
   scan bredr
   ```

3. Reemplazá `XX:XX:XX:XX:XX:XX` por esa dirección y ejecutá estos comandos. Si BlueZ pide confirmar el emparejamiento, hacelo antes de seguir con `trust`.

   ```text
   bearer XX:XX:XX:XX:XX:XX bredr
   pair XX:XX:XX:XX:XX:XX
   trust XX:XX:XX:XX:XX:XX
   scan off
   info XX:XX:XX:XX:XX:XX
   quit
   ```

4. En la salida de `info`, verificá `Trusted: yes` y `BREDR.Paired: yes`. Si aparece `BREDR.Bonded`, verificá que también indique `yes`. El emparejamiento debe seguir guardado después de que se cierre la conexión.

La integración abre el canal de control cuando lo necesita. Para el uso normal, omití `bluetoothctl connect`, que puede intentar abrir también perfiles de audio.

## Instalación con HACS en versiones anteriores

1. Abrí **HACS → ⋮ → Repositorios personalizados**.
2. Agregá `https://github.com/ctripodi/LG-S60TR-Soundbar` con la categoría **Integración**.
3. Buscá **LG S60TR Soundbar**, descargala y reiniciá Home Assistant Core.
4. Seguí los pasos de [configuración desde Home Assistant](#configuración-desde-home-assistant).

HACS y la instalación manual usan el mismo dominio, `lg_us60tr`. Si ya tenés configurada esta adaptación, descargala sobre la copia manual y conservá la entrada existente. Si instalaste el componente original, ambos repositorios administran la misma carpeta, así que dejá solo este repositorio en HACS.

En HACS, agregá la integración como repositorio personalizado. [Cómo agregar repositorios personalizados](https://www.hacs.xyz/docs/faq/custom_repositories/)

## Instalación manual

1. Descargá y extraé el ZIP de la versión. Copiá la carpeta `custom_components/lg_us60tr` del ZIP a `/config/custom_components/`. El manifiesto debe quedar en `/config/custom_components/lg_us60tr/manifest.json`.
2. Reiniciá **Home Assistant Core**.
3. Seguí los pasos de [configuración desde Home Assistant](#configuración-desde-home-assistant).

## Solución de problemas

| Síntoma | Qué revisar |
| --- | --- |
| `bluetoothctl list` no muestra ningún controlador | En Proxmox, revisá que el USB esté asignado a la VM y que HAOS lo enumere. Si el adaptador aparece en el nodo pero falla al inicializar en HAOS, probá la asignación por puerto físico y revisá el registro del kernel. |
| HA muestra un anuncio BLE, pero falla el emparejamiento | Poné la barra en modo de emparejamiento y buscala con `scan bredr`. Usá `bearer … bredr` antes de `pair` para elegir el transporte clásico. |
| La integración devuelve `Connection refused` | Confirmá el vínculo BR/EDR, que la barra esté encendida y que otra app no esté usando el canal de control. En la S60TR probada, SDP anuncia **Serial Port** en el canal **6**. |
| ARC cambia en la barra pero HA reporta un timeout | Verificá que la copia instalada incluya el código de confirmación `0xC3` en `core/state.py` y que Core se haya reiniciado después de copiarla. |
| La entidad aparece como no disponible | Revisá **Configuración → Sistema → Registros** y buscá `custom_components.lg_us60tr`. Antes de compartir un diagnóstico, ocultá las direcciones Bluetooth. |

## Arquitectura

[Cómo la integración descubre, empareja y controla la S60TR](docs/architecture.md)

## Procedencia y actualizaciones

Esta adaptación parte de [dynamite-bud/lg-us60tr en la revisión `ad552e9`](https://github.com/dynamite-bud/lg-us60tr/commit/ad552e990fe3df14f7de0eb240434d7114d41fa0). El [parche reproducible](s60tr.patch) contiene los cambios locales:

- Prioriza el canal RFCOMM **6** y conserva los canales **2** y **1** como respaldo.
- Identifica el dispositivo como **LG S60TR**.
- Reconoce `0xC3` como confirmación de **Optical / HDMI ARC** y conserva `0xD0`.

La etiqueta `v0.1.0-s60tr.1` identifica esta adaptación. La versión `0.2.0` añade búsqueda, emparejamiento y control de la sesión desde Home Assistant. La experiencia de configuración se basa en [jeverley/ha-lg-soundbar-bluetooth](https://github.com/jeverley/ha-lg-soundbar-bluetooth/tree/1d7b4fe2f7c9a89fc1b2ca52c63d9aeafcfce450) y usa su biblioteca [bluetooth-classic](https://github.com/jeverley/bluetooth-classic) para hablar con BlueZ. Antes de actualizar desde el proyecto original, revisá el parche para conservar los cambios de la S60TR.

[Licencia MIT de este repositorio](LICENSE) · [Licencia MIT del componente original](LICENSE.upstream)
