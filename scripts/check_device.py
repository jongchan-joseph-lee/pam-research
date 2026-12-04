"""Environment check: Python, torch, accelerator, and a quick matmul + STFT timing.

Run with:  uv run python scripts/check_device.py
"""

import platform
import sys
import time

import torch

from pamkit.device import get_device


def timed(fn, device, n=10):
    fn()  # warm-up
    if device.type == "cuda":
        torch.cuda.synchronize()
    elif device.type == "mps":
        torch.mps.synchronize()
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    if device.type == "cuda":
        torch.cuda.synchronize()
    elif device.type == "mps":
        torch.mps.synchronize()
    return (time.perf_counter() - t0) / n * 1000


def main():
    print(f"python   : {sys.version.split()[0]} ({platform.system()} {platform.machine()})")
    print(f"torch    : {torch.__version__}")
    dev = get_device()
    print(f"device   : {dev}")
    if dev.type == "cuda":
        p = torch.cuda.get_device_properties(0)
        print(f"gpu      : {p.name}, {p.total_memory / 1024**3:.1f} GB VRAM")
        print(f"cuda     : {torch.version.cuda}, bf16 supported: {torch.cuda.is_bf16_supported()}")
    elif dev.type == "mps":
        print("gpu      : Apple GPU via Metal (MPS), unified memory")

    a = torch.randn(4096, 4096, device=dev)
    ms = timed(lambda: a @ a, dev)
    print(f"matmul   : 4096x4096 fp32 = {ms:.1f} ms  ({2 * 4096**3 / ms / 1e9:.1f} TFLOPS)")

    # 60 s of 48 kHz audio -> STFT, a typical PAM front-end step
    x = torch.randn(48000 * 60, device=dev)
    win = torch.hann_window(2048, device=dev)
    ms = timed(lambda: torch.stft(x, 2048, 512, window=win, return_complex=True), dev)
    print(f"stft     : 60 s @ 48 kHz, nfft 2048, hop 512 = {ms:.1f} ms")
    print("OK")


if __name__ == "__main__":
    main()
