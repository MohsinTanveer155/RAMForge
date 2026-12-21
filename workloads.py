"""Numerical kernels and deterministic sample expansion."""

from pathlib import Path

import numpy as np

from hardware import MIB

DATA = Path(__file__).resolve().parent / "datasets"
WIDTH = 1024
HEIGHT, PIXELS = 1080, 1920
MODES = {"matrix": "Matrix features", "images": "1080p image batch"}


def layout(mode, mib):
    if mode == "matrix":
        return (mib * MIB // (8 * WIDTH), WIDTH), np.dtype("float32")
    if mode == "images":
        return (mib * MIB // (2 * HEIGHT * PIXELS), HEIGHT, PIXELS), np.dtype("uint8")
    raise ValueError("Unknown workload")


def initialize(src, mode, check):
    """Fill the shared view directly, using bounded temporary storage."""
    if mode == "matrix":
        seed = np.load(DATA / "features.npy", allow_pickle=False)
        rng = np.random.default_rng(334)
        for i in range(0, len(src), 1024):
            check()
            slab = src[i : i + 1024]
            rng.random(slab.shape, dtype=np.float32, out=slab)
        src[: len(seed)] = seed[: len(src)]
    else:
        from PIL import Image

        with Image.open(DATA / "ramp.png") as image:
            sample = np.asarray(image.convert("L"))
        for i, frame in enumerate(src):
            check()
            # Translated copies simulate a reproducible, moving grayscale scene.
            k = (13 * i) % PIXELS
            frame[:, : PIXELS - k] = sample[:, k:]
            frame[:, PIXELS - k :] = sample[:, :k]


def transform(src, dst, mode, rounds):
    """One disjoint block. All matrix operations write directly into output."""
    if mode == "matrix":
        for step in range(rounds):
            np.multiply(dst if step else src, 2.75, out=dst)
            np.sin(dst, out=dst)
            np.add(dst, 0.15, out=dst)
    else:
        # Each worker reuses at most one float32 frame of local scratch.
        work = np.empty(src.shape[1:], dtype=np.float32)
        for frame, result in zip(src, dst):
            np.multiply(frame, np.float32(1 / 255), out=work)
            for step in range(rounds):
                np.power(work, np.float32(0.94), out=work)
            np.multiply(work, 255, out=work)
            np.rint(work, out=work)
            np.copyto(result, work, casting="unsafe")
