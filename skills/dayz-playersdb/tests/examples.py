"""Independent, synthetic wire examples. No game files or player identifiers."""
import struct


def u32(value):
    return struct.pack("<I", value)


def lp(text):
    raw = text.encode("ascii")
    return bytes([len(raw)]) + raw


def size(data):
    return u32(len(data)) + data


def fp(value):
    return struct.pack("<f", value)


def real(value):
    return b"\xca" + fp(value)


def compact(n):
    if 0 <= n < 128:
        return bytes([n])
    return b"\xd1" + struct.pack("<h", n)


def series(nodes):
    return u32(len(nodes)) + b"".join(nodes)


def entity(tag, damage, script):
    uuid = bytes.fromhex("00000000 0000 4000 8000 0000000000") + bytes([tag])
    return uuid + size(damage) + size(script)


def item(tag, name, slot, script, *, loc=None, damage=b"", extra=b"", children=()):
    if loc is None:
        loc = (0, 0, -1, -1)
    payload = entity(tag, damage, script) + extra
    pos = struct.pack("<BBhh", *loc)
    return size(lp(name) + pos + lp(slot) + size(payload) + series(children))


def player(version=144, cf=False, life=2, shaved=9, broken=False, extra=b"", mods=None):
    # Non-default values distinguish the ordering of fields.
    result = b"\x01\x04" + real(35.5) + b"\x00"
    if cf:
        result += b"\x05\x00"
    result += bytes([life, shaved, 1, 0, 4])
    result += b"\xc8\x10\x24\xc7\x01"
    result += b"".join(real(n) for n in (740, 330, 2100, 87))
    result += b"\xc7\x08\xc7\xc7"
    if version == 144:
        result += b"\xc7"
    result += extra  # scalars a mod appends to the stat table
    if mods is None:
        mods = b"\x01\x17" if broken else b"\x00"
    result += mods
    for bit in range(11 if version == 144 else 9):
        result += compact(1 << bit) + compact(350 if bit == 1 else 0) + b"\xc7"
    result += b"\x80\x04\x09\x00"  # symptoms, bleeding bit 2 and its pair
    result += b"\xd2" + u32(987654) + b"\x00\x01\x00\x00\x02\x00"
    return result + (b"\xc7" if version == 144 else b"")


def blob(nodes=(), *, version=144, script=None, stats=(), damage=b""):
    if script is None:
        script = player(version)
    table = struct.pack("<HH", 0, len(stats))
    table += b"".join(lp(key) + fp(val) for key, val in stats)
    state = size(table) + u32(version) + entity(1, damage, script)
    header = struct.pack("<HfffH", 2, 32.5, 6.25, 73.75, 120)
    return header + lp("Survivor_Demo") + size(state) + series(nodes)


BASE = b"\x00\x01\xff\x00"


def nested():
    bandage = item(4, "BandageDressing", "cargo",
                   b"\x01\x09" + real(2) + b"\xc9\x22\x11\x01\x06\x00",
                   loc=(0, 1, 2, 0), damage=b"\xc9\x34\x92")
    kit = item(3, "FirstAidKit", "cargo", BASE, loc=(0, 0, 1, 2),
               children=[bandage])
    bag = item(2, "DemoPack", "Back", b"\x91DemoText", children=[kit])
    bottle = item(5, "DemoFlask", "HND",
                  b"\x01\x15" + real(12.5) + b"\x00" + real(275) +
                  compact(512) + b"\x01\x01\x00", damage=b"\xc7")
    return blob([bag, bottle], stats=[("playtime", 18.5), ("mdf_demo_state", 1)])


def legacy():
    fruit = item(3, "Apple", "cargo",
                 b"\x01\x04" + real(17) + b"\x00\x01\x03\x00\x05\x00" +
                 b"\x01\x02\x03\x04" + real(999) + b"\x01", loc=(0, 0, 0, 1))
    # Synthetic CF stream with one mod, two typed entries and zero-length text.
    cf = b"\x05\x01\xd2" + u32(100001) + b"\xd2" + u32(100002)
    cf += b"\x07\x02\x04\xa0\x00\x01"
    top = item(2, "DemoVest", "Vest", BASE + cf, children=[fruit])
    return blob([top], version=142, script=player(142, cf=True))


def arrays():
    # Test the count separately from the semantic interpretation of a unit.
    one = b"\xd2" + u32(456789) + b"\xc7"
    nodes = [
        item(2, "DemoUnits", "Case", BASE, extra=b"\xd7\x10" + one * 16),
        item(3, "DemoSlots", "Slot", BASE, extra=b"\x82\x81\xff\xc8\0\0\x82" + one * 2),
        item(4, "DemoEmpty", "Slot2", BASE, extra=b"\x80"),
    ]
    return blob(nodes)


def extras():
    powered = real(65) + bytes([1, 0, 1]) + bytes(4)
    nodes = [
        item(2, "DemoCell", "Power", powered + b"\x01\x01" + real(45) + b"\x01\x02\x00"),
        item(3, "WaterBottle", "HND", BASE + b"\xc7\x00"),
        item(4, "BloodBagEmpty", "Bag", BASE + b"\x01"),
        item(5, "MediumTent", "Storage", BASE + b"\x01\x07"),
        item(6, "Binoculars", "View", BASE + b"\x02"),
        item(7, "DemoClean", "Test", b"\x01" + compact(128) + b"\x01\x01\xff\x00"),
    ]
    return blob(nodes, version=142, script=player(142, life=5, shaved=0, broken=True))


def corrupt():
    data = nested()
    return {
        "truncated": data[:-1],
        "size": data[:30] + u32(0xffffffff) + data[34:],
        "header": b"\x03" + data[1:],
        "future": blob(version=145),
    }


def cf_items():
    cf = b"\x05\x00"
    fruit = b"\x01\x05" + real(20) + b"\x00" + real(75) + b"\x01\x03\x00"
    fruit += cf + b"\x01\x02\x03\x04" + real(999) + b"\x01"
    apple = item(4, "Apple", "cargo", fruit, loc=(0, 0, 0, 0))
    return [
        item(2, "MediumTent", "Back", BASE + cf + b"\x01\x07", children=[apple]),
        item(3, "Binoculars", "HND", BASE + cf + b"\x02"),
        item(5, "NVGoggles", "View", BASE + cf + b"\x03"),
    ]


def shortened(tail, cut):
    script = BASE + tail
    data = blob([item(2, "CustomItem", "Body", script)])
    start = data.index(size(script))
    return data[:start] + u32(len(script) - cut) + data[start + 4:]
