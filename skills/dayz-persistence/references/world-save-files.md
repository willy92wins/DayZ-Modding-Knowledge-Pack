# World save files: `storage_1/data`

What the start log says about the world's files, how they are laid out, and how to count, compare and repair them
without the game. Characters are in `players.db`: see [dayz-playersdb](../../dayz-playersdb/SKILL.md).

Work on a copy, never on the folder of a running server. The files hold player data, such as the codes and
owners of locks: keep them private.

## What the server loads at start

[EXACT][CLAIM-PERS-WORLD-SAVE-LOAD] Each file has up to three copies, `.bin`, `.001` and `.002`. At start the
engine prints a line per copy in the RPT, and then the one it restores:

```text
[CE][Storage] ver:27 stamp:3796, valid:yes, name:"...\dynamic_000.bin"
[CE][Storage] ver:27 stamp:3738, valid:yes, name:"...\dynamic_000.001"
[CE][Storage] ver:27 stamp:3739, valid:yes, name:"...\dynamic_000.002"
[CE][Storage] Restoring file "...\dynamic_000.bin" 801 items.
```

Read in the logs of 70 local starts and of one start of a live 1.30.164.484 server (2026-12-25).

- `stamp` is the third word of the file, and `ver` is its first word in hexadecimal.
- **Which copy wins is not settled.** With two or more valid copies the engine restored `.bin` in 924 cases of
  924, but `.bin` also had the highest stamp every time, alone or tied. The logs do not say whether the extension
  or the stamp decides.
- The load names `types`, `events`, `dynamic_NNN`, `building_NNN`, `doors` and `vehicles`. It never names
  `animals.bin` or `zombies.bin`.
- `doors.*` prints `ver:0 stamp:0, valid:yes`. A copy that does not exist prints `ver:0 stamp:0, valid:no`.
- `[CE][Hive] :: Storage load took:... recovery stamp:N` repeats the stamp of the restored files.
- The extension does not say how old a copy is. Of 347 local worlds on disk, `.bin` had the highest stamp in 210,
  a backup had it in 91, and 46 had a tie.

To go back to an older save, put in a whole set in which every `.bin` carries the stamp you want and no copy left in
`data` has a higher one. Then both rules lead to the same file. Done once, on that live server, with the stamps of
`.bin` and `.002` tied: it restored `.bin`.

## Layout of `dynamic_NNN.*` and `vehicles.*`

[EXACT][CLAIM-PERS-WORLD-SAVE-LAYOUT] A strict reader, which fails on any byte it cannot place, read 3,666
different files of local test worlds, with 5.9 million objects, and the 39 files of a live server. They are of
storage versions 142 (1.29) and 144 (1.30). (offline_tested, 2026-12-25)

Values are little-endian. Offsets count from the start of the file.

| Offset | Content |
|---|---|
| 0 | `u32`: 0x26 in version 142, 0x27 in 144 |
| 4 | `u32`: storage version |
| 8 | `u32`: stamp |
| 12 | `u32`: 0 |
| 16 | `u32`: 0 to 10 seen, meaning unknown |
| 20 | `u32`: offset of the closing `_EOF`, which is the file size minus 4. An unfinished file has 0 here and no `_EOF` (32 of 4,915 files) |
| 24 | `u16` length and text: `STORAGE_DYNAMIC` or `STORAGE_VEHICLES` |
| after the text | `u32`: number of records. The records follow, up to `_EOF` |

A record, in order:

1. `u32`: offset where the record ends, with its cargo and attachments inside.
2. `u32`: flags. 0x0, 0x20, 0x40, 0x60, 0x820 and 0x860 seen.
3. `u32`: the class, as a hash of its name. Start at 0 and, for each letter,
   `hash = hash * 37 + lower-case byte`, cut to 32 bits.
4. One more `u32` if the flags include 0x20.
5. Position, three `f32`. Rotation, nine `f32`.
6. Cargo. `u32` count, and for each item three `u32` with its place and then its record.
7. Attachments. `u32` count, and for each one a `u8`, the slot name (`u16` length and text) and its record.
8. `u32` count and that many slot names (`u16` length and text), presumably the locked slots.
9. A `u32` 0, only in static objects such as wrecks and event crates. Vehicles do not have it and their flags
   are the same (0x60), so test the word: if it is 0, skip it. The next field is never 0.
10. `u32`: offset where the script data ends. The script data follows.
11. `u32` size of the health block and that many bytes of `f32`, each from 0 to 1.
12. The rest, up to the end of the record. In an ordinary item it is 34 bytes: two `f32`, by their values the
    lifetime left and the maximum lifetime; two words of unknown meaning (-1 or 0, and 2 or 3); a **16-byte id**;
    and two bytes. Weapons, magazines and vehicles have more after the id. Static objects have another layout,
    without the id. If the flags include 0x800, as in many of the `..._DE` objects of events, the offset where
    the record ends is here a second time: 41 bytes after the script data with flags 0x860, and 43 with 0x820.

The id is a random UUID, different in every object, and it stays with the object. Between two saves with a restart in
between, 20,684 ids of 20,855 were still there, all on an object of the same class. The other 171 were gone.

No field is a checksum of the script data: in 18,730 items of 34 bytes whose script data changed between two saves,
only the lifetime left and, in 15, the id changed after it.

The script data is what `OnStoreSave` wrote, in the same order and with no type marks:

- an int, a float or a bool takes four bytes;
- a string is its `u32` length and its bytes, with no terminator and no padding. An empty one is four zero bytes.

In `players.db` each value carries a type mark instead, and an empty string is one byte, `a0`.

## Count what a world holds

Searching the files for a class name finds nothing, because only the hash is there. Hash the class names of the
config, walk the records with their cargo and attachments, and compare. A hash cannot be turned back into a name:
a class that is not in your list stays a number.

## Take a removed mod's data out of a good save

[EXACT][CLAIM-PERS-WORLD-SAVE-REPAIR] If a mod that wrote in a base class was removed and the items loaded wrong
([what breaks](vanilla-stream.md#removing-a-mod-that-appends-to-a-base-class)), a save from before the removal can
be converted to load without the mod. Nothing has to be installed again. Done on a live 1.30.164.484 server, with
20,788 items in the world and 92 in the characters. (runtime_verified, 2026-12-25)

1. Copy `storage_1` whole before anything else. `.001` or `.002` may still hold the good save, and new saves
   replace them.
2. Check who has played since that save. What they did after it is lost, so this route costs nothing only if
   nobody has joined.
3. Find the mod's bytes. Pair each object of the good save with the same one in the damaged save by its id, and
   see where the two script blocks stop matching. Look for one rule that holds for every object, such as "the four
   bytes after the [CF frame](cf-modstorage.md#framing)", and stop at the first object that breaks it.
4. Cut those bytes and correct every offset that points past them: record ends, script ends, `_EOF` and the second
   end offset of the records with the 0x800 flag.
5. Do the same in `players.db`, where the value has another size and each enclosing length has to shrink with it.
   Characters carry items too, in the old format until their player joins.
6. Convert `.bin`, `.001` and `.002`, so that the engine cannot pick a copy in the old format.
7. Check the result: every byte placed, and each object equal to the original except for the cut. Then compare its
   script blocks with those the server wrote without the mod. In this case 18,551 of 20,733 were identical and the
   others differed only in values.
8. With the server stopped and its folder copied, replace the files. At the next start, before anyone joins, look
   for the stamp and the number of items you expect in each file, and for 0 lines of
   `Scripted variables corrupted upon` in the script log.

What that server did with the converted files:

- The first start had 0 of those lines, against 20,936 in the start after the removal.
- It reported 41 of the 153 objects of `vehicles.bin` as failed (`Corrupted stream after`). They were among 67 objects
  whose second end offset had not been corrected. The next save still had all 41, and the next start reported none.
- In the first save that the server made, compared object by object, nothing was missing from the 19,128 objects that
  are not inside another. Of the 1,761 that are, one was missing.
- A converted character was played for four minutes with no warning, and its 10 items were saved with the same values.

## Items kept outside `storage_1/data`

[EXACT][CLAIM-PERS-REMOVED-MOD-SIDE-FILES] Some mods put items away in files of their own and keep there everything
`OnStoreSave` wrote, with the removed mod's bytes inside. Converting the world does not touch those files, and
neither does a start in uninstall mode while the items stay put away. What the bytes do depends on the format.
(offline_tested, 2026-12-25)

- **One file per item.** Bytes at the end of the file do no harm if the reader stops after `OnStoreLoad`. Virtual
  Storage Module 1.0.3 does (`VSMStoreComponent.OnRestore`). It keeps each item in
  `storage_1/virtual/<class>_<id>/ctx/<number>.vsm`: the storage version and then what `OnStoreSave` wrote. In the
  six files of one server the text of the removed mod was the last thing. In a weapon, a magazine or a grenade it
  would be in the middle, because the subclass writes after it.
- **Many items in one stream.** Everything after the first cut point shifts. A garage mod had one file per vehicle:
  273 files with 13,075 vehicles and items, each with the text in the middle. The same cut could be made offline, with
  every item of the file's own list found, but for old vehicles
  [it is not enough](#what-was-put-away-long-ago).

To find such files, look in the profile and mission folders for binary files that hold the
[CF frame](cf-modstorage.md#framing) of an item. Convert them before anyone takes the items out.

`<id>` in the folder name is the record's 16-byte id read as four little-endian `i32`, written one after another
without the minus signs. With it you can check that every folder still has its container in the world.

### What was put away long ago

[EXACT][CLAIM-PERS-PUT-AWAY-OLD-FORMAT] What is put away keeps the format that **every** mod had that day, not only the
removed one. Those 273 vehicles had been in the garage for three to seven months. Since then another mod had moved its
data into the CF frame, and vehicles had come to save eleven more values. It showed only when the server put a vehicle
away itself, with the converted files already in place. (offline_tested, 2026-12-26)

Before you use converted files of this kind:

1. Have today's server write a sample: put one vehicle away and leave another in the world (`vehicles.bin`). Compare
   your files with them value by value. Only ids, dates and names should differ.
2. Check that every class in the files still exists. 53 of the 273 vehicles were of 35 classes that were gone. A player
   took one of those out: it left the player's list, and the next save of the world did not have it.
3. Count with the lists of the players, not with the files. This mod leaves the file behind when a vehicle is taken
   out, and only 141 of the 273 were still in a list.
4. Take one vehicle out and read the script log before anyone else uses the garage. With CF 1.5.9, look for
   `Corrupt modstorage header`: by [its check](cf-modstorage.md#the-three-compatibility-cuts), it would reject all 273
   as they were. No game has tried it.

The 220 vehicles whose class exists were converted again, now to today's format, and only offline. **No game has loaded
them.**

Such files are often in the profile folder. Deleting `storage_1` to start a new world does not empty the garages, banks
or groups that a mod keeps there.
