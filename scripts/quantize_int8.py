#!/usr/bin/env python3
"""
CysecIn Laya Intent Kit — Dynamic INT8 ONNX Quantizer & Latency Benchmark

Shrinks an exported FP32 Laya ONNX model (~840 MB) to INT8 (~210-320 MB) so it
fits comfortably inside a 1.5 GiB Cloudflare Container or serverless image with
faster CPU inference and double the monthly included GiB-hours.

Usage:
  python3 quantize_int8.py --in model.onnx --out model.int8.onnx [--benchmark]
"""

import argparse
import os
import pathlib
import sys
import time


def quantize(src: pathlib.Path, dst: pathlib.Path):
    try:
        from onnxruntime.quantization import QuantType, quantize_dynamic
    except ImportError:
        print("Install onnxruntime: pip install onnxruntime", file=sys.stderr)
        sys.exit(1)

    t0 = time.perf_counter()
    quantize_dynamic(
        model_input=str(src),
        model_output=str(dst),
        weight_type=QuantType.QInt8,
    )
    dt = time.perf_counter() - t0
    s_mb = src.stat().st_size / (1024 * 1024)
    d_mb = dst.stat().st_size / (1024 * 1024)
    print(f"Quantized in {dt:.1f}s: {s_mb:.1f} MB -> {d_mb:.1f} MB ({100*(1 - d_mb/s_mb):.1f}% smaller)")


def benchmark(model_path: pathlib.Path, runs: int = 10):
    import numpy as np
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 1))
    opts.enable_cpu_mem_arena = False
    t0 = time.perf_counter()
    sess = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
    cold_ms = (time.perf_counter() - t0) * 1000

    # Synthetic representative payload (140 tokens, 10 need markers)
    ids = np.ones((1, 140), dtype=np.int64)
    mk = np.arange(10, 110, 10, dtype=np.int64)
    times = []
    for _ in range(runs):
        s = time.perf_counter()
        sess.run(None, {"ids": ids, "mk": mk})
        times.append((time.perf_counter() - s) * 1000)
    times.sort()
    p50 = times[len(times) // 2]
    p95 = times[int(len(times) * 0.95)]
    print(f"Model {model_path.name}: cold_load={cold_ms:.0f}ms, p50={p50:.1f}ms, p95={p95:.1f}ms ({runs} runs)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", dest="dst", required=True)
    ap.add_argument("--benchmark", action="store_true")
    args = ap.parse_args()

    src, dst = pathlib.Path(args.src), pathlib.Path(args.dst)
    if not src.exists():
        print(f"Missing input model: {src}", file=sys.stderr)
        sys.exit(1)
    quantize(src, dst)
    if args.benchmark:
        benchmark(src)
        benchmark(dst)


if __name__ == "__main__":
    main()
