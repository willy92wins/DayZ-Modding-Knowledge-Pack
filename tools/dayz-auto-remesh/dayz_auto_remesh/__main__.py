import argparse
import json
import sys

from . import __version__, engine_pins
from .gates import evaluate
from .runner import (
    BAKE_SIZES,
    BACKENDS,
    LEGACY_BACKENDS,
    SCHEMA_VERSION,
    SOLID_MODES,
    SR_MODES,
    UV_MODES,
    run_job,
)


def _gate(args):
    try:
        with open(args.result, "r", encoding="utf-8") as stream:
            result = json.load(stream)
    except (OSError, ValueError) as error:
        return _invalid("cannot read result document: %s" % (error,))
    if not isinstance(result, dict):
        return _invalid("result document is not a JSON object")
    if result.get("schema_version") != SCHEMA_VERSION:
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


def _crease_candidates(value):
    try:
        values = [int(part.strip()) for part in str(value).split(",")
                  if part.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError(
            "crease candidates must be comma-separated integers"
        )
    if not values:
        raise argparse.ArgumentTypeError("crease candidates is empty")
    if any(item < 0 for item in values):
        raise argparse.ArgumentTypeError(
            "crease candidates must be non-negative"
        )
    return values


def _fetch_engine(args):
    platform = args.platform
    if platform == "auto":
        platform = engine_pins.detect_platform()
    try:
        binary = engine_pins.fetch_engine(
            platform=platform, dest=args.dest
        )
    except engine_pins.EngineFetchError as error:
        sys.stderr.write("%s: %s\n" % (error.code, error.message))
        return 5
    except OSError as error:
        sys.stderr.write("FETCH_FAILED: %s\n" % (error,))
        return 5
    sys.stdout.write(binary + "\n")
    return 0


def _parser():
    parser = argparse.ArgumentParser(prog="dayz-auto-remesh")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="drive a remesh backend headless")
    run.add_argument("--blender", required=True)
    run.add_argument("--input", required=True)
    run.add_argument("--out-dir", required=True)
    run.add_argument("--target-faces", type=int, default=5000)
    run.add_argument(
        "--backend",
        choices=BACKENDS + LEGACY_BACKENDS,
        default="smartremesh",
    )
    run.add_argument("--sr-mode", choices=SR_MODES, default="AUTO")
    run.add_argument(
        "--bake-size", type=int, choices=BAKE_SIZES, default=0
    )
    run.add_argument("--profile-dir")
    run.add_argument("--timeout", type=int, default=900)

    run.add_argument(
        "--engine", help="Instant Meshes executable (open backend)"
    )
    run.add_argument("--engine-sha256")
    run.add_argument("--engine-timeout", type=int, default=120)
    run.add_argument("--engine-budget", type=int, default=600)
    run.add_argument(
        "--crease-candidates", type=_crease_candidates, default=[30, 45, 60]
    )
    run.add_argument("--uv", choices=UV_MODES, default="auto")
    run.add_argument("--solid", choices=SOLID_MODES, default="auto")
    run.add_argument("--holes-max-sides", type=int, default=200)

    gate = commands.add_parser("gate", help="judge a result document")
    gate.add_argument("--result", required=True)
    gate.add_argument("--max-tris", type=int, default=None)
    gate.add_argument("--max-p95", type=float, default=0.5)
    gate.add_argument("--max-pieces", type=int, default=1)

    fetch = commands.add_parser(
        "fetch-engine", help="download and verify Instant Meshes"
    )
    fetch.add_argument(
        "--platform",
        choices=("auto",) + engine_pins.PLATFORMS,
        default="auto",
    )
    fetch.add_argument("--dest")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.command == "run":
        backend = args.backend
        sr_mode = args.sr_mode
        if backend in LEGACY_BACKENDS:
            sys.stderr.write(
                "warning: --backend %s is the obsolete Smart Remesh mode "
                "spelling; use --backend smartremesh --sr-mode %s\n"
                % (backend, backend)
            )
            sr_mode = backend
            backend = "smartremesh"
        return run_job(
            blender=args.blender,
            input_path=args.input,
            out_dir=args.out_dir,
            target_faces=args.target_faces,
            backend=backend,
            sr_mode=sr_mode,
            bake_size=args.bake_size,
            profile_dir=args.profile_dir,
            timeout=args.timeout,
            engine=args.engine,
            engine_sha256=args.engine_sha256,
            engine_timeout=args.engine_timeout,
            engine_budget=args.engine_budget,
            crease_candidates=args.crease_candidates,
            uv=args.uv,
            solid=args.solid,
            holes_max_sides=args.holes_max_sides,
        )
    if args.command == "gate":
        return _gate(args)
    if args.command == "fetch-engine":
        return _fetch_engine(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
