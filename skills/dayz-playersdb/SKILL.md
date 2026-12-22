---
name: dayz-playersdb
description: Usa esta skill para inspeccionar players.db de DayZ, consultar el inventario guardado del jugador, interpretar el blob Data o leer el personaje de la base de datos. Incluye árbol de carga, ranuras, estadísticas y diagnóstico offline de copias SQLite.
---

# Inventario guardado de DayZ

Devuelve una instantánea del último guardado disponible. La frecuencia de actualización con el jugador conectado sigue sin medir. Para una decisión sobre el estado actual del jugador, contrasta con la telemetría del servidor.

## Preparar la lectura

1. Trabaja con una copia autocontenida y estable, obtenida con el servidor parado o mediante una instantánea coherente proporcionada por el operador. Nunca apuntes el lector al original en uso. Si hay un diario o WAL pendiente, pide una instantánea consolidada. Conserva los archivos asociados.
2. Mantén la base, los blobs y la salida en el área privada de trabajo. El JSON contiene posición, estado y posibles identificadores persistentes. Para compartir un caso, reproduce su forma en `tests/examples.py` con valores inventados.
3. Ejecuta desde esta carpeta con Python 3 y la biblioteca estándar. Selecciona por `Players.Id` local o por el valor exacto de `Players.UID`. Sin filtro se recorren todas las filas.

[EXACT] Invocaciones del lector, cambiando los nombres de entrada por los de la copia.

```sh
python tools/playersdb_blob.py copia.db --id 1
python tools/playersdb_blob.py copia.db --uid "uid-de-prueba"
python tools/playersdb_blob.py copia.db
python tools/playersdb_blob.py personaje.bin --blob
```

`--uid`, `--id` y `--blob` se excluyen entre sí. El filtro por UID usa un parámetro de SQLite y devuelve el `id` local. El lector omite el UID en el JSON y en los diagnósticos. Para evitar que quede en el historial de la terminal o en los argumentos del proceso, usa `read_db(path, uid=valor)` desde Python. No hay conversión desde Steam64.

El programa escribe JSON en la salida estándar. Comprueba el `status` de **cada fila** incluso si el proceso termina con código 0. Si falla la apertura, el esquema, la búsqueda o la decodificación de un archivo `--blob`, devuelve código 2 y un diagnóstico en la salida de errores.

## Leer el resultado

En una base, recorre `players`. Con `--blob` recibes directamente un personaje con `alive: null`. Solo la columna SQL proporciona `alive`. Un personaje muerto puede conservar inventario.

| `status` | Cómo usar el resultado |
|---|---|
| `ok` | El árbol cierra dentro del perfil admitido. Revisa `unknown` antes de dar por conocido un dato. Un árbol vacío válido tiene `inventory: []`. |
| `unsupported` | Conserva el árbol. Hay una extensión ausente del perfil o un límite de script dudoso. En el nodo afectado `native` vale `null` y la cola figura como `native.unsupported` en `unknown`. Incluso un contador vacío aislado queda sin recuento. |
| `no_data` | La columna `Data` era nula. |
| `error` | Consulta `error` en esa fila. Se conservan `id` y `alive` cuando son válidos y se continúa con las demás filas. |

- `character` contiene clase, posición, versión y estado. `stats` conserva los nombres de la tabla inicial, incluidos los modificadores. `character.state.stats` contiene magnitudes del script como energía y agua.
- Recorre `inventory` y cada `children` en orden. Lee `slot`, `cargo`, `state` y `native`. `object_count` incluye todos los descendientes. Las filas y columnas parten de cero. `HND` indica la ubicación en manos.
- `state: null` indica que el script no se pudo interpretar. Cada objeto se comprueba por separado, también cuando falla el personaje. Un perfil CF dudoso se conserva como `script.unsupported`.
- Las propiedades con sufijo `_candidate`, las estimaciones y la interpretación de `native.unit_count` como munición son hipótesis. No conviertas una estimación en una cifra exacta ni sumes categorías incompatibles.
- Para auditar un objeto, cita su `offset` y `length`. `fields` y `unknown` particionan el blob completo.

### Flotantes de script

Cada campo flotante presente es un número. Si antes leías un diccionario dentro de `quantity`, consulta ahora `state.encoding.quantity` para la etiqueta `tag` y el entero `code`. Los metadatos están junto a la magnitud en su propio objeto, por ejemplo `energy.encoding.amount`, `food.encoding.decay_timer` o `character.state.stats.encoding.heat_comfort`.

- `c7` y `ca` dan cero y un flotante directo, respectivamente.
- `c9` da una **estimación** numérica con `code / 65535`. Conserva el código para auditar la escala.
- `c8` conserva solo los metadatos. Falta una escala verificada y se omite la clave numérica incluso si el código vale cero. Tanto `c8` como `c9` permanecen en `unknown`.

Si existe `state` y faltan tanto `quantity` como `encoding.quantity`, comunica «sin cantidad explícita». Si solo aparece `encoding.quantity` con `c8`, comunica «cantidad guardada con escala desconocida». Un cero numérico explícito es distinto. También puede faltar el entero `liquid_type`.

Consulta [formato, límites y fuentes](references/format.md) al ampliar un perfil, al encontrar una versión nueva o al necesitar una prueba de cada campo.

## Validación

[EXACT] Desde `tests/` con pytest disponible, ejecuta `python -m pytest -q`. Las pruebas crean sus propios datos. No necesitan DayZ ni una base real.

- **PASS** si el árbol y sus límites coinciden con la evidencia, el último intervalo termina en el tamaño exacto y los casos negativos se rechazan o se marcan sin publicar campos dudosos.
- **FAIL** si una longitud invade otro registro, falta un hijo, hay una versión desconocida o el JSON presenta un valor sin soporte como verificado.
- **INCONCLUSO** para cualquier propiedad cubierta por `unknown`, cambios de versión sin muestra equivalente o frescura en vivo. Mantén el resultado como instantánea y conserva el método en vivo si el panel exige actualidad.
