# Reto Final

Integración de una celda robotizada real con una planta simulada, un SCADA en Node-RED y visión de máquina.

[Proyecto interactivo](https://davidpirateque.github.io/Comunicaciones-Industriales-y-SCADA/Reto-Final/) · [Video](https://youtu.be/2btzGC-rByQ) · [Guía (PDF)](Guia.pdf) · [GRAFCET (PDF)](Grafcet.pdf)

![Gemelo digital del robot delta](imagenes/delta.jpg)

## Cómo funciona

1. Un robot delta con Raspberry Pi alimenta la celda y avisa por MQTT.
2. Los robots ABB IRB 140, Caín y Abel, se coordinan entre sí por sockets en RAPID.
3. El SCADA los supervisa por OPC UA, a través del ABB IoT Gateway, con las señales READY, START, BUSY y DONE.
4. La cámara reconoce el color de cada cubo. Según el color, el SCADA pide producto a la línea 1 o a la línea 2.
5. La planta de Factory IO corre con un programa Ladder en Studio 5000 Logix Emulate. Un puente MQTT la conecta con el SCADA.
6. RobotStudio reproduce la celda como gemelo digital, sincronizado con el sensor de la banda real.

El SCADA tiene seis pantallas, 14 alarmas según ISA-18.2 e históricos en SQLite. También responde por Telegram y por Google Assistant.

## Contenido

| Carpeta | Qué hay |
| --- | --- |
| [`node-red`](node-red) | Flujo del SCADA y puente hacia Factory IO |
| [`plc`](plc) | Programa ProyectoF (Studio 5000, versión 32) y escena de Factory IO |
| [`rapid`](rapid) | Módulos de los robots reales y virtuales, handshake con el SCADA |
| [`robotstudio`](robotstudio) | Estación de RobotStudio (Pack & Go) |
| [`vision`](vision) | Detección de piezas, gestos y rostros en Python |

## Puesta en marcha

1. Abra `plc/ProyectoF.ACD` en Studio 5000, descárguelo a Logix Emulate y conecte Factory IO con la escena de la misma carpeta.
2. Importe `node-red/scada.json` en Node-RED. En el PC de Factory IO, importe `node-red/puente_factory_io.json`.
3. Cambie en ambos flujos la dirección del broker MQTT (`localhost:1883`) y el tema base (`celda/cainabel`).
4. Cree su propio bot de Telegram y ponga el token en las credenciales de Node-RED. Cambie `CAMBIE-ESTE-PIN` por un PIN propio.
5. Instale la visión con `pip install -r vision/requirements.txt`.

El paso a paso completo está en la [guía](Guia.pdf).

Los archivos se publican sin direcciones, claves ni fotos de rostros. El modelo de detección de rostros y su base de datos no están incluidos.

> El broker debe ser privado y pedir usuario y contraseña, porque por MQTT llegan órdenes al PLC.

## Autores

Nicolás Fernando Dávila Peñuela, David Santiago Pirateque Suárez y Jorge Nicolás Garzón Acevedo.
