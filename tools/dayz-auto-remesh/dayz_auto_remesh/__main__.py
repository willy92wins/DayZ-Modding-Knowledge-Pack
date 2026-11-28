import argparse
import json
import sys

from . import __version__
from .gates import evaluate
from .runner import BAKE_SIZES, BACKENDS, SCHEMA_VERSION, run_job


def _gate(args):
    try:
        with open(args.result, "r", encoding="utf-8") as stream:
            result = json.load(stream)
    except (OSError, ValueError) as error:
        return _invalid("cannot read result document: %s" % (error,))
    if not isinstance(result, dict):
        return _invalid("result document is not a JSON object")
    if (
        "schema_version" in result
        and result["schema_version"] != SCHEMA_VERSION
    ):
        return _invalid(
            "expected schema_version %s" % (SCHEMA_VERSION,)
        )
    if not any(key in result for key in ("status", "topo", "geo")):
        return _invalid("result document has no measurable content")
    report = evaluate(
        result,
        max_tris=args.max_tris,
        max_p95_pct=args.max_p95,
        max_pieces=args.max_pieces,
    )
    sys.stdout.write(json.dumps(report, sort_keys=True) + "\n")
    return 0 if report["verdict"] == "PASS" else 1


def _invalid(message):
    sys.stdout.write(
        json.dumps({"verdict": "INVALID", "error": message}, sort_keys=True)
        + "\n"
    )
    return 2


def _parser():
    parser = argparse.ArgumentParser(prog="dayz-auto-remesh")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="drive Smart Remesh headless")
    run.add_argument("--blender", required=True)
    run.add_argument("--input", required=True)
    run.add_argument("--out-dir", required=True)
    run.add_argument("--target-faces", type=int, default=5000)
    run.add_argument("--backend", choices=BACKENDS, default="AUTO")
    run.add_argument(
        "--bake-size", type=int, choices=BAKE_SIZES, default=0
    )
    run.add_argument("--profile-dir")
    run.add_argument("--timeout", type=int, default=900)

    gate = commands.add_parser("gate", help="judge a result document")
    gate.add_argument("--result", required=True)
    gate.add_argument("--max-tris", type=int, default=None)
    gate.add_argument("--max-p95", type=float, default=0.5)
    gate.add_argument("--max-pieces", type=int, default=1)
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.command == "run":
        return run_job(
            blender=args.blender,
            input_path=args.input,
            out_dir=args.out_dir,
            target_faces=args.target_faces,
            backend=args.backend,
            bake_size=args.bake_size,
            profile_dir=args.profile_dir,
            timeout=args.timeout,
        )
    if args.command == "gate":
        return _gate(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
