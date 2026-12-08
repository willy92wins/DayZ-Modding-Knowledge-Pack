# Voz remota: amortiguar la voz de otros jugadores

La única vía documentada en el pack para que la voz de otro jugador suene apagada por su casco o máscara
sin tocar VoN ni el mixer: interceptar el evento de voz en el cliente que escucha y construir el sonido a
mano. Incluye la trampa que deja el mecanismo mudo sin error.

`Moon:` es el mod de mapa @Moon (33 PBOs, leídos offline el 2026-12-08), citado por ruta de PBO y línea.
Lectura de fuente (`source_verified`): no se probó en partida.

## `modded PlayerSoundEventBase.Play()`

El evento de voz se resuelve en el cliente. Un `modded class PlayerSoundEventBase` con `override bool
Play()` puede sustituir el set antes de que suene:

1. **Salida rápida.** Si el sistema está desactivado, el evento es un dummy, no hay `m_Player`, o
   `m_Player.IsControlledPlayer()` — es decir, es tu propia voz — se llama a `super.Play()` y no se toca
   nada (Moon: core2/scripts/4_World/MoonRemoteVoice.c:337-343).
2. **Categoría del oyente.** Se resuelve desde la máscara y el casco de quien habla y se busca un set
   espejo por `m_SoundVoiceAnimEventClassID`; si no hay set, se vuelve a `super.Play()`.
3. **Construcción a mano.** `SoundParams` → `SoundObjectBuilder` → `AddVariable("male", …)` /
   `AddVariable("female", …)` con `m_Player.GetVoiceType()` → `BuildSoundObject()` →
   `m_Player.PlaySound(obj, builder)`.
4. **Enlaces de fin.** Se cuelgan `OnEnd` y `OnInterupt` de `AbstractWaveEvents.Cast(wave.GetUserData())`
   y se devuelve `true` (Moon: core2/scripts/4_World/MoonRemoteVoice.c:374-386).

Todas las salidas de error — sin categoría, sin set, sin parámetros cargados, sin `SoundObject`, sin
callback, sin `AbstractWaveEvents` — caen a `super.Play()`, así que un id de animación desconocido es
seguro. La sustitución ocurre sólo en el cliente que escucha: VoN y el mixer quedan intactos.

## La trampa: `soundVoiceType` no lo declara nadie

La categoría sale de dos parámetros del item, leídos y cacheados por tipo:

- `item.ConfigGetString("soundVoiceType")` — `"gasmask"`, `"metalhelmet"`, `"motohelmet"`, `"gag"`.
- `item.ConfigGetInt("soundVoicePriority")` — desempata cuando hay máscara y casco a la vez: gana la
  prioridad mayor, y a igualdad gana el casco (Moon: core2/scripts/4_World/MoonRemoteVoice.c:253-302).

En este mod **ningún config declara ninguna de las dos claves**: la categoría sale siempre `""` → `"none"`
y las cuatro variantes amortiguadas no suenan jamás. No hay error en el log; simplemente se oye la voz
normal. Es el fallo caro de esta técnica: el mecanismo está bien y el audio no cambia.

Declara `soundVoiceType` (y, si hace falta, `soundVoicePriority`) en cada casco y máscara que esperes
amortiguar, y demuéstralo con un grep del config — `grep -r "soundVoiceType"` sobre las clases de
headgear — en vez de darlo por hecho.
