import importlib.util
import math
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).parents[1] / "dayz_ui_lab" / "render.py"
_spec = importlib.util.spec_from_file_location("dayz_ui_lab_iter_floats_test", MODULE_PATH)
assert _spec is not None and _spec.loader is not None
_render = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_render)
_iter_floats = _render._iter_floats


class IterFloatsTests(unittest.TestCase):
    def assert_same_sequence(self, actual, expected):
        self.assertEqual(len(actual), len(expected))
        for got, want in zip(actual, expected):
            self.assertIs(got, want)

    def test_top_level_and_special_floats_preserve_identity(self):
        neg_zero = -0.0
        nan = float("nan")
        pos_inf = float("inf")
        neg_inf = -float("inf")
        values = [0.0, neg_zero, nan, pos_inf, neg_inf]

        result = list(_iter_floats(values))
        self.assert_same_sequence(result, values)
        self.assertEqual(math.copysign(1.0, result[1]), -1.0)
        self.assertTrue(math.isnan(result[2]))
        self.assertEqual(math.copysign(1.0, result[3]), 1.0)
        self.assertEqual(math.copysign(1.0, result[4]), -1.0)

        for value in values:
            with self.subTest(value=value):
                self.assert_same_sequence(list(_iter_floats(value)), [value])

    def test_dict_keys_sorted_lists_in_order_nested_and_once(self):
        f_a = 1.0
        f_aa = 2.0
        f_b = 3.0
        f_nested_a = 4.0
        f_nested_z = 5.0
        tree = {
            "b": [f_b, {"z": f_nested_z, "a": f_nested_a}],
            "a": f_aa,
            "aa": f_a,
        }

        result = list(_iter_floats(tree))
        self.assert_same_sequence(
            result,
            [f_aa, f_a, f_b, f_nested_a, f_nested_z],
        )

    def test_aliased_float_is_yielded_each_time(self):
        shared = 7.5
        tree = [shared, {"x": shared, "a": [shared]}, []]

        result = list(_iter_floats(tree))
        self.assertEqual(len(result), 3)
        for got in result:
            self.assertIs(got, shared)

    def test_empty_scalar_and_non_traversed_values(self):
        f = 1.25
        ignored = [
            [],
            {},
            None,
            True,
            False,
            0,
            1,
            "text",
            b"bytes",
            1 + 2j,
            (f,),
            [()],
            {"x": []},
            {f},
            frozenset((f,)),
        ]

        for value in ignored:
            with self.subTest(value=repr(value)):
                self.assertEqual(list(_iter_floats(value)), [])

    def test_scalar_leaves_do_not_hide_neighbor_floats(self):
        first = 8.0
        second = 9.0
        payload = {
            "a": [None, True, False, 0, 1, "x", b"y", first, second],
            "b": {"empty": [], "nested": [(), {}]},
        }

        result = list(_iter_floats(payload))
        self.assert_same_sequence(result, [first, second])

    def test_custom_iterables_are_not_traversed(self):
        class CustomIterable:
            def __iter__(self):
                raise AssertionError("must not traverse non-container iterable")

        self.assertEqual(list(_iter_floats(CustomIterable())), [])

    def test_lazy_generator_and_exact_container_iteration(self):
        first = 1.0
        second = 2.0

        values = [first]
        gen = _iter_floats(values)
        values.append(second)
        self.assert_same_sequence(list(gen), [first, second])

        mapping = {"b": second}
        gen = _iter_floats(mapping)
        mapping["a"] = first
        self.assert_same_sequence(list(gen), [first, second])

        started = []

        class CountingList(list):
            def __iter__(self):
                started.append("started")
                return super().__iter__()

        obj = CountingList([first])
        gen = _iter_floats(obj)
        self.assertEqual(started, [])
        self.assertIs(next(gen), first)
        self.assertEqual(started, ["started"])

    def test_original_first_error_and_malformed_containers(self):
        class BadList(list):
            def __iter__(self):
                raise ValueError("first")

        f = 5.0

        gen = _iter_floats({"b": f, "a": BadList()})
        with self.assertRaisesRegex(ValueError, "^first$"):
            next(gen)

        gen = _iter_floats({"b": BadList(), "a": f})
        self.assertIs(next(gen), f)
        with self.assertRaisesRegex(ValueError, "^first$"):
            next(gen)

        mixed_keys = {1: f, "a": f}
        gen = _iter_floats(mixed_keys)
        with self.assertRaises(TypeError):
            next(gen)

        class BadDict(dict):
            def __iter__(self):
                raise RuntimeError("keys")

        with self.assertRaisesRegex(RuntimeError, "^keys$"):
            next(_iter_floats(BadDict()))

    def test_subclass_and_custom_fallback_behaviour(self):
        class MyFloat(float):
            pass

        sub = MyFloat(1.5)
        result = list(_iter_floats([sub]))
        self.assertEqual(len(result), 1)
        self.assertIs(result[0], sub)

        class ReverseList(list):
            def __iter__(self):
                for index in range(len(self) - 1, -1, -1):
                    yield list.__getitem__(self, index)

        first = 1.0
        second = 2.0
        result = list(_iter_floats(ReverseList([first, second])))
        self.assert_same_sequence(result, [second, first])

        calls = []

        class RecordingDict(dict):
            def __getitem__(self, key):
                calls.append(key)
                return super().__getitem__(key)

        mapping = RecordingDict({"b": second, "a": first})
        result = list(_iter_floats(mapping))
        self.assert_same_sequence(result, [first, second])
        self.assertEqual(calls, ["a", "b"])

        class EqualityTrapMeta(type):
            def __eq__(cls, other):
                raise AssertionError("metaclass equality was used")

        class Opaque(metaclass=EqualityTrapMeta):
            pass

        result = list(_iter_floats([Opaque(), first, Opaque(), second]))
        self.assert_same_sequence(result, [first, second])


if __name__ == "__main__":
    unittest.main()
