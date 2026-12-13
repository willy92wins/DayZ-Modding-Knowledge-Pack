"""Offline CLI controls for visual calibration report evidence."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CALIBRATE = Path(__file__).resolve().parents[1] / "references" / "vr_calibrate.py"
CHECKLIST = [{"q": "left marker", "view": "profile"},
             {"q": "not scored", "skip": "unavailable"},
             {"q": "material stage"}]
ACTIVE_QUESTIONS = [CHECKLIST[0], CHECKLIST[2]]
ANSWERS = ["yes", "no"]


def ask(render, answers=ANSWERS, model="fixture", questions=ACTIVE_QUESTIONS):
    return {"mode": "ask", "model": model, "render": render,
            "answers": [{**question, "answer": answer}
                        for question, answer in zip(questions, answers)]}


class CalibrationReportTests(unittest.TestCase):
    def report(self, records, n_judged=15, labels=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checklist, verdicts, shadow = (root / f for f in
                                           ("check.json", "verdicts.json", "shadow.jsonl"))
            checklist.write_text(json.dumps(CHECKLIST), encoding="utf-8")
            verdicts.write_text(json.dumps({
                f"view-{i:02}.png": {"answers": labels[i] if labels is not None else ANSWERS}
                for i in range(n_judged)
            }), encoding="utf-8")
            shadow.write_text("".join(json.dumps(r) + "\n" for r in records),
                              encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(CALIBRATE), "report", "--checklist", str(checklist),
                 "--verdicts", str(verdicts), "--shadow", str(shadow)],
                capture_output=True, text=True, encoding="utf-8", check=True,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
        return result.stdout

    def test_shadow_round_trip_preserves_unicode_inside_records(self):
        check = r"""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
from vr_calibrate import load_shadow
from vr_score import append_shadow

records = [
    {"render": "first.png", "answers": [{"q": "left\u2028right"}]},
    {"render": "second.png", "answers": [{"q": "top\u0085bottom\u2029end"}]},
]
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "shadow.jsonl"
    for record in records:
        append_shadow(path, record)
    # Force CRLF on every platform, with a blank line and no trailing newline.
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    assert b"\xe2\x80\xa8" in raw and b"\xc2\x85" in raw and b"\xe2\x80\xa9" in raw
    path.write_bytes(b"\r\n" + raw.rstrip(b"\n").replace(b"\n", b"\r\n \t\r\n"))
    assert load_shadow(path) == records
    with path.open("ab") as fh:
        fh.write(b"\r\n{")
    try:
        load_shadow(path)
    except json.JSONDecodeError:
        pass
    else:
        raise AssertionError("malformed physical record did not fail")
"""
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", check, str(CALIBRATE.parent)],
            capture_output=True, text=True, encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_duplicates_and_truncated_answers_do_not_supply_evidence(self):
        out = self.report([ask("view-00.png", ["yes"])] * 15)
        self.assertIn("overall agreement: 0/0", out)
        self.assertNotIn("[DELEGABLE]", out)

    def test_repeated_complete_record_counts_once_and_stays_provisional(self):
        out = self.report([ask("view-00.png")] * 15, n_judged=1)
        self.assertIn("overall agreement: 2/2", out)
        self.assertEqual(out.count("[provisional]"), 2)
        self.assertNotIn("[DELEGABLE]", out)

    def test_latest_valid_record_overwrites_the_same_path(self):
        out = self.report([ask("view-00.png"), ask("view-00.png", ["no", "yes"])])
        self.assertIn("overall agreement: 0/2", out)

    def test_short_latest_record_does_not_fall_back_to_earlier_run(self):
        out = self.report([ask("view-00.png"), ask("view-00.png", ["yes"])])
        self.assertIn("overall agreement: 0/0", out)

    def test_ambiguous_render_name_is_excluded_across_models(self):
        out = self.report([ask("a/view-00.png"), ask("b/view-00.png", model="other")])
        self.assertEqual(out.count("overall agreement: 0/0"), 2)
        self.assertIn("ambiguous", out.lower())

    def test_valid_sample_floor_is_per_model(self):
        records = [ask(f"view-{i:02}.png") for i in range(15)]
        recs = records + [ask("view-00.png", model="other")]
        out = self.report(recs)
        self.assertIn("overall agreement: 30/30", out)
        self.assertEqual(out.count("[DELEGABLE]"), 2)
        self.assertEqual(out.count("[provisional]"), 2)


    def test_same_length_stale_checklists_cannot_supply_evidence(self):
        for questions in (
            ACTIVE_QUESTIONS[::-1],
            [{"q": "old left marker", "view": "profile"}, ACTIVE_QUESTIONS[1]],
            [{"q": "left marker", "view": "front"}, ACTIVE_QUESTIONS[1]],
            [{"view": "profile"}, ACTIVE_QUESTIONS[1]],
        ):
            with self.subTest(questions=questions):
                out = self.report([ask(f"view-{i:02}.png", questions=questions)
                                   for i in range(15)])
                self.assertIn("overall agreement: 0/0", out)
                self.assertIn("checklist identity", out)
                self.assertNotIn("[DELEGABLE]", out)

    def test_latest_checklist_mismatch_does_not_restore_stale_agreement(self):
        out = self.report([ask("view-00.png"),
                           ask("view-00.png", questions=ACTIVE_QUESTIONS[::-1])])
        self.assertIn("overall agreement: 0/0", out)
        self.assertIn("checklist identity", out)

    def test_matching_abstentions_cannot_make_a_question_delegable(self):
        labels = [["unsure", "no"]] * 15
        records = [ask(f"view-{i:02}.png", label) for i, label in enumerate(labels)]
        out = self.report(records, labels=labels)
        self.assertIn("overall agreement: 30/30", out)
        self.assertEqual(out.count("[DELEGABLE]"), 1)
        self.assertIn("[provisional] left marker", out)

    def test_abstentions_do_not_fill_the_definitive_sample_floor(self):
        labels = [["yes", "no"]] * 14 + [["unsure", "no"]] * 10
        records = [ask(f"view-{i:02}.png", label) for i, label in enumerate(labels)]
        out = self.report(records, n_judged=24, labels=labels)
        self.assertEqual(out.count("[DELEGABLE]"), 1)
        self.assertIn("[provisional] left marker", out)

    def test_model_abstentions_on_decisive_labels_count_as_misses(self):
        for hits in (16, 17):
            with self.subTest(hits=hits):
                labels = [["yes", "no"]] * 20 + [["unsure", "no"]] * 10
                records = [
                    ask(f"view-{i:02}.png", label if i < hits or i >= 20 else ["unsure", "no"])
                    for i, label in enumerate(labels)
                ]
                out = self.report(records, n_judged=30, labels=labels)
                self.assertEqual(out.count("[DELEGABLE]"), 1 if hits == 16 else 2)

if __name__ == "__main__":
    unittest.main()
