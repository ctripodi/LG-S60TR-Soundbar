# LG S60TR para Home Assistant

Integración personalizada para controlar una barra **LG S60TR** desde Home Assistant por **Bluetooth clásico (RFCOMM/SPP)**. El control funciona de forma local y no necesita una cuenta de LG ni mantener ThinQ abierta.

[Descargar la versión verificada v0.1.0-s60tr.1](https://github.com/ctripodi/LG-S60TR-Soundbar/archive/refs/tags/v0.1.0-s60tr.1.zip)

## Compatibilidad y estado

La versión se probó con una **LG S60TR**, **Home Assistant Core 2026.11.3** sobre **Home Assistant OS** en una VM de **Proxmox**, y un adaptador **Intel AX211** asignado a la VM por USB. Se verificaron el emparejamiento, la lectura de estado, el cambio de volumen y la selección de **Optical / HDMI ARC** desde Home Assistant.

| Entidad | Funciones |
| --- | --- |
| Reproductor multimedia | Volumen 0–100, selección de entrada y modo de sonido |
| Woofer level | Nivel del subwoofer, de −15 a +6 |
| Center level | Nivel del canal central, de −6 a +6 |
| Rear level | Nivel de los canales traseros, de −6 a +6 |
| Night mode | Interruptor de modo nocturno |

Home Assistant leyó el modo de sonido y los niveles de los parlantes. La escritura de esos ajustes y la selección de las demás entradas requieren pruebas adicionales en la S60TR. El menú hereda opciones de otros modelos, entre ellas **HDMI In**. Para el puerto HDMI ARC de la S60TR, usá **Optical / HDMI ARC**. [Especificaciones de LG](https://gscs-manual.lge.com/PNZ/S60TRUSv4/English/content24.html)

## Requisitos

- Home Assistant en Linux, con acceso a un adaptador Bluetooth que admita **BR/EDR**. La versión de Core verificada es **2026.11.3**.
- BlueZ con acceso al adaptador. Comprobalo con `bluetoothctl list` desde el sistema que ejecuta Home Assistant.
- Acceso a la consola de ese sistema para emparejar la barra, y acceso de escritura a la carpeta de configuración de Home Assistant.

La detección de la barra en el monitor Bluetooth de HA puede venir de un anuncio BLE. El control necesita que el adaptador local pueda abrir una conexión RFCOMM.

### Si usás Proxmox

1. En el nodo Proxmox, ejecutá `lsusb` e identificá el adaptador Bluetooth. El AX211 de la instalación probada figuraba como `8087:0033`.
2. En el hardware de la VM de HAOS, agregá el adaptador como **USB Device**. En la instalación probada funcionó **Use USB Port** con el puerto físico del adaptador. Identificá el puerto en tu propio nodo.
3. En la consola de HAOS, ejecutá `bluetoothctl list` y `bluetoothctl show`. Antes de seguir, verificá que aparezca el controlador local y que indique `Powered: yes`.

## Emparejamiento con la barra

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

## Instalación con HACS

1. Abrí **HACS → ⋮ → Repositorios personalizados**.
2. Agregá `https://github.com/ctripodi/LG-S60TR-Soundbar` con la categoría **Integración**.
3. Buscá **LG S60TR Soundbar**, descargala y reiniciá Home Assistant Core.
4. Si todavía hace falta, [emparejá la barra](#emparejamiento-con-la-barra). Luego agregá **LG S60TR Soundbar** en **Configuración → Dispositivos y servicios** e ingresá su dirección Bluetooth.

HACS y la instalación manual usan el mismo dominio, `lg_us60tr`. Si ya tenés configurada esta adaptación, descargala sobre la copia manual y conservá la entrada existente. Si instalaste el componente original, ambos repositorios administran la misma carpeta, así que dejá solo este repositorio en HACS.

La integración se distribuye como repositorio personalizado. [Cómo agregar repositorios personalizados](https://www.hacs.xyz/docs/faq/custom_repositories/)

## Instalación manual

1. Descargá y extraé el ZIP de la versión. Copiá la carpeta `custom_components/lg_us60tr` del ZIP a `/config/custom_components/`. El manifiesto debe quedar en `/config/custom_components/lg_us60tr/manifest.json`.
2. Reiniciá **Home Assistant Core**.
3. En **Configuración → Dispositivos y servicios → Añadir integración**, buscá **LG S60TR Soundbar** (o **LG US60TR Soundbar** en el ZIP histórico) e ingresá la dirección Bluetooth anotada. El dispositivo aparecerá como **LG S60TR Soundbar**.
4. Abrí el dispositivo y probá leer el volumen. Para usar el audio del televisor por ARC, elegí **Optical / HDMI ARC** en el selector de fuente.

## Solución de problemas

| Síntoma | Qué revisar |
| --- | --- |
| `bluetoothctl list` no muestra ningún controlador | En Proxmox, revisá que el USB esté asignado a la VM y que HAOS lo enumere. Si el adaptador aparece en el nodo pero falla al inicializar en HAOS, probá la asignación por puerto físico y revisá el registro del kernel. |
| HA muestra un anuncio BLE, pero falla el emparejamiento | Poné la barra en modo de emparejamiento y buscala con `scan bredr`. Usá `bearer … bredr` antes de `pair` para elegir el transporte clásico. |
| La integración devuelve `Connection refused` | Confirmá el vínculo BR/EDR, que la barra esté encendida y que otra app no esté usando el canal de control. En la S60TR probada, SDP anuncia **Serial Port** en el canal **6**. |
| ARC cambia en la barra pero HA reporta un timeout | Verificá que la copia instalada incluya el código de confirmación `0xC3` en `core/state.py` y que Core se haya reiniciado después de copiarla. |
| La entidad aparece como no disponible | Revisá **Configuración → Sistema → Registros** y buscá `custom_components.lg_us60tr`. Antes de compartir un diagnóstico, ocultá las direcciones Bluetooth. |

## Procedencia y actualizaciones

Esta adaptación parte de [dynamite-bud/lg-us60tr en la revisión `ad552e9`](https://github.com/dynamite-bud/lg-us60tr/commit/ad552e990fe3df14f7de0eb240434d7114d41fa0). El [parche reproducible](s60tr.patch) contiene los cambios locales:

- Prioriza el canal RFCOMM **6** y conserva los canales **2** y **1** como respaldo.
- Identifica el dispositivo como **LG S60TR**.
- Reconoce `0xC3` como confirmación de **Optical / HDMI ARC** y conserva `0xD0`.

La etiqueta `v0.1.0-s60tr.1` identifica esta adaptación. La versión `0.1.1` añade el empaquetado para HACS y conserva el protocolo de la versión probada. Antes de actualizar desde el proyecto original, revisá el parche para conservar los cambios de la S60TR.

[Licencia MIT de este repositorio](LICENSE) · [Licencia MIT del componente original](LICENSE.upstream)
