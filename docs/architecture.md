# Arquitectura de LG S60TR Soundbar

La integración `lg_us60tr` controla la barra localmente mediante el **perfil de puerto serie (SPP)** sobre Bluetooth clásico. Usa BlueZ para descubrir y emparejar dispositivos, y un socket RFCOMM de Linux para intercambiar tramas con la barra.

## Componentes

```mermaid
flowchart TD
    UI["Asistente y entidades de Home Assistant"]
    SETUP["bluetooth_setup.py"]
    COORD["coordinator.py"]
    LIB["bluetooth-classic y dbus-fast"]
    BLUEZ["BlueZ"]
    CLIENT["core/client.py y core/protocol.py"]
    SOCKET["core/linux.py · socket RFCOMM"]
    BAR["LG S60TR"]

    UI --> SETUP
    UI --> COORD
    COORD -->|presencia| SETUP
    SETUP --> LIB --> BLUEZ
    COORD -->|estado y comandos| CLIENT --> SOCKET --> BAR
    BLUEZ -->|búsqueda y emparejamiento BR/EDR| BAR
```

| Componente | Responsabilidad |
| --- | --- |
| [`config_flow.py`](../custom_components/lg_us60tr/config_flow.py) | Ofrece la lista de barras detectadas y la opción de escribir la MAC. Conserva la identificación de entradas por MAC y evita duplicados. Crea la entrada después de una prueba de control satisfactoria. |
| [`bluetooth_setup.py`](../custom_components/lg_us60tr/bluetooth_setup.py) | Usa `bluetooth-classic` para el escaneo BR/EDR y la consulta de presencia. Usa `dbus-fast` para preferir el transporte clásico cuando BlueZ lo permite y registrar un agente temporal de emparejamiento para la barra elegida. |
| [`coordinator.py`](../custom_components/lg_us60tr/coordinator.py) | Serializa las operaciones, ejecuta el trabajo bloqueante de RFCOMM fuera del bucle de Home Assistant y distribuye el estado a las entidades. |
| [`core/`](../custom_components/lg_us60tr/core/) | Abre el socket nativo de Linux, inicia la sesión, codifica y lee tramas, y espera confirmaciones de la barra. |

## Configuración inicial

```mermaid
sequenceDiagram
    participant HA as Asistente de Home Assistant
    participant B as BlueZ
    participant S as LG S60TR
    HA->>B: Buscar por Bluetooth clásico
    B-->>HA: Barras visibles y dispositivos emparejados
    Note over HA: Elegir una barra o ingresar su MAC
    opt La barra todavía no está emparejada
        HA->>B: Registrar el agente temporal y solicitar el emparejamiento
        B->>S: Emparejar por BR/EDR
    end
    HA->>B: Marcar el dispositivo como confiable
    HA->>S: Abrir RFCOMM y consultar el estado
    S-->>HA: Responder al protocolo de control
    Note over HA: Cerrar la sesión de prueba y guardar la entrada
```

Se reutiliza el vínculo si BlueZ ya conoce la barra como emparejada. El agente temporal se registra con capacidad `KeyboardDisplay` y se retira al terminar. Si falla la conexión de prueba, el asistente permite reintentar. También se puede emparejar desde la consola y volver al asistente. [Emparejamiento manual](../README.md#emparejamiento-manual)

## Sesión y estado

- Una **entrada bajo demanda** intenta abrir RFCOMM al cargar si BlueZ detecta la barra encendida. Después abre el canal cuando se activa **Connected** o se ejecuta un comando del reproductor. Mientras el canal está cerrado, el coordinador consulta la presencia con una búsqueda BR/EDR aproximadamente cada **60 segundos**, con hasta **5 segundos** de espera de respuesta.
- Con la sesión abierta, un hilo lector procesa los cambios que llegan de la barra. El coordinador también vuelve a consultar el estado cada **30 segundos**. Apagar **Connected** cierra el canal y permite que otra aplicación lo use.
- Una **entrada anterior a la v0.2.0** conserva la reconexión automática al iniciar Core. Si se libera el canal con **Connected**, la reconexión automática se pausa durante esa sesión de Home Assistant.
- Al abrir RFCOMM, algunas barras pueden saltar a Bluetooth. El cliente intenta restaurar la entrada cuando captura una entrada inicial conocida y luego observa ese salto. Si la primera entrada que recibió ya era Bluetooth, no tiene una entrada anterior confirmada para restaurar.

## Particularidades verificadas de la S60TR

- La unidad probada anuncia el puerto serie en **RFCOMM 6**. El transporte intenta **6, 2 y 1**, en ese orden. El canal no se resuelve por SDP durante cada conexión.
- La selección de **Optical / HDMI ARC** se envía con `0xDF`. La S60TR probada responde con `0xC3`. El decodificador también conserva `0xD0`, usado en el proyecto base.
- El control se verificó en una S60TR con un Intel AX211 asignado por USB a HAOS en Proxmox. Se comprobaron la lectura de estado, el volumen y el cambio a ARC. El asistente automático de la v0.2.0 se verificó con pruebas simuladas. Queda pendiente completar desde cero ese asistente con una barra física.

## Referencias

- [Arquitectura de ha-lg-soundbar-bluetooth v1.0.2](https://github.com/jeverley/ha-lg-soundbar-bluetooth/blob/v1.0.2/docs/architecture.md), referencia para el descubrimiento, emparejamiento y manejo de sesiones.
- [bluetooth-classic](https://github.com/jeverley/bluetooth-classic), biblioteca de descubrimiento y acceso a BlueZ.
- [Protocolo del proyecto base lg-us60tr](https://github.com/dynamite-bud/lg-us60tr/blob/ad552e990fe3df14f7de0eb240434d7114d41fa0/docs/PROTOCOL.md).
