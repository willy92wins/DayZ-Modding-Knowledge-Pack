"""Read a standalone DayZ players.db snapshot or one Players.Data blob."""
import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
import sys
import uuid

MAX_BYTES = 16 * 1024 * 1024
MAX_OBJECTS = 4096
MAX_DEPTH = 32
MAX_FIELDS = 200_000
IDENTIFIER = re.compile(rb"[A-Za-z_][A-Za-z_0-9.:-]*")


class DecodeError(ValueError):
    """Invalid framing, unsupported version or inconsistent snapshot."""


class Reader:
    """Absolute cursor capped by the immediately enclosing record."""

    def __init__(self, data, start=0, end=None, spans=None):
        self.data = data
        self.pos = self.start = start
        self.end = len(data) if end is None else end
        self.spans = [] if spans is None else spans

    @property
    def left(self):
        return self.end - self.pos

    def require(self, ok, reason):
        if not ok:
            raise DecodeError(f"offset {self.pos}: {reason}")

    def take(self, n, field, unknown=False):
        self.require(0 <= n <= self.left, f"{field} exceeds enclosing record")
        p = self.pos
        if n:
            self.require(len(self.spans) < MAX_FIELDS, "field limit")
            self.spans.append((p, n, field, unknown))
            self.pos += n
        return self.data[p:self.pos]

    def opaque(self, field):
        self.take(self.left, field, True)

    def number(self, fmt, field):
        return struct.unpack(fmt, self.take(struct.calcsize(fmt), field))[0]

    def u32(self, field):
        return self.number("<I", field)

    def block(self, field):
        n = self.u32(field + ".length")
        self.require(n <= self.left, f"invalid {field} length")
        start = self.pos
        self.pos += n
        return Reader(self.data, start, self.pos, self.spans)

    def done(self):
        self.require(not self.left, "unconsumed bytes in framed record")

    def name(self, field):
        n = self.number("<B", field + ".length")
        value = self.take(n, field)
        self.require(IDENTIFIER.fullmatch(value), f"invalid {field}")
        return value.decode("ascii")

    def f32(self, field):
        value = self.number("<f", field)
        self.require(math.isfinite(value), "non-finite float")
        return value

    def peek(self):
        self.require(self.left, "missing tag")
        return self.data[self.pos]

    def integer(self, field):
        tag = self.number("<B", field)
        if tag < 128 or tag == 255:
            return -1 if tag == 255 else tag
        self.require(tag in (0xd1, 0xd2), "unsupported compact integer")
        return self.number("<h" if tag == 0xd1 else "<i", field + ".value")

    def flag(self, field):
        value = self.integer(field)
        self.require(value in (0, 1), f"invalid {field}")
        return bool(value)

    def real(self, field, target=None):
        """Store only numeric values. Keep quantization metadata beside them."""
        key = field.rsplit(".", 1)[-1]
        tag = self.peek()
        if tag in (0xc8, 0xc9):
            code = int.from_bytes(self.take(3, field, True)[1:], "little")
            if target is not None:
                target.setdefault("encoding", {})[key] = {"tag": f"{tag:02x}", "code": code}
            if tag == 0xc8:
                return  # No supported scale, even for code zero.
            value = code / 65535
        else:
            self.require(tag in (0xc7, 0xca), "unsupported compact float")
            self.take(1, field)
            value = 0.0 if tag == 0xc7 else self.f32(field + ".value")
        if target is not None:
            target[key] = value

    def array_size(self, field):
        tag = self.number("<B", field)
        if tag == 0xd7:
            return self.number("<B", field + ".count")
        self.require(0x80 <= tag <= 0x8f, "unsupported array count")
        return tag - 0x80

    def try_profile(self, parser):
        """Commit a recognition only if the entire bounded profile matches."""
        probe = Reader(self.data, self.pos, self.end)
        try:
            result = parser(probe)
            probe.done()
        except DecodeError:
            return None
        self.require(len(self.spans) + len(probe.spans) <= MAX_FIELDS, "field limit")
        self.spans.extend(probe.spans)
        self.pos = probe.pos
        return result


def variables(r):
    flags = r.integer("var_flags")
    r.require(flags in (0, 1), "unknown variable flags")
    mask = r.integer("var_mask") if flags else 0
    r.require(not mask & ~0x9d and bool(mask) == bool(flags), "unsupported mask")
    out = {"mask": mask}
    if mask & 4:
        r.real("temperature", out)
        out["frozen"] = r.flag("frozen")
    for bit, field in ((1, "quantity"), (8, "wet")):
        if mask & bit:
            r.real(field, out)
    if mask & 16:
        out["liquid_type"] = r.integer("liquid_type")
    if mask & 128:
        out["cleanness"] = r.integer("cleanness")
    return out


def cf_storage(r):
    """Observed CF v5 subset. No string content, mod key or hash is exported."""
    version = r.integer("cf.version")
    count = r.integer("cf.count")
    r.require(version == 5 and count in (0, 1), "unsupported CF profile")
    mods = []
    for _ in range(count):
        r.integer("cf.hash_a")
        r.integer("cf.hash_b")
        v = r.integer("cf.mod_version")
        n = r.integer("cf.entries")
        r.require(v >= 0 and 0 <= n <= 64, "invalid CF module")
        types = []
        for _ in range(n):
            kind = r.integer("cf.type")
            if kind == 4:
                r.require(r.peek() == 0xa0, "unsupported CF string")
                r.take(1, "cf.empty_string", True)
            elif kind == 0:
                r.flag("cf.bool")
            else:
                r.require(False, "unsupported CF type")
            types.append(kind)
        mods.append({"version": v, "types": types})
    return {"version": version, "mods": mods}



MAX_EXTRA_STATS = 16
MAX_STOMACH_ITEMS = 64


# Vanilla eModifiers ids (4_World/Classes/PlayerModifiers/eModifiers.c).
# Persistent modifiers that track their attached time write it after the id
# (ModifiersManager.OnStoreSave); 12 and 23 are persistent without a time.
TIMED_MODIFIERS = frozenset({16, 17, 26, 30, 34, 35, 41, 42, 43, 44, 45, 50, 59})
UNTIMED_MODIFIERS = frozenset({12, 23})


def modifiers(r):
    count = r.integer("modifier_count")
    r.require(0 <= count <= len(TIMED_MODIFIERS | UNTIMED_MODIFIERS), "unsupported modifiers")
    found = []
    for _ in range(count):
        modifier = r.integer("modifier_id")
        r.require(modifier in TIMED_MODIFIERS | UNTIMED_MODIFIERS
                  and all(m["id"] != modifier for m in found), "unsupported modifier")
        entry = {"id": modifier}
        if modifier in TIMED_MODIFIERS:
            entry["attached_time"] = r.integer("modifier.attached_time")
        found.append(entry)
    return found


def _tail_after_stats(r, version):
    """Modifiers and agents: the strong anchor that follows the stat table."""
    modifiers(r)
    expected = {1 << n for n in range(11 if version == 144 else 9)}
    seen = set()
    for _ in range(len(expected)):
        key = r.integer("agent.id")
        r.require(key in expected and key not in seen, "unexpected agent")
        seen.add(key)
        r.integer("agent.count")
        r.real("agent.resistance")


def extra_stats(r, version):
    """Scalars a mod appends to the stat table, found by the anchor after them."""
    extra = []
    for _ in range(MAX_EXTRA_STATS + 1):
        probe = Reader(r.data, r.pos, r.end)
        try:
            _tail_after_stats(probe, version)
            return extra
        except DecodeError:
            pass
        if r.peek() in (0xc7, 0xc8, 0xc9, 0xca):
            box = {}
            r.real("stat.extra_real", box)
            extra.append({"type": "real", "value": box.get("extra_real")})
        else:
            extra.append({"type": "int", "value": r.integer("stat.extra_int")})
    r.require(False, "too many extra stats")


def player_script(r, version, has_cf):
    out = variables(r)
    if has_cf:
        out["cf"] = cf_storage(r)
    for field in ("life_stage", "last_shaved_seconds", "bloody_hands"):
        out[field] = r.integer(field)
    out["blood_type_visible"] = r.flag("blood_type_visible")
    out["life_blood_type"] = r.integer("life_blood_type")
    names = ["heat_comfort", "tremor", "wet", "energy", "water", "diet",
             "stamina", "specialty", "blood_type", "toxicity", "heat_buffer"]
    if version == 144:
        names.append("thermal_bias")
    stats = {}
    for name in names:
        if name in ("wet", "blood_type"):
            stats[name] = r.integer(name)
        else:
            r.real(name, stats)
    out["stats"] = stats
    out["extra_stats"] = extra_stats(r, version)

    # A modded modifier, or one with custom fields, stays unsupported.
    out["modifiers"] = modifiers(r)
    out["modifier_ids"] = [m["id"] for m in out["modifiers"]]
    agents = {}
    expected = {1 << n for n in range(11 if version == 144 else 9)}
    for _ in range(len(expected)):
        key = r.integer("agent.id")
        r.require(key in expected and str(key) not in agents, "unexpected agent")
        agent = {"count": r.integer("agent.count")}
        r.real("agent.resistance", agent)
        agents[str(key)] = agent
    out["agents"] = agents
    r.require(r.array_size("symptoms") == 0, "non-empty symptom array")
    out["symptoms"] = []
    bits = r.integer("bleeding_mask") & 0xffffffff
    out["bleeding"] = [{"bit": i, "time": r.integer("bleeding.time"),
                        "type": r.integer("bleeding.type")}
                       for i in range(32) if bits & (1 << i)]
    out["stomach_checksum"] = r.integer("stomach.checksum")
    count = r.integer("stomach.count")
    r.require(0 <= count <= MAX_STOMACH_ITEMS, "unsupported stomach count")
    # PlayerStomach.OnStoreSave: packed stage/id/amount, agents, temperature.
    out["stomach"] = [{"packed": r.integer("stomach.packed"),
                       "agents": r.integer("stomach.agents"),
                       "temperature": r.integer("stomach.temperature")}
                      for _ in range(count)]
    out["stomach_count"] = count
    out["broken_legs"] = r.integer("broken_legs")
    out["persistence_flags"] = r.integer("persistence_flags")
    out["on_ladder"] = r.flag("on_ladder")
    r.require(not out["on_ladder"], "ladder position")
    r.require(r.integer("arrow.version") == 2 and r.integer("arrow.count") == 0,
              "unsupported arrow list")
    out["arrow_count"] = 0
    if version == 144:
        r.real("resistance_time", out)
    return out


def food_script(r, staged):
    food = {}
    if staged:
        for field in ("stage", "selection", "texture", "material"):
            food[field] = r.integer("food." + field)
    r.real("food.decay_timer", food)
    food["last_stage"] = r.integer("food.last_stage")
    return food


def item_script(r, classname, player_cf):
    out = {}
    if r.peek() in (0xc7, 0xc8, 0xc9, 0xca):
        energy = {}
        r.real("energy.amount", energy)
        for field in ("passive", "switched_on", "plugged"):
            energy[field] = r.flag("energy." + field)
        for _ in range(4):
            r.integer("energy.source_part")
        out["energy"] = energy
    out.update(variables(r))
    out["quickbar"] = r.integer("quickbar") if r.flag("has_quickbar") else None
    out["agents"] = r.integer("item.agents")
    staged = classname in ("Apple", "Plum", "Pear", "Zucchini", "Figs")
    unstaged = classname in ("WaterBottle", "GlassBottle", "Pajka",
                              "SodaCan_Cola", "SodaCan_Fronta")
    if r.left and r.peek() == 5:
        # Stage 5 can look like CF. Only a confirmed vanilla player and a
        # complete food profile justify that reading. Never fall back to a
        # tent or optic field after a failed CF probe.
        if staged and player_cf is False:
            food = r.try_profile(lambda p: food_script(p, True))
            if food is not None:
                out["food"] = food
                return out
        out["cf"] = cf_storage(r)

    subclass_start = r.pos
    if staged or unstaged:
        out["food"] = food_script(r, staged)
    elif classname == "BloodBagEmpty":
        out["blood_type_visible"] = r.flag("blood_type_visible")
    elif classname == "MediumTent":
        out["tent_state"] = r.integer("tent_state")
        out["opening_mask"] = r.integer("opening_mask")
    elif classname in ("NVGoggles", "Binoculars"):
        out["optic_mode"] = r.integer("optic_mode")
    if "cf" in out and not player_cf:
        # Without corroboration an empty CF header alone is ambiguous.
        r.require(out["cf"]["mods"] or r.pos > subclass_start, "unconfirmed CF header")
        r.done()
    r.opaque("script.subclass_or_mod")
    return out


def unit_array(r, grouped):
    """Match complete native arrays by structure, independent of class names."""
    count = r.array_size("native.count")
    groups = []
    slot_count = 0
    for _ in range(count if grouped else 1):
        slots = r.array_size("native.slots") if grouped else count
        slot_count += slots
        occupied = 0
        for _ in range(slots):
            tag = r.peek()
            r.require(tag == 0xd2 or (grouped and tag == 0xff), "unknown unit")
            r.take(5 if tag == 0xd2 else 1, "native.unit_code", True)
            r.real("native.unit_scalar")
            if tag != 0xff:
                occupied += 1
        groups.append(occupied)
    # Counts alone can be stray script bytes. An empty slot still has a record.
    r.require(slot_count > 0, "ambiguous native boundary")
    return {"unit_count": sum(groups), "groups": groups if grouped else None}


def entity_data(r, version, classname=None, player_cf=None):
    key = uuid.UUID(bytes=r.take(16, "uuid"))
    out = {"id_candidate": str(key)}
    damage = r.block("damage")
    out["damage"] = {"offset": damage.start, "length": damage.left}
    if damage.left:
        if damage.peek() == 0xc9 and damage.left >= 3:
            code = int.from_bytes(damage.data[damage.pos+1:damage.pos+3], "little")
            out["damage"]["health01_candidate"] = code / 65535
        elif damage.peek() == 0xc7:
            out["damage"]["health01_candidate"] = 0.0
        damage.opaque("damage.interpretation")
    script = r.block("script")
    out["script"] = {"offset": script.pos, "length": script.left}
    if classname is None:
        state = script.try_profile(lambda p: player_script(p, version, False))
        if state is None:
            state = script.try_profile(lambda p: player_script(p, version, True))
    else:
        state = script.try_profile(lambda p: item_script(p, classname, player_cf))
    script.opaque("script.unsupported")
    out["state"] = state
    return out


def inventory(r, version, player_cf, budget, depth=0):
    count = r.u32("child_count")
    r.require(not count or depth < MAX_DEPTH, "nesting limit")
    r.require(count <= min(budget[0], r.left // 4), "invalid object count")
    budget[0] -= count
    nodes = []
    for _ in range(count):
        start = r.pos
        obj = r.block("object")
        name = obj.name("classname")
        index = obj.take(1, "location.index_candidate", True)[0]
        flip_byte = obj.number("<B", "location.flip")
        obj.require(flip_byte in (0, 1), "invalid rotation flag")
        flip = bool(flip_byte)
        row = obj.number("<h", "location.row")
        col = obj.number("<h", "location.column")
        slot = obj.name("slot")
        cargo = None
        if slot == "cargo":
            obj.require(row >= 0 and col >= 0, "negative cargo coordinate")
            cargo = {"row": row, "column": col, "flip": flip,
                     "index_candidate": index}
        else:
            obj.require((row, col) == (-1, -1) and not flip, "invalid slot location")
        payload = obj.block("payload")
        node = {"offset": start, "length": obj.end - start, "classname": name,
                "slot": slot, "cargo": cargo, "payload_offset": payload.pos,
                "payload_length": payload.left}
        node.update(entity_data(payload, version, name, player_cf))
        node["native"] = None
        if payload.left:
            # Only commit a complete profile, including its count. The outer
            # payload already supplies a safe boundary for an unknown suffix.
            if node["state"] is not None:
                node["native"] = payload.try_profile(lambda p: unit_array(p, False))
                if node["native"] is None:
                    node["native"] = payload.try_profile(lambda p: unit_array(p, True))
            payload.opaque("native.unsupported")
        node["children"] = inventory(obj, version, player_cf, budget, depth + 1)
        obj.done()
        nodes.append(node)
    return nodes



def _player_cf_prefix(data, script):
    """CF header right after the variables of a character whose state failed later."""
    probe = Reader(data, script["offset"], script["offset"] + script["length"])
    try:
        variables(probe)
        cf = cf_storage(probe)
        probe.integer("life_stage")
    except DecodeError:
        return None
    return True if cf["version"] == 5 else None


def decode_blob(data):
    """Return one complete tree. Never scan for the next apparent classname."""
    if not isinstance(data, bytes) or len(data) > MAX_BYTES:
        raise DecodeError("offset 0: expected bounded binary data")
    r = Reader(data)
    if r.number("<H", "signature") != 2:
        raise DecodeError("offset 0: unsupported signature")
    xyz = [r.f32("position." + axis) for axis in "xyz"]
    r.take(2, "orientation_candidate", True)
    char = {"position": xyz, "classname": r.name("character.classname")}
    body = r.block("character")
    table = body.block("stats")
    table.take(2, "stats.prefix", True)
    count = table.number("<H", "stats.count")
    table.require(count <= min(4096, table.left // 6), "invalid statistic count")
    stats = {}
    for _ in range(count):
        name = table.name("stat.key")
        table.require(name not in stats, "duplicate statistic")
        stats[name] = table.f32("stat.value")
    table.done()
    version = body.u32("storage_version")
    if version not in (142, 144):
        raise DecodeError(f"offset {body.pos-4}: unsupported storage version {version}")
    char["storage_version"] = version
    char.update(entity_data(body, version))
    body.done()
    budget = [MAX_OBJECTS]
    if char["state"] is not None:
        player_cf = "cf" in char["state"]
    else:
        player_cf = _player_cf_prefix(data, char["script"])
    tree = inventory(r, version, player_cf, budget)
    r.done()
    fields, unknown = [], []
    cursor = 0
    for start, n, field, opaque in r.spans:
        if start != cursor:
            raise DecodeError(f"offset {cursor}: internal coverage error")
        target = unknown if opaque else fields
        target.append({"offset": start, "length": n, "field": field})
        cursor += n
    r.require(cursor == len(data), "internal coverage error")
    partial = any(x["field"] == "native.unsupported" for x in unknown)
    return {"status": "unsupported" if partial else "ok",
            "byte_length": len(data), "alive": None,
            "character": char, "stats": stats, "inventory": tree,
            "object_count": MAX_OBJECTS - budget[0],
            "fields": fields, "unknown": unknown}


def read_db(path, player_id=None, *, uid=None):
    """Read a standalone snapshot. UID is an optional filter, never a result."""
    if uid is not None and player_id is not None:
        raise DecodeError("choose a single player filter")
    if uid is not None and (not isinstance(uid, str) or not uid):
        raise DecodeError("invalid player filter")
    path = Path(path).resolve(strict=True)
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal", "-shm")):
        raise DecodeError("snapshot has SQLite sidecars")
    uri = path.as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("SELECT Id, Structure FROM DB_Versions LIMIT 2").fetchall() != [(1, 0)]:
            raise DecodeError("unsupported DB_Versions")
        # Never materialize oversized blobs or try to decode arbitrary TEXT.
        sql = ("SELECT CASE WHEN typeof(Id) = 'integer' THEN Id END, "
               "CASE WHEN Alive IN (0, 1) THEN Alive END, typeof(Data), "
               "CASE WHEN typeof(Data) = 'blob' AND length(Data) <= ? THEN Data END "
               "FROM Players")
        args = [MAX_BYTES]
        if player_id is not None:
            sql += " WHERE Id = ?"
            args.append(player_id)
        elif uid is not None:
            sql += " WHERE UID = ?"
            args.append(uid)
        rows = []
        for rid, alive, kind, data in db.execute(sql + " ORDER BY Id", args):
            if rid is None or alive is None:
                row = {"status": "error", "error": "invalid row metadata"}
            elif kind == "null":
                row = {"status": "no_data"}
            elif data is None:
                row = {"status": "error", "error": "invalid or oversized Data"}
            else:
                try:
                    row = decode_blob(data)
                except DecodeError as error:
                    row = {"status": "error", "error": str(error)}
            row.update(id=rid, alive=None if alive is None else bool(alive))
            rows.append(row)
        if (player_id is not None or uid is not None) and not rows:
            raise DecodeError("player not found")
    return {"structure": 0, "players": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="offline snapshot or raw blob")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--id", type=int, help="select one local Players.Id")
    mode.add_argument("--uid", help="filter by exact Players.UID without exporting it")
    mode.add_argument("--blob", action="store_true", help="read raw Players.Data")
    args = parser.parse_args()
    try:
        if args.blob:
            with args.path.open("rb") as stream:
                result = decode_blob(stream.read(MAX_BYTES + 1))
        else:
            result = read_db(args.path, args.id, uid=args.uid)
        print(json.dumps(result, allow_nan=False))
    except (DecodeError, OSError, sqlite3.Error, OverflowError) as error:
        message = str(error) if isinstance(error, DecodeError) else type(error).__name__
        print(json.dumps({"error": message}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
