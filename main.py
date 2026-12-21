"""RAMForge entry point. Spawned workers never import Qt or construct windows."""

import multiprocessing as mp
import os

for key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"


def main():
    import argparse

    from hardware import cpu_ids

    parser = argparse.ArgumentParser(
        description="RAMForge desktop and headless benchmark"
    )
    parser.add_argument("--cli", action="store_true", help="Run without the desktop")
    parser.add_argument(
        "--single", action="store_true", help="Only the chosen count, one trial"
    )
    parser.add_argument("--mode", choices=["matrix", "images"], default="matrix")
    parser.add_argument("--mib", type=int, default=128)
    parser.add_argument("--workers", type=int, default=min(4, len(cpu_ids())))
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--csv", help="CSV results path")
    parser.add_argument("--save", help="Save final transformed output as .npy")
    args = parser.parse_args()
    if not args.cli:
        from gui import launch

        return launch()
    from benchmark import Config, export_csv, run

    def report(kind, value):
        if kind in ("status", "result", "finished"):
            print(kind, value, flush=True)

    try:
        results = run(
            Config(args.mode, args.mib, args.workers, args.rounds, args.repeats),
            not args.single,
            report,
            save=args.save,
        )
        if args.csv:
            export_csv(args.csv, results)
    except (ValueError, RuntimeError, OSError, MemoryError) as exc:
        parser.error(str(exc) or "Insufficient memory")


if __name__ == "__main__":
    mp.freeze_support()
    raise SystemExit(main())
