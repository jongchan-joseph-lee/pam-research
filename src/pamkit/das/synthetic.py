"""Write a small synthetic DAS file in the OptaSense/OOI HDF5 layout.

Used for tests and for running the T1 notebook before the real file is downloaded.
The scene has a known answer, so every plot can be checked against it:

- a 20 Hz fin-whale-like pulse train from a point source in the water column,
  arriving at each channel with the spherical-wave delay r(z)/c and the sin^2(theta)
  axial-strain factor (Xenaki et al. 2025, Eq. 25),
- a slow ocean-surface-gravity-wave strain (0.07 Hz, ~20 m/s),
- white noise.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import h5py
import numpy as np

from pamkit.das.optasense import COUNTS_PER_2PI, phase_to_strain_factor


def write_synthetic_optasense(
    path: str | Path,
    n_channels: int = 3000,
    dx: float = 2.0419,
    fs: float = 200.0,
    duration: float = 60.0,
    gauge_length: float = 51.05,
    n_refr: float = 1.4682,
    start_channel: int = 10000,
    source_dist: float | None = None,
    source_range: float = 1500.0,
    call_strain: float = 2e-10,
    noise_strain: float = 3e-11,
    seed: int = 0,
    start_time: datetime = datetime(2021, 11, 4, 2, 0, 2, tzinfo=UTC),
) -> dict:
    """Create the file and return the ground truth of the scene."""
    rng = np.random.default_rng(seed)
    ns = int(round(duration * fs))
    t = np.arange(ns) / fs
    x = (start_channel + np.arange(n_channels)) * dx
    if source_dist is None:
        source_dist = x[n_channels // 2]
    c_water = 1500.0

    # fin whale 20 Hz pulse: 1 s Hann-windowed downsweep 23 -> 17 Hz, every 15 s
    call_times = np.arange(5.0, duration - 2, 15.0)
    r = np.hypot(x - source_dist, source_range)  # slant range per channel
    sin2 = ((x - source_dist) / r) ** 2  # sin^2 of incidence angle from broadside
    strain = np.zeros((n_channels, ns), dtype=np.float64)
    for t0 in call_times:
        tau = t[None, :] - t0 - r[:, None] / c_water
        inside = (tau >= 0) & (tau < 1.0)
        phase = 2 * np.pi * (23 * tau - 3 * tau**2)
        env = np.where(inside, np.sin(np.pi * np.clip(tau, 0, 1)) ** 2, 0.0)
        strain += call_strain * sin2[:, None] * (1500.0 / r[:, None]) * env * np.sin(phase)

    # ocean surface gravity wave: large, slow, propagating toward shore
    strain += 5e-9 * np.sin(2 * np.pi * (0.07 * t[None, :] + x[:, None] / 280.0))
    strain += noise_strain * rng.standard_normal(strain.shape)

    per_count = phase_to_strain_factor(n_refr, gauge_length) * 2 * np.pi / COUNTS_PER_2PI
    counts = np.round(strain / per_count).astype(np.int32)
    counts += rng.integers(-5000, 5000, size=(n_channels, 1), dtype=np.int32)  # per-channel offset

    t_us = (start_time.timestamp() + t) * 1e6
    with h5py.File(path, "w") as f:
        acq = f.create_group("Acquisition")
        acq.attrs["GaugeLength"] = gauge_length
        acq.attrs["SpatialSamplingInterval"] = dx
        acq.attrs["PulseRate"] = 1000.0
        acq.attrs["PulseWidth"] = 250.0
        cus = acq.create_group("Custom")
        cus.attrs["Fibre Refractive Index"] = n_refr
        cus.attrs["Output Channel Start (CSU)"] = start_channel
        raw = acq.create_group("Raw[0]")
        raw.attrs["OutputDataRate"] = fs
        raw.attrs["NumberOfLoci"] = n_channels
        raw.create_dataset("RawData", data=counts, chunks=(min(256, n_channels), ns))
        rt = raw.create_dataset("RawDataTime", data=t_us.astype(np.int64))
        rt.attrs["Count"] = ns
        f.attrs["synthetic"] = "pamkit.das.synthetic, not real data"

    return {
        "source_dist_m": float(source_dist),
        "source_range_m": source_range,
        "call_times_s": call_times.tolist(),
        "call_band_hz": (17.0, 23.0),
        "strain_per_count": per_count,
    }
