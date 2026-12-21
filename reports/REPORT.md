# Benchmark report

**CSC-334 Assignment 04 · RAMForge**

## Question and method

How much does increasing the process count reduce elapsed kernel time for a fixed input? Each sweep used one shared allocation, one fixed input and a fresh pool for each worker count. A worker signalled readiness after attaching and exercising the kernel on one row or frame. Each configuration then ran three trials in the same pool. The median reduces sensitivity to an unusually fast or slow trial.

The execution environment exposed nine logical CPUs, approximately 9.73 GiB RAM and a 4.9 GiB shared memory mount. It reported an AMD EPYC 9V74 processor, Debian 13, Python 3.12.16, NumPy 2.3.5 and psutil 7.2.2. The experiment used powers of two up to eight processes. It did not bind processes to cores. Timing used `time.perf_counter()`.

The measured interval runs from asynchronous task submission through collection of all task results. It includes worker scheduling and progress updates. It excludes allocation, initialization, pool startup, warm-up, pool teardown, verification and file export. Total wall time below covers the whole controller sweep including those setup and cleanup costs, through segment release, before CSV export.

![Comparison plotted from both measured CSV files](scaling.png)

## Results

| Workers | Matrix median | Speedup | Efficiency | Image median | Speedup | Efficiency |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.2816 s | 1.00× | 100.00% | 4.7483 s | 1.00× | 100.00% |
| 2 | 0.1864 s | 1.51× | 75.55% | 2.5404 s | 1.87× | 93.45% |
| 4 | 0.0848 s | 3.32× | 82.99% | 1.4695 s | 3.23× | 80.78% |
| 8 | 0.0569 s | 4.95× | 61.86% | 1.0658 s | 4.46× | 55.69% |

**Matrix.** 128 MiB, 16,384 rows × 1,024 float32 values, 24 iterations. Full sweep took 3.15 seconds. [Raw trials](matrix.csv).

**Images.** 2 GiB, 517 synthetic 1920 × 1080 grayscale frames, three gamma passes. Full sweep took 36.52 seconds. [Raw trials](images.csv).

For the eight-worker image case, S = 4.748266878 / 1.065815236 = 4.4551. Efficiency = 100 × 4.4551 / 8 = 55.69%. Each worker count produced the same final 128-bit BLAKE2b digest for a given workload. The CSV records distinct worker PIDs as a count across trials. All selected workers executed tasks in both sweeps.

## Interpretation

Eight workers gave the shortest measured median in both experiments. For images, doubling from four to eight workers saved about 0.404 seconds per batch, a 27.5% reduction. Four workers retained 80.8% efficiency. That makes four a reasonable starting point if other applications need CPU time.

The two-worker matrix trials ranged from 0.136 to 0.231 seconds. This spread helps explain why its efficiency is lower than at four workers. Different cache working sets, scheduling overhead, shared memory bandwidth and other host activity can affect scaling. These measurements alone cannot isolate which factor dominated. A short trial can save less time than it takes to create the pool.

## Limits and repeatability

The test used synthetic inputs, ascending worker counts, a virtualized environment and only three trials per point. The comparison measures strong scaling of the kernels. It does not quantify a speed advantage over disk I/O or pickled arrays. No swapping guarantee can be inferred. The GUI recording used a separate 512 MiB matrix run, with screen capture active.

Use the [README commands](../README.md#run-from-a-terminal) to repeat the measurements. Record your hardware, versions and available shared memory alongside new CSVs. For a stronger experiment, repeat sweeps in alternate orders and collect more trials. To rebuild this plot from the bundled exports run `python reports/plot.py`.
