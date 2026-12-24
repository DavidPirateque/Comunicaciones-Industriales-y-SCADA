# Reto 1: control discreto de una estación Pick & Place

Un brazo de dos ejes toma cajas de una banda, las pasa a otra y las cuenta. La secuencia se diseñó en GRAFCET, se programó en Ladder y corre en un PLC emulado que controla la planta de Factory I/O.

[Diapositivas (PDF)](Diapositivas.pdf) · [Guía paso a paso (PDF)](Guia.pdf)

![Un ciclo completo, con las señales a la izquierda](imagenes/ciclo.gif)

## Cómo se maneja

| Mando | Qué hace |
| --- | --- |
| Batch knob | Tamaño del lote, de 1 a 10 cajas. Se puede mover en cualquier momento |
| Start | Arranca o sigue la cuenta |
| Stop | Termina la caja en curso y para |
| Reset | Rearma y empieza un lote nuevo |
| Emergency stop | Detiene las bandas y congela la secuencia sin soltar la caja |
| Selector | Auto completa el lote. Manual mueve una caja por cada Start |

## Los tres niveles del GRAFCET

**Nivel 1.** Qué hace la estación.

![GRAFCET de nivel 1](imagenes/grafcet-nivel-1.png)

**Nivel 2.** Con qué sensores y actuadores.

![GRAFCET de nivel 2](imagenes/grafcet-nivel-2.png)

**Nivel 3.** Con las variables del PLC. Es el que se desarrolla en Ladder.

![GRAFCET de nivel 3](imagenes/grafcet-nivel-3.png)

Los niveles 1 y 2 también están en Studio 5000 como SFC y avanzan con la planta. Las salidas las mueve solo el nivel 3.

## Contenido

| Archivo | Qué hay |
| --- | --- |
| [`plc/RetoPLC.ACD`](plc) | Proyecto de Studio 5000, versión 32 |
| [`plc/PickPlace.L5X`](plc) | El programa solo, para importarlo en otro proyecto |
| [`escena/PickPlace_RetoPLC.factoryio`](escena) | Escena con las 21 señales conectadas |
| [`simulacion`](simulacion) | La lógica en Python y sus pruebas (`python3 simula.py`) |

## Puesta en marcha

1. Cree un controlador Emulate 5570 versión 32 en la ranura 2 de Logix Emulate.
2. Abra `plc/RetoPLC.ACD`, descárguelo y póngalo en Run.
3. Publique el tópico `RetoPLC` en RSLinx Classic. Necesita una edición con servidor OPC; la Lite no lo trae.
4. Abra la escena, conecte el driver OPC Client DA y presione F5.
5. Pase el selector a Auto, suba la perilla y oprima Reset y Start.

La [guía](Guia.pdf) explica cada paso, el programa renglón por renglón y qué revisar si algo falla.

## Pruebas

Todas las pruebas de la guía se hicieron en la planta emulada, menos la falla por 15 s sin cajas, que solo se simuló en Python.

## Autor

David Santiago Pirateque Suárez. Desarrollado con apoyo de Claude (Anthropic).
