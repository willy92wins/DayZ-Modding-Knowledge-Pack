"""Offline contracts. Expected offsets were counted independently of the reader."""
import contextlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

import pytest

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / "tools"
sys.path[:0] = [str(TOOLS), str(HERE)]
import examples as ex
import playersdb_blob as api


def partition(result, data):
    spans = result["fields"] + result["unknown"]
    pos = 0
    for part in sorted(spans, key=lambda x: x["offset"]):
        assert part["offset"] == pos and part["length"] > 0
        pos += part["length"]
    assert pos == result["byte_length"] == len(data)
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("fixture", [ex.blob, ex.nested, ex.legacy, ex.arrays, ex.extras])
def test_partition_and_all_truncations(fixture):
    data = fixture()
    partition(api.decode_blob(data), data)
    for n in range(len(data)):
        with pytest.raises(api.DecodeError):
            api.decode_blob(data[:n])


def test_offsets_and_opaque_parent():
    result = api.decode_blob(ex.nested())
    assert result["stats"] == {"playtime": 18.5, "mdf_demo_state": 1.0}
    assert result["alive"] is None
    char = result["character"]
    assert char["classname"] == "Survivor_Demo"
    assert char["position"] == [32.5, 6.25, 73.75]
    assert char["storage_version"] == 144
    assert char["state"]["stats"]["energy"] == 740
    assert char["state"]["stats"]["water"] == 330
    assert char["state"]["agents"]["2"]["count"] == 350
    assert char["state"]["bleeding"] == [{"bit": 2, "time": 9, "type": 0}]
    bag, flask = result["inventory"]
    kit, = bag["children"]
    bandage, = kit["children"]
    assert result["object_count"] == 4
    assert [(x["classname"], x["slot"], x["offset"], x["length"]) for x in
            (bag, kit, bandage, flask)] == [
        ("DemoPack", "Back", 209, 209), ("FirstAidKit", "cargo", 274, 144),
        ("BandageDressing", "cargo", 338, 80), ("DemoFlask", "HND", 418, 76)]
    assert flask["cargo"] is None
    assert (bandage["cargo"]["row"], bandage["cargo"]["column"],
            bandage["cargo"]["flip"]) == (2, 0, True)
    assert kit["cargo"]["column"] == 2 and kit["cargo"]["row"] == 1
    assert bandage["state"]["quantity"] == 2
    assert bandage["state"]["quickbar"] == 6
    assert flask["state"]["quantity"] == 275
    assert flask["state"]["liquid_type"] == 512
    assert flask["state"]["temperature"] == 12.5
    assert bag["state"] is None and kit["state"]["quickbar"] == -1
    assert kit["state"].get("quantity") is None
    assert (261, 9) in {(r["offset"], r["length"]) for r in result["unknown"]}


def test_legacy_mod_and_fruit():
    result = api.decode_blob(ex.legacy())
    char = result["character"]
    assert char["storage_version"] == 142
    assert "thermal_bias" not in char["state"]["stats"]
    assert len(char["state"]["agents"]) == 9
    vest, = result["inventory"]
    assert vest["state"]["cf"]["version"] == 5
    assert vest["state"]["cf"]["mods"][0]["version"] == 7
    fruit, = vest["children"]
    assert fruit["state"]["food"]["stage"] == 1
    assert fruit["state"]["food"]["decay_timer"] == 999
    assert fruit["state"]["quickbar"] == 3


def test_false_cf_and_opaque_script():
    result = api.decode_blob(ex.blob(script=ex.player(life=5, shaved=0)))
    assert result["character"]["state"]["life_stage"] == 5
    assert result["character"]["state"].get("cf") is None
    node = ex.item(2, "Unknown", "Top", ex.BASE, extra=b"\x81unknown")
    data = ex.blob([node], script=b"\x01\x04\xca")
    result = api.decode_blob(data)
    assert result["character"]["state"] is None
    assert result["inventory"][0]["classname"] == "Unknown"
    assert {3, 8}.issubset({r["length"] for r in result["unknown"]})
    partition(result, data)


def test_extra_profiles_and_modifiers():
    row = api.decode_blob(ex.extras())
    assert row["character"]["state"]["modifier_ids"] == [23]
    power, bottle, bag, tent, view, clean = [x["state"] for x in row["inventory"]]
    assert power["energy"]["amount"] == 65 and power["quantity"] == 45
    assert power["energy"]["passive"] and power["energy"]["plugged"]
    assert bottle["food"] == {"decay_timer": 0.0, "last_stage": 0}
    assert "quantity" not in bottle and "liquid_type" not in bottle
    assert bag["blood_type_visible"] is True
    assert (tent["tent_state"], tent["opening_mask"]) == (1, 7)
    assert view["optic_mode"] == 2 and clean["cleanness"] == 1


def test_native_counts_and_consistency():
    data = ex.arrays()
    result = api.decode_blob(data)
    a, b, c = result["inventory"]
    assert a["native"]["unit_count"] == 16
    assert b["native"]["groups"] == [0, 2]
    # A lone empty-array marker is indistinguishable from a script byte.
    assert result["status"] == "unsupported" and c["native"] is None
    assert {"field": "native.unsupported", "offset": 474, "length": 1} in result["unknown"]
    bad = data[:235] + b"\x11" + data[236:]
    result = api.decode_blob(bad)
    assert result["inventory"][0]["native"] is None
    assert (234, 98) in {(r["offset"], r["length"]) for r in result["unknown"]}
    partition(result, bad)


@pytest.mark.parametrize("data", ex.corrupt().values(), ids=ex.corrupt().keys())
def test_negative_fixtures(data):
    with pytest.raises(api.DecodeError, match="offset"):
        api.decode_blob(data)


@pytest.mark.parametrize("pos,length", [
    (30, 170), (34, 37), (38, 1 << 16 | 2), (94, 255), (98, 102),
    (205, 1), (209, 208), (233, 34), (253, 30), (270, 2),
    (274, 145), (334, 0), (338, 0xffffffff), (370, 39),
    (414, 1), (418, 77), (490, 0xffffffff)
])
def test_bad_internal_boundaries(pos, length):
    data = ex.nested()
    with pytest.raises(api.DecodeError):
        api.decode_blob(data[:pos] + ex.u32(length) + data[pos + 4:])


@pytest.mark.parametrize("pos,length,end", [(257, 8, 270), (397, 12, 414)])
def test_short_scripts_in_nested_tree(pos, length, end):
    data = ex.nested()
    bad = data[:pos] + ex.u32(length) + data[pos + 4:]
    result = api.decode_blob(bad)
    assert result["status"] == "unsupported" and result["object_count"] == 4
    assert {"offset": end - 1, "length": 1, "field": "native.unsupported"} in result["unknown"]
    partition(result, bad)


@pytest.mark.parametrize("tail,cut", [(b"\x01\x80", 1), (b"\x81\x00", 2),
                                      (b"\x80", 1), (b"\xd7\x00", 2),
                                      (b"\x81\x80", 2), (b"\x82\x80\x80", 3)])
def test_native_decoys(tail, cut):
    data = ex.shortened(tail, cut)
    result = api.decode_blob(data)
    assert result["status"] == "unsupported"
    assert result["inventory"][0]["native"] is None
    assert {"offset": len(data) - 4 - cut, "length": cut,
            "field": "native.unsupported"} in result["unknown"]
    assert not any(x["field"].startswith("native.") for x in result["fields"])
    partition(result, data)


def test_native_empty_slot_has_a_record():
    item = ex.item(2, "DemoSlots", "Slot", ex.BASE, extra=b"\x81\x81\xff\xc7")
    data = ex.blob([item])
    result = api.decode_blob(data)
    assert result["status"] == "ok"
    assert result["inventory"][0]["native"] == {"unit_count": 0, "groups": [0]}
    partition(result, data)


def test_unknown_native_preserves_tree():
    extra = b"\xd8\x01\x2c" + bytes(10)
    child = ex.item(3, "Inner", "Slot", ex.BASE)
    parent = ex.item(2, "Outer", "Body", ex.BASE, extra=extra, children=[child])
    sibling = ex.item(4, "Binoculars", "View", ex.BASE + b"\x02")
    data = ex.blob([parent, sibling])
    result = api.decode_blob(data)
    assert result["status"] == "unsupported"
    outer, view = result["inventory"]
    assert outer["native"] is None and outer["children"][0]["classname"] == "Inner"
    assert view["state"]["optic_mode"] == 2
    assert {"offset": data.index(extra), "length": len(extra),
            "field": "native.unsupported"} in result["unknown"]
    partition(result, data)


def test_bad_text_depth_and_trailing_bytes():
    d = ex.nested()
    node = ex.item(2, "Bag", "Body", ex.BASE)
    for _ in range(40):
        node = ex.item(2, "Case", "cargo", ex.BASE, loc=(0, 0, 0, 0), children=[node])
    for bad in (d + b"\0", d[:16] + b"\xff" + d[17:], d[:43] + b"\x80" + d[44:],
                d[:2] + ex.fp(float("nan")) + d[6:],
                ex.blob(stats=[("a", 0), ("a", 1)]), ex.blob([node])):
        with pytest.raises(api.DecodeError):
            api.decode_blob(bad)


@pytest.fixture
def folder():
    with tempfile.TemporaryDirectory(dir=HERE) as path:
        yield Path(path)


def database(path):
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE DB_Versions(Id INTEGER PRIMARY KEY, Structure INTEGER)")
        db.execute("INSERT INTO DB_Versions VALUES(1, 0)")
        db.execute("CREATE TABLE Players(Id INTEGER PRIMARY KEY, Alive INTEGER NOT NULL,"
                   " UID CHAR(64) UNIQUE NOT NULL, Data BLOB)")
        db.executemany("INSERT INTO Players VALUES(?, ?, ?, ?)",
                       [(1, 0, "private-a", ex.nested()), (2, 1, "private-b", ex.nested()),
                        (3, 0, "private-c", None)])
        db.commit()


def cli(*args):
    return subprocess.run([sys.executable, "-B", str(TOOLS / "playersdb_blob.py"), *args],
                          text=True, capture_output=True, timeout=10)


def test_read_only_db_and_null(folder, monkeypatch):
    path = folder / "safe #1%.db"
    database(path)
    before = path.read_bytes()
    connect = sqlite3.connect
    calls = []

    def spy(target, **kw):
        assert kw["uri"] and "mode=ro" in target
        con = connect(target, **kw)
        con.set_trace_callback(calls.append)
        return con

    monkeypatch.setattr(sqlite3, "connect", spy)
    report = api.read_db(path)
    assert calls and "UID" not in " ".join(calls).upper()
    rows = report["players"]
    assert [r["alive"] for r in rows] == [False, True, False]
    assert rows[0]["inventory"] == rows[1]["inventory"]
    assert rows[2]["status"] == "no_data" and rows[2].get("inventory") is None
    result = cli(path, "--id", "2")
    assert result.returncode == 0 and result.stderr == ""
    assert json.loads(result.stdout)["players"] == [rows[1]]
    assert "private-" not in json.dumps(report)
    assert before == path.read_bytes() and list(folder.iterdir()) == [path]


def test_no_decoy_children():
    decoy = ex.item(8, "Hidden", "Test", ex.BASE)
    obj = ex.item(4, "Outer", "Body", b"\xfe" + decoy)
    data = ex.blob([obj, obj], script=ex.player(broken=True))
    report = api.decode_blob(data)
    assert [n["classname"] for n in report["inventory"]] == ["Outer", "Outer"]
    assert report["object_count"] == 2
    partition(report, data)


def test_empty_snapshot_and_invalid_locations(folder):
    db = folder / "empty.db"
    database(db)
    with contextlib.closing(sqlite3.connect(db)) as con:
        con.execute("DELETE FROM Players")
        con.commit()
    assert api.read_db(db) == {"players": [], "structure": 0}
    for slot, loc in (("Back", (0, 0, 2, 0)), ("cargo", (0, 0, -1, 0)),
                      ("cargo", (0, 3, 0, 0))):
        with pytest.raises(api.DecodeError):
            api.decode_blob(ex.blob([ex.item(2, "Bag", slot, ex.BASE, loc=loc)]))


def test_refuse_sidecars_and_bad_rows(folder):
    db = folder / "offline.db"
    database(db)
    with contextlib.closing(sqlite3.connect(db)) as con:
        con.execute("UPDATE Players SET Data = ? WHERE Id=1", (ex.nested()[:-2],))
        con.commit()
    first, second, third = api.read_db(db)["players"]
    assert first["id"] == 1 and first["alive"] is False
    assert first["status"] == "error" and "offset" in first["error"]
    assert "inventory" not in first
    assert second["status"] == "ok" and third["status"] == "no_data"
    assert api.read_db(db, 2)["players"][0]["id"] == 2
    db.with_name("offline.db-wal").touch()
    with pytest.raises(api.DecodeError, match="sidecar"):
        api.read_db(db, 2)


def test_cli_fail_closed_and_raw(folder):
    missing = folder / "missing.db"
    db = folder / "snapshot.db"
    raw = folder / "example.bin"
    database(db)
    raw.write_bytes(ex.nested())
    assert json.loads(cli(raw, "--blob").stdout)["object_count"] == 4
    raw.write_bytes(ex.corrupt()["truncated"])
    for args in ((raw, "--blob"), (missing,), (db, "--id", "999")):
        result = cli(*args)
        assert result.returncode != 0 and not result.stdout
        assert "Traceback" not in result.stderr and json.loads(result.stderr)["error"]
    assert not missing.exists()
    with contextlib.closing(sqlite3.connect(db)) as con:
        con.execute("UPDATE DB_Versions SET Structure = 7")
        con.commit()
    with pytest.raises(api.DecodeError):
        api.read_db(db)


@pytest.mark.parametrize("kind", ["stomach", "opaque", "vanilla"])
def test_cf_items_by_object(kind):
    player = ex.player(cf=True)
    assert player[98] == 0
    script = {"stomach": player[:98] + bytes([api.MAX_STOMACH_ITEMS + 1]) + player[99:],
              "opaque": b"\xff", "vanilla": ex.player()}[kind]
    data = ex.blob(ex.cf_items(), script=script)
    result = api.decode_blob(data)
    assert (result["character"]["state"] is None) == (kind != "vanilla")
    tent, view, goggles = result["inventory"]
    apple, = tent["children"]
    assert (tent["state"]["tent_state"], tent["state"]["opening_mask"]) == (1, 7)
    assert (view["state"]["optic_mode"], goggles["state"]["optic_mode"]) == (2, 3)
    assert apple["state"]["quantity"] == 75.0 and apple["state"]["quickbar"] == 3
    assert apple["state"]["food"]["decay_timer"] == 999
    for node in (tent, view, goggles, apple):
        assert node["state"]["cf"] == {"version": 5, "mods": []}
    offsets = [x["offset"] for x in result["fields"]
               if x["field"] in ("tent_state", "opening_mask", "optic_mode")]
    assert [data[i] for i in offsets] == [1, 7, 2, 3]
    partition(result, data)


def test_vanilla_food_stage_five():
    # Stage and selection collide with the first two bytes of a CF profile.
    script = ex.BASE + b"\x05\x00\x02\x01\xc8\x00\x00\x03"
    pear = ex.item(2, "Pear", "Body", script)
    data = ex.blob([pear])
    result = api.decode_blob(data)
    state = result["inventory"][0]["state"]
    assert "cf" not in state
    assert state["food"] == {"stage": 5, "selection": 0, "texture": 2, "material": 1,
                             "encoding": {"decay_timer": {"tag": "c8", "code": 0}},
                             "last_stage": 3}
    partition(result, data)
    opaque = api.decode_blob(ex.blob([pear], script=b"\xff"))
    assert opaque["inventory"][0]["state"] is None


@pytest.mark.parametrize("name,suffix", [
    ("MediumTent", b"\x05\x00"), ("Binoculars", b"\x05"),
    ("NVGoggles", b"\x05\x02\x01"), ("Binoculars", b"\x05\x00\x02\x06"),
    ("Unknown", b"\x05\x00"),
])
def test_cf_ambiguous_is_opaque(name, suffix):
    script = ex.BASE + suffix
    data = ex.blob([ex.item(2, name, "Back", script)], script=b"\xff")
    result = api.decode_blob(data)
    assert result["inventory"][0]["state"] is None
    start = len(data) - 4 - len(script)
    assert {"offset": start, "length": len(script),
            "field": "script.unsupported"} in result["unknown"]
    assert not any(start <= f["offset"] < start + len(script) for f in result["fields"])
    partition(result, data)


def test_quantized_reals():
    result = api.decode_blob(ex.nested())
    stats = result["character"]["state"]["stats"]
    assert "heat_comfort" not in stats
    assert stats["encoding"]["heat_comfort"] == {"tag": "c8", "code": 9232}
    assert stats["tremor"] == 0.0 and type(stats["tremor"]) is float
    kit, = result["inventory"][0]["children"]
    bandage, = kit["children"]
    state = bandage["state"]
    assert type(state["quantity"]) is float and state["quantity"] == 2.0
    assert state["encoding"]["wet"] == {"tag": "c9", "code": 4386}
    assert state["wet"] == pytest.approx(0.0669260700389105)
    assert {(115, 3), (408, 3)} <= {(x["offset"], x["length"]) for x in result["unknown"]}


def test_quantized_item_values():
    energy = b"\xc9\x02\x01" + bytes(7)
    variables = b"\x01\x05\xc8\xab\x45\x00\xc9\xff\xff"
    script = energy + variables + b"\x00\x00\xc8\x00\x00\x01"
    data = ex.blob([ex.item(2, "WaterBottle", "HND", script)])
    result = api.decode_blob(data)
    state = result["inventory"][0]["state"]
    assert type(state["quantity"]) is float and state["quantity"] + 2 == 3.0
    assert state["encoding"]["quantity"] == {"tag": "c9", "code": 65535}
    assert "temperature" not in state
    assert state["encoding"]["temperature"] == {"tag": "c8", "code": 17835}
    assert state["energy"]["amount"] == pytest.approx(0.003936827649347677)
    assert state["energy"]["encoding"]["amount"] == {"tag": "c9", "code": 258}
    assert "decay_timer" not in state["food"]
    assert state["food"]["encoding"]["decay_timer"] == {"tag": "c8", "code": 0}
    partition(result, data)


def test_health_candidates():
    result = api.decode_blob(ex.nested())
    bag, flask = result["inventory"]
    bandage = bag["children"][0]["children"][0]
    assert bandage["damage"]["health01_candidate"] == pytest.approx(0.5711146715495536)
    assert flask["damage"]["health01_candidate"] == 0.0
    assert "health01_candidate" not in bag["damage"]
    assert {"offset": 394, "length": 3, "field": "damage.interpretation"} in result["unknown"]


def test_character_damage():
    data = ex.blob(damage=b"\xc9\x34\x12\xc7\x00")
    result = api.decode_blob(data)
    assert result["character"]["damage"] == {
        "offset": 66, "length": 5, "health01_candidate": pytest.approx(0.07110704203860532)}
    assert {"offset": 66, "length": 5, "field": "damage.interpretation"} in result["unknown"]
    assert result["character"]["script"]["offset"] == 75
    assert result["character"]["state"]["stats"]["energy"] == 740.0
    partition(result, data)


def test_mixed_rows_and_uid(folder):
    path = folder / "mixed.db"
    database(path)
    with contextlib.closing(sqlite3.connect(path)) as con:
        con.execute("UPDATE Players SET Data=? WHERE Id=2", (ex.blob(version=145),))
        con.execute("INSERT INTO Players VALUES(4, 1, 'private-d', CAST(x'ff' AS TEXT))")
        con.execute("INSERT INTO Players VALUES(5, 2, 'private-e', NULL)")
        con.execute("INSERT INTO Players VALUES(6, 1, 'private-f', zeroblob(?))",
                    (api.MAX_BYTES + 1,))
        con.execute("INSERT INTO Players VALUES(7, 1, 'private-g', ?)", (ex.blob(),))
        con.commit()
    batch = cli(path)
    assert batch.returncode == 0 and not batch.stderr
    rows = json.loads(batch.stdout)["players"]
    assert [r["status"] for r in rows] == ["ok", "error", "no_data", "error",
                                           "error", "error", "ok"]
    assert "145" in rows[1]["error"] and rows[4]["alive"] is None
    assert rows[-1]["inventory"] == [] and rows[-1]["id"] == 7
    assert "private-" not in batch.stdout
    for uid, expected in [("private-a", rows[0]), ("private-b", rows[1]),
                          ("private-c", rows[2])]:
        one = api.read_db(path, uid=uid)
        assert one["players"] == [expected]
        result = cli(path, "--uid", uid)
        assert result.returncode == 0 and json.loads(result.stdout) == one
        assert uid not in result.stdout + result.stderr
    with pytest.raises(api.DecodeError):
        api.read_db(path, 1, uid="private-a")
    for args in [("--uid", "private-no"), ("--uid", "private-' OR 1=1 --"),
                 ("--uid", "private-a", "--id", "1"), ("--blob", "--uid", "private-b")]:
        result = cli(path, *args)
        assert result.returncode == 2 and not result.stdout
        assert "private-" not in result.stderr


def test_cf_module_without_player():
    original = ex.legacy()
    assert original[160:163] == b"\x00\x02\x00"  # ladder flag, version, count
    data = original[:160] + b"\x01" + original[161:]
    result = api.decode_blob(data)
    assert result["character"]["state"] is None
    vest, = result["inventory"]
    assert vest["state"]["cf"]["mods"] == [{"version": 7, "types": [4, 0]}]
    apple, = vest["children"]
    assert apple["state"]["food"]["stage"] == 1
    partition(result, data)


def test_empty_count_and_cut_are_identical():
    item = ex.item(2, "CustomItem", "Body", ex.BASE, extra=b"\x80")
    data = ex.blob([item])
    assert data == ex.shortened(b"\x80", 1)
    result = api.decode_blob(data)
    assert result["status"] == "unsupported" and result["inventory"][0]["native"] is None


# A mod (here: an int, a float and a 0/1 int) appends its own stats after the
# vanilla table. The modifier and agent records that follow are the anchor.
MOD_STATS = b"\xd1\x7f\x16" + ex.real(20) + b"\x01"


@pytest.mark.parametrize("cf", [False, True])
def test_mod_extra_stats_before_modifiers(cf):
    data = ex.blob(script=ex.player(cf=cf, extra=MOD_STATS))
    result = api.decode_blob(data)
    state = result["character"]["state"]
    assert state is not None
    assert state["extra_stats"] == [{"type": "int", "value": 5759},
                                    {"type": "real", "value": 20.0},
                                    {"type": "int", "value": 1}]
    assert state["stats"]["energy"] == 740 and state["agents"]["2"]["count"] == 350
    assert ("cf" in state) == cf
    partition(result, data)


def test_vanilla_player_has_no_extra_stats():
    state = api.decode_blob(ex.blob()).get("character")["state"]
    assert state["extra_stats"] == []


def test_more_extra_stats_than_the_cap_stay_unknown():
    fits = ex.blob(script=ex.player(extra=b"\x7e" * api.MAX_EXTRA_STATS))
    assert len(api.decode_blob(fits)["character"]["state"]["extra_stats"]) == api.MAX_EXTRA_STATS
    over = ex.blob(script=ex.player(extra=b"\x7e" * (api.MAX_EXTRA_STATS + 1)))
    assert api.decode_blob(over)["character"]["state"] is None


def bare_cf_items():
    return [ex.item(2, "Rag", "Body", ex.BASE + b"\x05\x00"),
            ex.item(3, "Battery9V", "Body", ex.BASE + b"\x05\x00")]


def test_cf_prefix_confirms_bare_cf_items_when_the_player_tail_fails():
    player = ex.player(cf=True)
    assert player[98] == 0
    broken = player[:98] + bytes([api.MAX_STOMACH_ITEMS + 1]) + player[99:]
    data = ex.blob(bare_cf_items(), script=broken)
    result = api.decode_blob(data)
    assert result["character"]["state"] is None
    for node in result["inventory"]:
        assert node["state"]["cf"] == {"version": 5, "mods": []}
    partition(result, data)


def test_bare_cf_items_stay_unconfirmed_without_a_cf_player():
    result = api.decode_blob(ex.blob(bare_cf_items(), script=b"\xff"))
    assert all(node["state"] is None for node in result["inventory"])


def stomach_at(player):
    return player.index(b"\xd2" + ex.u32(987654)) + 5


def test_stomach_contents_are_read():
    player = ex.player()
    at = stomach_at(player)
    assert player[at] == 0
    food = b"\xd2" + bytes.fromhex("52049d03") + b"\x00\x1e"
    script = player[:at] + b"\x02" + food + food + player[at + 1:]
    data = ex.blob(script=script)
    state = api.decode_blob(data)["character"]["state"]
    assert state["stomach_count"] == 2
    assert state["stomach"][0] == {"packed": 0x039d0452, "agents": 0, "temperature": 30}
    partition(api.decode_blob(data), data)


def test_stomach_count_over_the_cap_stays_unknown():
    player = ex.player()
    at = stomach_at(player)
    script = player[:at] + bytes([api.MAX_STOMACH_ITEMS + 1]) + player[at + 1:]
    assert api.decode_blob(ex.blob(script=script))["character"]["state"] is None


def test_timed_and_untimed_modifiers():
    # Morphine (43) with attached time 300, broken legs (23), saline (30) with 1000.
    mods = b"\x03" + b"\x2b" + ex.compact(300) + b"\x17" + b"\x1e" + ex.compact(1000)
    data = ex.blob(script=ex.player(extra=MOD_STATS, mods=mods))
    result = api.decode_blob(data)
    state = result["character"]["state"]
    assert state["modifiers"] == [{"id": 43, "attached_time": 300}, {"id": 23},
                                  {"id": 30, "attached_time": 1000}]
    assert state["modifier_ids"] == [43, 23, 30]
    partition(result, data)


@pytest.mark.parametrize("mods", [b"\x01\x05", b"\x02\x17\x17"])
def test_unknown_or_repeated_modifier_stays_unknown(mods):
    data = ex.blob(script=ex.player(mods=mods))
    assert api.decode_blob(data)["character"]["state"] is None
