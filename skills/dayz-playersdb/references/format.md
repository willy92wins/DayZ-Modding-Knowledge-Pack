# Players.Data de DayZ

[EXACT] Perfil observado offline en copias con firma 2 y almacenamiento 142 o 144. Las etiquetas distinguen lo medido en archivos o comprobado en código de las hipótesis sobre el motor. No hay verificación en partida. Los ejemplos se fabrican en memoria, sin redistribuir un guardado.

## Convenciones y testigos

Offsets absolutos decimales desde cero, intervalos `[inicio,fin)` y enteros little-endian. `u8`, `u16` y `u32` son enteros sin signo. `i16` e `i32` tienen signo. `f32` es un flotante binario de 32 bits finito. En las tablas, `N@30` significa el byte 30 de N. Los números de línea remiten a esta entrega.

| Testigo sintético | Construcción | Tamaño | Qué permite comprobar |
|---|---|---:|---|
| N | `tests/examples.py:81`, `nested()` | 494 | Versión 144, padre opaco, dos niveles de carga y un hermano |
| L | `tests/examples.py:94`, `legacy()` | 322 | Versión 142, CF, fruta |
| A | `tests/examples.py:105`, `arrays()` | 479 | Extensiones nativas, grupos y lista vacía |
| E | `tests/examples.py:116`, `extras()` | 569 | Energía, variantes de subclase y modificador 23 |
| Z | `tests/examples.py:68`, `blob()` | 177 | Ninguna estadística nominal ni objeto |
| X | `tests/examples.py:129`, `corrupt()` | variable | Corte, longitud, firma y versión incompatibles |

[EXACT] `str8` ocupa `u8 n` y `n` bytes ASCII sin terminador. `N@16` declara 13 bytes en `[17,30)`. El lector admite identificadores no vacíos que empiezan por letra o guion bajo, seguidos de letras, cifras, guion bajo, punto, dos puntos o guion. Es el subconjunto implementado.

[EXACT] `block` es `u32 n` seguido de exactamente `n` bytes. La longitud excluye sus cuatro bytes. Si el prefijo empieza en `p`, el siguiente campo comienza en `p + 4 + n`. Cada bloque tiene su propio límite. Un intervalo con longitud nula ocupa únicamente el prefijo.

## SQLite y raíz

[EXACT] La copia se abre con `mode=ro&immutable=1`. Se exige el único par `(Id, Structure) = (1, 0)` de `DB_Versions`. `Players.Id` identifica la fila local. `Players.Alive` aporta 0 o 1 y `Players.Data` aporta un BLOB o NULL. Son columnas SQL, sin offset dentro del blob. Solo el filtro opcional `uid` añade `WHERE UID = ?` sin devolver la columna. Un error de decodificación se comunica en la fila afectada y el recorrido continúa. Véanse `tools/playersdb_blob.py:433-478` y las pruebas de `tests/test_playersdb.py:231-255,428-460`.

| Nivel | Campo | Prueba y regla |
|---|---|---|
| [EXACT] | Firma | N@0, `u16` igual a 2. X altera el primer byte. El significado de cada byte por separado sigue abierto. |
| [DESIGN] | Posición | Los tres `f32` están en N@2, 6 y 10. Se contrastaron X y Z en 2 y 10 con tres posiciones de misión. La asignación de Y a 6 sigue pendiente. |
| [DESIGN] | Orientación | N@14, dos bytes `unknown`. Falta comparar varios giros fijados. |
| [EXACT] | Clase del personaje | N@16, `str8`. Es la clase del superviviente. |
| [EXACT] | Cuerpo | N@30, `block` de 171 bytes, `[34,205)`. |
| [EXACT] | Tabla nominal | N@34, `block` de 36 bytes, `[38,74)`. |
| [DESIGN] | Prefijo de tabla | N@38, dos bytes `unknown`. Siempre cero en el corpus. |
| [EXACT] | Número de estadísticas | N@40, `u16` igual a 2. Z@40 vale 0. |
| [EXACT] | Entradas | `str8 + f32` repetidos hasta cerrar la tabla. N@42 y 55, con valores en 51 y 70. Se rechazan claves duplicadas. Incluye nombres `mdf_*_state` cuando estén presentes. |
| [EXACT] | Versión de almacenamiento | N@74, `u32` igual a 144. L@42 vale 142. Independiente de la firma y del esquema SQL. |
| [DESIGN] | Estado de entidad | N@78, 16 bytes y dos `block` en 94 y 98. El primero podría contener daño. El script ocupa `[102,205)`. |
| [EXACT] | Lista de raíces | N@205, `u32` igual a 2 seguido de los registros en 209 y 418. En Z@173 el 0 termina el blob. |

[DESIGN] El segundo componente de la posición se interpreta como altura por el orden del vector y las muestras. Falta el contraste de altura con una coordenada fijada. No se ha aislado una copia binaria de `Alive` dentro de `Data`.

## Árbol de objetos

[EXACT] Cada lista empieza con `u32 count` y contiene exactamente ese número de registros consecutivos. Un registro es un `block`. La raíz final debe acabar en el fin del archivo y el último hijo en el fin de su padre. Para saltar un subárbol basta con la longitud exterior validada. Para conservar a los hijos de una clase desconocida hay que avanzar por su bloque interno y seguir leyendo la lista.

| Nivel | Campo de un registro | Testigo N, venda en `[338,418)` |
|---|---|---|
| [EXACT] | Tamaño del registro | 338, `u32` igual a 76. Incluye el contador de hijos y todos sus registros. |
| [EXACT] | Clase | 342, `str8` de 15 caracteres en `[343,358)`. |
| [DESIGN] | Índice de espacio | 358, `u8` siempre cero. Se marca `unknown`. Haría falta carga en un segundo espacio del mismo padre. |
| [EXACT] | Giro | 359, `u8` 0 o 1. En N vale 1. Se comprobó el giro con una cuadrícula de inventario. |
| [EXACT] | Fila y columna | 360 y 362, dos `i16` iguales a 2 y 0. Origen superior izquierdo, base cero. Para otras ranuras se observaron dos valores −1 y giro 0, por ejemplo N@223–227. |
| [EXACT] | Ranura | 364, `str8` que vale `cargo`. N@228 contiene `Back` y N@438 contiene `HND`. Se conservan las ranuras de mods literalmente. |
| [EXACT] | Datos propios | 370, `block` de 40 bytes en `[374,414)`. Excluye la lista de hijos. |
| [EXACT] | Identificador | 374, 16 bytes. La forma observada es compatible con UUID v4. |
| [EXACT] | Bloque variable previo al script | 390, `block` de 3 bytes en `[394,397)`. En N@253 su longitud es cero. |
| [EXACT] | Script | 397, `block` de 13 bytes en `[401,414)`. |
| [EXACT] | Extensión nativa | Desde el fin del script hasta el fin de los datos propios. Vacía en N@414. A contiene tres ejemplos no vacíos. |
| [EXACT] | Hijos | 414, `u32` igual a 0. El registro siguiente comienza en 418. |

[EXACT] En N, el padre `[209,418)` tiene un script opaco en `[261,270)` y un hijo en 274. El hijo `[274,418)` tiene a su vez un hijo en 338. Esos tres registros terminan en 418. Los contadores van en 270, 334 y 414. El árbol se conserva aunque el primer script sea ilegible.

[DESIGN] `id_candidate` representa los 16 bytes mediante un UUID en orden de archivo. El API de persistencia da cuatro enteros. Falta demostrar su correspondencia y orden con un objeto observado en el servidor. No sirve como identidad de cuenta.

[DESIGN] El bloque previo al script parece contener daño. Si comienza por `c9` y dos bytes se presenta `health01_candidate` como `u16 / 65535`. Si empieza por `c7` se propone 0. En N@394 y N@466 se ensayan ambas formas. No se atribuye salud máxima a un bloque vacío. El bloque entero permanece en `unknown`, también en personajes con más canales.

## Escalares compactos dentro de los bloques

Estas marcas se interpretan con el tipo que exige el campo. La tabla nominal y las coordenadas usan flotantes directos.

| Nivel | Forma hexadecimal | Valor y ejemplo |
|---|---|---|
| [EXACT] | `00..7f`, `ff` | Entero corto y −1 en el índice de acceso rápido. N@412 vale 6, N@332 vale −1. Booleanos observados 0 y 1, N@411. |
| [EXACT] | `d1` + `i16` | Entero de 3 bytes, N@150 para 350 y N@484 para 512. Las muestras verifican magnitudes positivas. |
| [EXACT] | `d2` + `i32` | Entero de 5 bytes, N@193 y hashes L@225 y 230. La interpretación del signo depende del campo. |
| [EXACT] | `ca` + `f32` | Flotante de 5 bytes, N@403 vale 2 y N@479 vale 275. |
| [EXACT] | `c7` | Forma compacta de cero en los campos flotantes reconocidos, N@118 y E@303. |
| [EXACT] | `c8` o `c9` + `u16` | El lector conserva `tag` y `code` en el mapa `encoding` del objeto que contiene el campo. N@115 da `c8` y 9232 para `heat_comfort`. N@408 da `c9` y 4386 para `wet`. |
| [DESIGN] | Escala de `c8` y `c9` | Sin fórmula para `c8`, se omite la clave numérica. Para `c9` se publica la estimación `code / 65535`. Los tres bytes de cada forma quedan en `unknown`. |
| [EXACT] | `80..8f` o `d7` + `u8` | Número de entradas, respectivamente el nibble bajo o el byte siguiente. A@474 vale 0, A@393 vale 2 y A@234 vale 16. |

[DESIGN] Se implementa un subconjunto de las representaciones observadas. No se asume que el formato sea una implementación estándar de un códec concreto.

## Script de entidad y de objeto

[EXACT] La secuencia queda limitada por `script.length`. Los tamaños compactos dependen del valor. El lector aplica los perfiles de `tools/playersdb_blob.py:135-291`. Las posiciones absolutas siguientes sirven para comprobar el orden de cada ejemplo.

| Nivel | Campo, en orden de escritura | Testigo |
|---|---|---|
| [EXACT] | Componente de energía opcional, importe flotante, pasivo, encendido, conectado y cuatro enteros de origen | E@219, 224, 225, 226, 227–230. Se conservan las posiciones de las cuatro partes del origen. |
| [DESIGN] | Selección del componente por un flotante inicial | E@219. En el motor depende del componente de la clase. Si otra clase antepone campos, el perfil puede resultar ambiguo. |
| [EXACT] | Indicador de variables, 0 sin máscara o 1 con máscara entera | N@330 sin máscara. N@401–402 con máscara 9. |
| [EXACT] | Bit 4, temperatura flotante y congelado entero | N@473 y 478. |
| [EXACT] | Bit 1, cantidad flotante | N@403 y 479. Ausencia del bit significa «sin cantidad explícita». |
| [EXACT] | Bit 8, humedad flotante | N@408, código cuantizado. |
| [EXACT] | Bit 16, tipo de líquido entero | N@484, ejemplo sintético de 512. Solo se observó un tipo explícito de valor 0 en las copias. |
| [EXACT] | Bit 128, limpieza entera | E@557 indicador, 558–560 máscara y 561 valor. |
| [EXACT] | Indicador de índice rápido, índice si se guardó y máscara de agentes | N@411, 412, 413. En N@331–333 el índice es −1. |
| [EXACT] | CF v5 en el objeto, después de los agentes | L@223–240 y L@306–307. Detalle más abajo. |
| [EXACT] | Fruta con etapa, cuatro enteros para etapa, selección, textura y material, luego tiempo de deterioro flotante y última etapa entera | L@308, 309, 310, 311, 312 y 317. Perfil de `Apple`, `Pear`, `Plum`, `Zucchini` y `Figs`. |
| [EXACT] | Comestible sin los cuatro enteros de etapa, solo deterioro y última etapa | E@303 y 304. Perfiles de `WaterBottle`, `GlassBottle`, `Pajka`, `SodaCan_Cola` y `SodaCan_Fronta`. |
| [EXACT] | Campos finales de subclases observadas | E@369 visibilidad de grupo sanguíneo, E@435–436 estado y máscara de tienda, E@499 modo de vista. |

[DESIGN] El lector reconoce el prefijo común de un objeto por forma. Un mod puede alterar la cadena de herencia. La cola de subclase sin perfil es `script.subclass_or_mod`. Si el prefijo falla, todo el script pasa a `script.unsupported` y `state` vale null. El bit 64 de color, los componentes de construcción y otros datos sin perfil probado quedan fuera de la lectura semántica. No se rellenan valores de configuración ausentes.

### Community Framework

| Nivel | Campo | Ejemplo |
|---|---|---|
| [EXACT] | Después de las variables del jugador u operaciones base del objeto, versión CF y cantidad de mods con datos | L@78–79, L@223–224 y L@306–307. Versión 5, contador 0 o 1 en este perfil. |
| [EXACT] | Por mod, dos enteros hash, versión del mod y número de entradas | L@225, 230, 235 y 236. La versión sintética es 7. |
| [EXACT] | Etiqueta 4 de cadena y etiqueta 0 de booleano | L@237 y 239. L@240 guarda el booleano. |
| [DESIGN] | La marca `a0` parece una cadena vacía | L@238, se conserva como `unknown`. No se extrae su contenido. Otros tipos o más mods quedan sin interpretar. |

[EXACT] El perfil del jugador se prueba primero sin CF y después con CF. Para aceptarlo tienen que cuadrar los agentes, el resto de secciones y el extremo exacto del script. E@78–79 también contiene 5 y 0, en ese caso correspondientes al estado de vida y al afeitado. L@78–79 pertenece al perfil con CF. No se observó una versión de motor independiente por objeto.

[DESIGN] Si el jugador queda sin interpretar, la presencia de CF sigue abierta. Cada objeto examina el posible 5 tras los agentes. Sin confirmación del jugador, el lector exige que el perfil cierre el script y que haya un módulo reconocido o una subclase interpretada tras la cabecera. Una cabecera dudosa deja todo el script en `unknown`. Si el perfil del jugador falla más adelante (estómago con contenido, modificadores o escalera), el lector todavía confirma CF cuando tras sus variables hay una cabecera CF v5 válida seguida de la etapa de vida (`_player_cf_prefix`). Medido el 2026-12-14 en la misma copia: 210 de 1332 personajes fallaban así y, sin esa confirmación, ninguno de sus objetos con solo la cabecera `05 00` se leía. `test_cf_prefix_confirms_bare_cf_items_when_the_player_tail_fails`. Con un jugador leído sin CF, una fruta también puede empezar por etapa 5 y selección 0. Solo se acepta esa lectura si encaja la secuencia completa de fruta. Véanse `tests/test_playersdb.py:319-371`.

## Estado del personaje

[EXACT] Tras las variables comunes y, en su caso, CF, el orden de lectura que cierra los ejemplos es el siguiente. `character.state.stats` corresponde a los campos de los scripts. Las claves de la tabla nominal están en `stats`.

| Nivel | Campo | Testigo |
|---|---|---|
| [EXACT] | Indicador, máscara, temperatura y congelado | N@102, 103, 104 y 109 |
| [EXACT] | Etapa de vida, segundos desde afeitado, manos con sangre, visibilidad del tipo de sangre y tipo guardado | N@110, 111, 112, 113 y 114 |
| [EXACT] | Confort térmico, temblor, mojado entero | N@115, 118 y 119 |
| [EXACT] | Energía, agua, dieta y resistencia física, todos flotantes compactos | N@120, 125, 130 y 135 |
| [EXACT] | Especialidad, tipo de sangre entero, toxicidad y reserva térmica | N@140, 141, 142 y 143 |
| [EXACT] | Sesgo térmico adicional en 144 | N@144. L@113 termina la lista anterior en 142. |
| [DESIGN] | Escalares que un mod añade a la tabla de estadísticas (`extra_stats`) | Medido el 2026-12-14 en una copia real de un servidor con mods: 1332 de 1332 personajes traen un entero, un flotante y un entero 0/1 entre el sesgo térmico y los modificadores; sin aceptarlos no se leía ningún personaje. El lector los acepta, hasta `MAX_EXTRA_STATS` (16), solo si después cuadran el contador de modificadores y los 11 agentes; si no, el script queda en `unknown`. Su significado depende del mod y no se interpreta. `tests/test_playersdb.py`, `test_mod_extra_stats_before_modifiers`. |
| [EXACT] | Contador de modificadores persistentes y sus identificadores | N@145, L@114 sin entradas. E@112–113 tiene un modificador, 23, sin tiempo adjunto. [DESIGN] Generalizado el 2026-12-15: se aceptan los modificadores persistentes de vainilla (`eModifiers.c`); los que llevan `IsTrackAttachedTime` (16, 17, 26, 30, 34, 35, 41, 42, 43, 44, 45, 50 y 59) escriben además un entero con el tiempo (`ModifiersManager.c:249-253`); 12 y 23 van sin tiempo. Un id desconocido o repetido deja el script en `unknown`. `test_timed_and_untimed_modifiers`. |
| [EXACT] | Agentes sin contador previo, cada uno con identificador y cantidad enteros y resistencia temporal flotante | N`[146,189)`, 11 tríos. L`[115,148)`, 9. Se exige el conjunto de potencias de dos de 1 a 1024 o 256. El orden puede cambiar. |
| [EXACT] | Lista de síntomas, máscara de sangrado, un par de enteros tiempo y tipo por bit activo en orden ascendente | N@189 vacía, 190 máscara, 191 y 192 par del bit 2 |
| [EXACT] | Suma de comprobación del estómago y contador de contenidos | N@193 y 198, perfil con cero elementos |
| [EXACT] | Contenidos del estómago: por elemento, entero empaquetado (etapa, id de clase y cantidad), agentes y temperatura entera | `PlayerStomach.c:449-469`. Tope defensivo `MAX_STOMACH_ITEMS` (64). Medido el 2026-12-15 en la copia privada: 147 personajes con contenido. `test_stomach_contents_are_read`. |
| [EXACT] | Estado de fractura, banderas persistentes y presencia en escalera | N@199, 200 y 201, perfil sin posición adicional |
| [EXACT] | Versión 2 y contador de la lista de flechas | N@202 y 203, L@161 y 162. Solo se ensayó la lista vacía. |
| [EXACT] | Tiempo de resistencia térmica final de 144 | N@204, ausente en L |

[DESIGN] Otros modificadores pueden añadir tiempos o parámetros. En presencia de un perfil de jugador desconocido, el lector descarta la interpretación tentativa completa, registra el intervalo `unknown` y conserva la tabla y los objetos que sí tienen límites verificados. Los estados de los scripts proceden del guardado de servidor multijugador. Las bases de menú examinadas estaban vacías.

## Extensión nativa del objeto

| Nivel | Forma | Ejemplo |
|---|---|---|
| [EXACT] | Una lista directa, contador compacto, seguido de tantas entradas como indica | A`[234,332)`, 16 entradas de seis bytes. En A@474 la fixture escribe un contador cero aislado. |
| [EXACT] | Una lista de grupos, cada uno con su propio contador | A`[393,412)`, dos grupos. Contadores en 394 y 399. |
| [EXACT] | Entrada observada con código de cinco bytes que empieza por `d2` y un escalar compacto | A@236 y 241, A@400 y 405. El código queda como `unknown`. |
| [DESIGN] | Entrada con `ff` y escalar `c8` como hueco vacío | A`[395,399)`. La lectura da grupos `[0,2]` y mantiene los datos ambiguos en `unknown`. |
| [DESIGN] | `native.unit_count` como munición persistida | El número de entradas se comprueba por límites. Faltan parejas controladas de recuentos en juego para confirmar la semántica, la cámara y las reservas internas. |

[DESIGN] El lector toma como posible extensión el intervalo entre el fin declarado del script y el fin de los datos propios. Los contadores `80..8f` y `d7` son una heurística local. Con un script reconocido se ensaya una lista directa y después una agrupada. Se exige al menos un registro de ranura y el consumo exacto de la cola. A@474 es indistinguible del último byte de un script acortado. Ante esa ambigüedad, una cabecera desconocida o un perfil incompleto, la cola entera pasa a `native.unsupported`, `native` vale `null` y el resultado lleva `status: unsupported`. Se conservan hijos y hermanos. Véanse `tests/test_playersdb.py:113-125,148-193`.

## Integridad y límites del lector

[EXACT] `Reader` limita cada operación al bloque padre, registra cada campo consumido y admite perfiles tentativos sin publicar lecturas parciales (`tools/playersdb_blob.py:24-132`). `decode_blob` exige que `fields` y `unknown` formen una partición exacta. Cada elemento contiene `offset`, `length` y `field`. Las posiciones de un nodo describen su contenedor y no se suman otra vez.

[EXACT] La envoltura inválida produce `DecodeError`. Los límites de la herramienta son 16 MiB por blob, 4096 objetos, 32 niveles, 4096 estadísticas, 200 000 campos y 64 entradas por módulo CF. Son límites defensivos locales. Una versión desconocida, un tamaño que atraviesa otro bloque o datos que sobran después del árbol impiden emitir un resultado válido. Un cambio interno que conserve longitudes válidas puede ser indistinguible de otra carga legítima.

[DESIGN] Para determinar frescura se necesita registrar un cambio conocido en el juego, cotejar instantáneas coherentes mientras el personaje sigue conectado y volver a comparar tras la desconexión. Hasta entonces la única fecha defendible es la de captura de la copia.

## Anclas de código para reproducir el contraste

[EXACT] Fuentes locales inspeccionadas. Los nombres son relativos al árbol desempaquetado del build indicado. `G` representa `3_game`, `W` representa `4_world`, `C` equivale a `W/classes`, `I` a `W/entities/itembase` y `M` a `C/playermodifiers`. `CF3` y `CF4` representan los directorios `CommunityFramework` de las capas 3 y 4. `DZ` denota las configuraciones vanilla. Los anclajes son de 144 salvo indicación.

| Contrato | Archivo y líneas |
|---|---|
| Versiones de almacenamiento | `G/global/game.c:5` en 142 y 144, `G/global/game.c:432-435` en 144 |
| Contextos y serializador nativo | `G/gameplay.c:15-16`, `1_core/proto/serializer.c:55-64`. `G/tools/utilityclasses.c:1-31` define banderas y parámetros reutilizables. Estas declaraciones no especifican el formato nativo. |
| Energía, construcción, variables y cuatro partes del identificador | `G/entities/entityai.c:2910-2952,2978-3000,3053-3058,3160-3236,3372-3374`. En 142, `G/entities/entityai.c:3199-3208`. |
| Máscara, cantidades, datos rápidos y agentes | `G/constants.c:665-672`, `W/entities/itembase.c:2966-3000,3018-3076,3093-3131,3169-3218,4049-4060`. En 142, `W/entities/itembase.c:2993-3011,3221-3240`. |
| Ubicación lógica, tamaño y giro | `G/systems/inventory/inventorylocation.c:75-95,146-152`. Botiquín en `DZ/gear/containers/config.cpp:454-463` y dimensiones en `DZ/gear/medical/config.cpp:52,1855,2068,2708`. Las firmas no fijan los offsets de SQLite. |
| Orden del personaje en servidor | `W/entities/manbase/playerbase.c:7358-7410,7425-7444,7461-7529,7556-7604`. En 142, `W/entities/manbase/playerbase.c:7032-7074`. El FSM está comentado en `G/systems/inventory/humaninventorywithfsm.c:148-164`. |
| Estadísticas | Bajo `C/playerstats`, `playerstats.c:99-117`, `playerstatbase.c:169-185` y `playerstatspco.c:8-51,91-105,312-365`. En 142, `playerstatspco.c:285-320`. |
| Modificadores | `M/modifiersmanager.c:237-269`. En 142, `M/modifiersmanager.c:230-260,265-291`, `M/emodifiers.c:1-25`, `M/modifierbase.c:145-148` y, bajo `M/modifiers/conditions`, `brokenlegs.c:12-21`. |
| Agentes y síntomas | Bajo `C/transmissionagents/playeragentpool`, `playeragentpool.c:121-166`. `G/enums/eagents.c:2-15`, `C/playersymptoms/statemanager.c:692-713`. Bajo `W/plugins/pluginbase`, `plugintransmissionagents.c:19-32` en 144 y 19–30 en 142. |
| Otras secciones | Bajo `C/bleedingsources`, `bleedingsourcesmanagerserver.c:228-248`. `C/playerstomach.c:449-465,471-495`, `C/arrowmanager/arrowmanagerplayer.c:33-48`, `G/systems/arrowmanager/arrowmanagerbase.c:1-4`, `C/thermalbiashandler.c:67-76`. |
| Comida y bebida | `I/edible_base.c:308-346`, `C/foodstage/foodstage.c:1-10,681-716`. Bajo `I/edible_base`, `apple.c:1`, `plum.c:1`, `pear.c:1`, `zucchini.c:1`, `figs.c:1`, `bottle_base.c:7` y `bottle_base/waterbottle.c:1`. `I/gear/drinks/vodka.c:1`, `I/gear/drinks/sodacan_colorbase.c:1-23` y `I/gear/food/cannedfood.c:265`. |
| Otras subclases | Bajo `I/bloodcontainerbase`, `bloodbagempty.c:1` y `bloodcontainerbase.c:26-41`. `I/tentbase/mediumtent.c:1` y `I/tentbase.c:119-138`. `I/nvgoggles.c:1`, `I/poweredoptic_base.c:1`, `I/gear/optics/binoculars.c:1` y `W/entities/core/inherited/itemoptics.c:332-355`. |
| CF | Bajo `CF4/Entities`, `DayZPlayerImplement.c:1-10` e `ItemBase.c:1-10`. `CF4/ModStorage/CF_ModStorageObject.c:25-77`. Bajo `CF3/ModStorage`, `CF_ModStorage.c:7-12,181-242` y `CF_ModStorageData.c:1-9`. |

[DESIGN] Para validar una nueva versión conserva una muestra privada independiente, verifica las dos cadenas de lectura y escritura y crea un caso sintético que reproduzca la diferencia. Comprueba los campos con una fuente ajena al lector y fuerza al menos un fallo de longitud. No amplíes la lista de versiones admitidas basándote solo en la firma inicial.
