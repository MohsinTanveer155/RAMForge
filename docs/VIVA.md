# RAMForge viva guide

## Three-minute demonstration

1. Open the dashboard. Point to the detected logical CPUs, system RAM and current buffer. Explain that moving the slider changes the requested size. Allocation begins when a job starts.
2. Choose the matrix, 128 MiB, 24 iterations, three trials and up to eight processes. Click **Run benchmark**. Point out the one-process baseline, the later measurements and the progress bar. If the machine is fast, use 512 MiB for a longer demonstration.
3. Switch the graph from execution time to speedup and efficiency. Compute one point by hand using the displayed times. Point out that the overall elapsed timer includes initialization and verification.
4. Export the CSV. Compare the checksums and show the trial values separated by vertical bars. Open `shared_engine.py` and explain why the worker accepts only a pair of indices.
5. Choose the image workload. At 2 GiB show the frame count. If unavailable, use a smaller size and explain the limit. Start a run, cancel it and show the buffer returning to zero.

## Questions to practise

### How does the program bypass the GIL?

In a conventional CPython build the GIL restricts simultaneous execution of Python bytecode inside one interpreter. Each spawned process has its own interpreter and GIL. NumPy can also release the GIL in native operations. A process pool therefore demonstrates process-level concurrency, although a threaded NumPy implementation could also perform well.

### Why is there a QThread as well as a Pool?

The Qt main thread repaints widgets and samples hardware. A QThread coordinates allocation, waiting and cleanup so those operations do not block the interface. Pool processes perform the numerical work. Qt signals deliver events to the GUI thread.

### What happens when a worker starts?

The initializer receives a shared memory name, mode, size, iteration count and synchronization objects. It attaches to the segment, builds two NumPy views, marks its input read-only, runs a small warm-up and sends a readiness signal. The timer starts only after every initializer has signalled.

### How can two processes access the same array?

Each process maps the same named shared memory pages into its own virtual address space. The local virtual addresses can differ. Matching dtype, dimensions and offsets make both views refer to the same underlying bytes.

### What exactly gets serialized?

Small initializer arguments, task bounds and returned PIDs use multiprocessing control channels. The raw arrays remain in shared memory. Each image worker also uses a private float32 frame for arithmetic. The phrase zero-copy describes the inter-process data path.

### Where is the output stored?

For an input of B bytes, input occupies [0, B) and output occupies [B, 2B). With a 128 MiB matrix allocation, each side is 64 MiB. A float32 row of 1,024 values takes 4,096 bytes, so 64 × 1,048,576 / 4,096 = 16,384 rows.

### Why do 517 frames fit in 2 GiB?

One grayscale frame is 1,920 × 1,080 = 2,073,600 bytes. An input and output pair uses 4,147,200 bytes. Floor division of 2,147,483,648 by 4,147,200 gives 517 complete pairs. A three-channel RGB version would require three times the frame storage.

### How are chunks formed?

Let N be the number of rows or frames and K = min(N, 16p). Block i starts at floor(iN/K) and ends before floor((i+1)N/K). The last endpoint is N. Adjacent endpoints match, proving no gaps or overlap. With 10 rows and three blocks, the ranges are [0,3), [3,6) and [6,10).

### Is scheduling static or dynamic?

The boundaries are computed in advance. Workers dynamically fetch one pending block at a time through the pool. A faster worker may finish more blocks. Small blocks improve balance but increase scheduling cost. The multiplier 16 is a design choice that could be tuned experimentally.

### Why can workers write safely without an array lock?

Each output index belongs to exactly one block. Workers read only the immutable input and their own intermediate output. The progress counter is different. Incrementing it is a read-modify-write operation on a shared value, so a lock protects it.

### Why use map_async?

It returns an AsyncResult immediately. Waiting with short timeouts lets the controller check cancellation and sample progress. Calling get also propagates worker exceptions. The controller closes the pool after success or terminates it on failure, then joins the processes.

### Why guard the entry point?

With spawn, a new interpreter imports the main module. The main guard prevents that import from recursively launching the application and creating more pools. The launcher imports Qt only for a desktop run.

### What do close and unlink do?

Close releases the current process's mapping or handle. Unlink removes the shared memory name on POSIX. On Windows the OS removes the object after the final handle closes. The parent owns cleanup and waits for workers first. Forced termination of the whole application can bypass normal cleanup.

### What is a fair baseline?

Use the same input, arithmetic and timing boundaries with one worker. In RAMForge T₁ includes pool dispatch to a single worker. It does not measure a direct call to a serial Python loop. A separate end-to-end experiment would include setup and teardown in every timing.

### Calculate speedup and efficiency.

Using the image measurements, T₁ = 4.7483 s and T₈ = 1.0658 s. Speedup is approximately 4.46×. Divide the unrounded ratio by eight and multiply by 100 for 55.69% efficiency. Efficiency is a scaling ratio. CPU utilization is a sampled measure of busy time.

### Explain Amdahl’s law.

For a fixed workload with serial fraction f, ideal speedup is 1 / (f + (1 − f)/p). If 10% remains serial, eight workers give an ideal 4.71× and infinitely many workers approach 10×. Communication, bandwidth contention and changing cache behavior complicate this simple model.

### Is this strong or weak scaling?

Strong scaling holds the total problem size fixed while the process count changes. Weak scaling holds work per process fixed. Each RAMForge sweep performs strong scaling. To study weak scaling, scale the row count with p and report time for each larger job.

### Why might adding workers slow the program down?

Scheduling and synchronization consume time. Workers can compete for caches and memory bandwidth. Logical CPUs can share execution resources. Small jobs may finish before every worker processes a block. Compare active PIDs and trial times in the CSV.

### Does the slider guarantee no swapping?

No. It checks available resources and reserves headroom, but the OS manages paging and other processes can allocate concurrently. The slider covers shared arrays only. Interpreter memory, Qt, temporary image storage and the OS have separate costs.

### How is correctness established?

The final output after each worker count is hashed and compared with the first count. This detects a discrepancy across counts. A common algorithm bug could still produce matching digests. The tests also check sample outputs against independent formulas, partition coverage and cleanup.

### Is this distributed computing?

This project demonstrates shared-memory parallelism on one machine. A multi-host design would need a transport or distributed runtime and a strategy to move or partition data across hosts. A local shared memory name alone cannot provide remote access.

## Code to locate quickly

| Question | Open |
|---|---|
| Allocation, offset and cleanup | `shared_engine.py` → `dataset`, `views` |
| Chunk boundaries and lock | `shared_engine.py` → `blocks`, `_compute` |
| Pool, timing and abort | `shared_engine.py` → `timed_pass` |
| Speedup, checksum and CSV | `benchmark.py` → `run`, `export_csv` |
| Kernel mathematics | `workloads.py` → `transform` |
| Hardware limits | `hardware.py` → `budget` |
| Qt thread safety | `gui.py` → `Job`, `Window.receive` |
| Live per-core measurements | `telemetry.py` → `Telemetry.sample` |

Practise explaining the design in your own words. For a live code change, try reducing the chunk multiplier from 16 to 8, rerun the tests and compare trial times while keeping the input fixed.
