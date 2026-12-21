# RAMForge

**CSC-334 · Parallel and Distributed Computing · Assignment 04**

Run a numerical transform or a full-HD image batch in shared RAM. Compare worker counts on the same input and watch CPU load, memory use and execution time as each measurement arrives.

![RAMForge running a matrix benchmark](screenshots/dashboard.png)

[Watch the 9-second demo](demos/execution.gif) · [Benchmark report](reports/REPORT.md) · [Viva guide](docs/VIVA.md) · [Submission steps](docs/SUBMISSION.md)

## Start on Windows

Extract the project first. Open PowerShell in the folder containing `main.py`. Use 64-bit Python 3.11 or 3.12. These commands use the virtual environment directly so PowerShell activation is optional.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

On later launches, run only the last command. For a double-click launcher, use `Start-Windows.bat` after installing the dependencies.

## Start on Linux or macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

PyQt6 provides the desktop interface. The GUI needs a graphical session. On a headless machine use the CLI below. The initial package installation needs network access. After installation both workloads run offline.

## First experiment

1. Keep **Matrix features**, choose 128 MiB, 24 iterations and three trials. Choose four workers or the highest available count if smaller.
2. Click **Run benchmark**. With four selected, the controller tests 1, 2 and 4 processes. The chart and table update after each count. Use the chart menu to switch between execution time, speedup and efficiency.
3. Watch **System load**. Each gauge represents one logical CPU available to this process. The history covers the most recent 60 half-second samples. The shared buffer display changes after initialization and returns to zero when released.
4. Click **Export CSV** before starting another job. A new run clears the table. **Run once** skips the sweep and uses a single trial. With multiple workers it leaves speedup and efficiency blank because that run has no baseline.
5. For a larger test choose **1080p image batch** and 2 GiB if available. It fits 517 grayscale frames plus their outputs. A smaller budget automatically reduces the frame count. Cancel stops outstanding work and preserves completed rows.

![Processing in progress](screenshots/processing.png)

## Run from a terminal

Use the virtual environment's Python. Lower `--workers` to fit the available logical CPUs. Reduce `--mib` for a smaller shared memory limit.

```bash
python main.py --cli --mode matrix --mib 128 --workers 8 --rounds 24 --repeats 3 --csv local-matrix.csv
python main.py --cli --mode images --mib 2048 --workers 8 --rounds 3 --repeats 3 --csv local-images.csv
python main.py --cli --single --workers 1 --mib 8 --rounds 2 --save output.npy
python -m unittest discover -v
```

The optional `--save` writes the last output to a NumPy file after measurement. At large sizes this can consume substantial disk space. Normal runs discard the array after verification. All CSV files contain the individual trials, median, worker count, number of distinct task PIDs, input dimensions in rows or frames, iteration count, allocation, ratios and output checksum.

## How the data moves

```text
Qt main thread       settings, graphs and psutil timer
       │ signals
Controller QThread   allocation → initialization → sweep → verification → cleanup
       │                                    ▲
       │ pool initializer                   │ PIDs and progress counter
       ▼                                    │
Spawned pool         worker A       worker B       worker C       …
                      │     │        │     │        │     │
Shared input          read A         read B         read C
Shared output               write A        write B        write C
```

The parent creates a named `SharedMemory` segment. Two contiguous NumPy views occupy disjoint ranges within it. Input starts at byte zero and output begins at the input byte count. Each child attaches once by name and reconstructs the views from the workload and allocation. Its input view is read-only. Tasks carry only two integer bounds. Their output slices never overlap, so no lock is needed on array writes. A separate lock protects progress increments.

The pool uses the spawn context and `map_async(..., chunksize=1)`. Up to 16 blocks per worker give faster workers opportunities to take more work. Row counts differ by at most one per block. The pool returns small process identifiers. The controller joins workers before closing and unlinking the segment, including on cancellation and exceptions.

**Zero-copy scope.** Workers share the data pages. Only small control messages and results cross the pool queues. Initialization, arithmetic, an image scratch frame, the optional file export and checksum reads still consume memory bandwidth. The OS can page shared memory under pressure. The program does not pin RAM or assign processes to specific cores.

### Data and memory

| Workload | Source and transformation | Storage |
|---|---|---|
| Matrix features | `datasets/features.npy` contains 32 × 1,024 float32 values. A seeded generator fills the remaining rows. Apply `x = sin(2.75x) + 0.15` repeatedly. | Two float32 arrays. Each row pair takes 8,192 bytes. |
| 1080p images | `datasets/ramp.png` is a generated grayscale test pattern. Each frame shifts it horizontally by 13 more pixels. Repeated gamma correction uses exponent 0.94 and rounds to 8-bit output. | Two uint8 arrays. Each frame pair takes 4,147,200 bytes. Each worker also uses one float32 scratch frame. |

The slider sets the total shared allocation, including both input and output. A partial image pair leaves unused bytes at the end. The allocation is separate from process overhead. At startup, when the CPU selection changes and after each run, the slider derives its choices from current free resources. The engine checks again before allocation. It uses at most 80% of available memory and leaves at least 512 MiB plus 64 MiB per worker outside the buffer. On Linux it also considers a readable cgroup v2 memory limit and 90% of the free space in `/dev/shm`. Concurrent programs may use memory after this check. Start small and increase gradually.

## Measured performance

![Median execution time, speedup and efficiency by worker count](reports/scaling.png)

The benchmark compares median processing times across three trials. On the measured Linux environment, eight workers reached **4.95×** on the matrix and **4.46×** on the image batch. All tested counts produced matching output digests within each workload. The screenshots show a separate 512 MiB GUI run. See the [report](reports/REPORT.md) for timing boundaries, limitations and raw results.

- Speedup = T₁ / Tₚ
- Efficiency as a percentage = 100 × speedup / p
- T₁ uses the same pool and kernel with one worker. Tₚ uses p workers.

## Code guide

| File | Responsibility |
|---|---|
| `main.py` | Spawn-safe entry point, native thread limits and CLI |
| `gui.py` | PyQt6 controls, QThread, progress, errors and CSV dialog |
| `dashboard.py`, `telemetry.py` | Graphs, host counters and live history |
| `hardware.py` | CPU affinity, worker choices and memory budget |
| `shared_engine.py` | Segment lifecycle, partitioning and process pool |
| `workloads.py` | Sample expansion and transform kernels |
| `benchmark.py` | Sweeps, median, ratios, checksum verification and CSV |
| `tests/` | Unit, multiprocessing, cleanup and offscreen GUI checks |

## Troubleshooting

- **Low shared memory limit.** On Linux inspect `df -h /dev/shm`. A container can expose less shared memory than total RAM. Reduce the slider or provision a larger shared memory mount on a machine you control.
- **Qt cannot open a display.** Use a desktop session with the Qt platform libraries installed. Use `--cli` on a server.
- **Windows spawns extra windows.** Launch `main.py` as a file and keep the main guard. Do not paste the process pool into an interactive shell.
- **Short jobs give unstable results.** Increase the allocation or iterations, close competing applications and compare several medians. Native thread environment variables are set to one in the launcher to limit nested parallelism.
- **Timeout.** Pool startup has a 90-second limit. A trial with no completed block for five minutes fails. Reduce iterations or memory for a slower machine.
