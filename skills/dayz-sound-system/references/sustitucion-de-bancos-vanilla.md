# Sustitución de bancos de sonido vanilla (por nombre de clase)

Cómo reemplazar el audio de un arma, vehículo o personaje vanilla enteros sin tocar su config ni escribir
script: reutilizando el **nombre de clase** del set vanilla. Cubre el mecanismo, la prioridad de fusión,
los dos fallos silenciosos después de una copia en bloque, la errata `iterior` de vanilla, la checklist de
un banco que no suena y la convención de nombres de los `.ogg`.

`Moon:` es el mod de mapa @Moon (33 PBOs, leídos offline el 2026-12-08), citado por ruta de PBO y línea.
Todo es lectura de config (`source_verified`); nada se midió en partida.

## Reutilizar el nombre de clase vanilla

`CfgSoundSets` y `CfgSoundShaders` se fusionan por nombre de clase. Declarar `class <nombre vanilla
exacto>` —sin `modded`, sin prefijo— con un `soundShaders[]` propio re-apunta por cadena todo lo que
referencia ese nombre, armas vanilla incluidas, sin tocar su `config.cpp` ni una línea de script. Un PBO
de overrides puede incluso no llevar ni `CfgWeapons`: el nombre es la única conexión. En el pack, 851
sets de arma redeclarados heredan el `baseCharacter_SoundSet` forward-declarado en un PBO que sólo trae
audio (Moon: core2/audio/overrides/weapons/config.cpp:6915-6921).

Lo que no se reescribe se conserva: hereda el `*_Base_SoundSet` vanilla para mantener `volumeCurve`,
`rangeCurve` y `sound3DProcessingType`, y hereda el *shader* vanilla para mantener `volume` y `range`, de
modo que sólo haya que escribir `samples[]` (Moon: core/audio/overrides/cz61/config.cpp:113-141)
(Moon: moonmiscaudio/config.cpp:1008-1013) (Moon: moonmiscaudio/config.cpp:189-192).

```cpp
class CfgSoundSets
{
    class AK74_Shot_SoundSet: AR_Shot_Base_SoundSet   // nombre vanilla, sin prefijo
    {
        soundShaders[] = {"MiMod_AK74_close", "MiMod_AK74_mid", "MiMod_AK74_dist"};
    };
};
```

Cada clase vanilla de la que se hereda o que se redeclara hay que forward-declararla (`class
AR_Shot_Base_SoundSet;`), o el config no compila.

**La forward declaration compra compilación, no prioridad.** Quién gana una fusión lo decide el orden de
carga de los addons, que `requiredAddons[]` sólo condiciona: si otro addon redeclara el mismo set y carga
después, el override se pierde sin ningún mensaje. No se midió aquí; la lectura prudente es nombrar en
`requiredAddons[]` el addon dueño de los sets que sobrescribes
(Moon: moonmiscaudio/config.cpp:10-19).

**Dos fallos silenciosos después de una copia en bloque.** Un entry de `soundShaders[]` que perdió el
prefijo del mod sigue tocando el asset vanilla en esa capa
(Moon: moonmiscaudio/config.cpp:918-921), y un shader clonado cuyos `samples[]` siguen apuntando al banco
donante carga perfectamente y toca la grabación equivocada (Moon: moonmiscaudio/config.cpp:681-684). Al
terminar, un diff de prefijos y de rutas de sample caza los dos.

## `iterior`: copiar los nombres de clase ajenos byte a byte

En vanilla los sets de disparo interior se escriben `*_Shot_iterior_SoundSet` (una sola `t`) y
`*_Shot_1st_iterior_SoundSet`, mientras `*_InteriorTail_SoundSet` del mismo fichero está bien escrito.
Dieciséis configs de arma del pack reproducen la errata — entre ellas CZ61, CZ75, FNX45, Glock19, Ij70,
AKSU, M16A2, MP5K, Mosin9130, Ruger1022, SKS, UMP45 —, por ejemplo `class CZ61_Shot_iterior_SoundSet`
(Moon: core/audio/overrides/cz61/config.cpp:142) conviviendo con el `CZ61_InteriorTail_SoundSet` correcto
(Moon: core/audio/overrides/cz61/config.cpp:155). Redeclarar `..._interior_SoundSet` compila, no lanza
nada y nunca se aplica: el arma se queda con el disparo interior vanilla. Toma todos los nombres de clase
que vayas a sobrescribir de la salida de `CfgConvert -txt`, nunca de memoria.

## Checklist: un banco sustituido que no suena

`mini14` declara 18 rutas en `samples[]` y su carpeta no trae ni un `.ogg` (sólo `config.cpp`): un shader
cuyos samples no resuelven compila, carga, y el arma dispara en silencio
(Moon: core/audio/overrides/mini14/config.cpp:22-57). Antes de publicar un banco, comprueba que cada ruta
de `samples[]` existe en el PBO — `FileExist()` desde un build de debug, o un script que parsee el config
y haga stat de cada ruta — y haz lo mismo con cada nombre listado en `soundShaders[]`: una errata ahí es
igual de silenciosa. La extensión no es el problema: el pack usa las dos formas, la ruta con `.ogg` y la ruta
sin extensión, aunque no se midió en partida que la primera resuelva (ver la fila `samples[]` en
`../SKILL.md`, "What does NOT exist").

## Nombres de fichero que sobreviven a un diff

Convención del pack: `wpn_<arma>_shot_{close|mid|dist|int_close|int_mid}_NN.ogg`,
`wpn_<arma>_mech_NN.ogg`, y las variantes de silenciador `_silencedhome_` / `_prosilenced_`, con 3-6 tomas
por capa para que el `weight` de `samples[]` tenga algo que aleatorizar
(Moon: core/audio/overrides/cz75/config.cpp:22-55). Así, un diff entre bancos es un diff de nombres de
fichero.

Ojo con lo que el nombre *no* significa: los `wpn_hg_shared_*` son copias dentro de la carpeta de cada
arma, distintas byte a byte, no un asset compartido entre pistolas
(Moon: core/audio/overrides/fnx45/config.cpp:76-81).
