# LG S60TR para Home Assistant

Version de respaldo: 0.1.0-s60tr.1 (2026-11-29). El manifest conserva 0.1.0.
Base: https://github.com/dynamite-bud/lg-us60tr/commit/ad552e990fe3df14f7de0eb240434d7114d41fa0
Licencia MIT. Ver LICENSE para este repositorio y LICENSE.upstream para el componente original.

## Cambios locales
- const.py: RFCOMM canal 6 primero, con 2 y 1 como respaldo. Nombre y modelo S60TR.
- core/state.py: 0xC3 confirma Optical / HDMI ARC. Se conserva 0xD0.

## Restauracion
1. Copiar custom_components/lg_us60tr a /config/custom_components/ y reiniciar Core.
2. Si es una instalacion nueva, emparejar la barra por Bluetooth clasico en HAOS y marcarla de confianza en BlueZ.
3. En HA, agregar la integracion LG US60TR Soundbar con la direccion Bluetooth de la barra.

Verificado en HA Core 2026.11.3 con HAOS en Proxmox, adaptador Intel AX211 y LG S60TR.
Se verificaron lectura de estado, cambio de volumen y seleccion de Optical / HDMI ARC.
Otros comandos no se validaron exhaustivamente. El ZIP contiene solo el componente y su documentacion.
Para actualizar, revisar primero s60tr.patch. Una actualizacion directa puede reemplazar las dos adaptaciones.
