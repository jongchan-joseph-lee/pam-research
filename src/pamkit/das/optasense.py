"""Read OptaSense QuantX HDF5 files, as used in the OOI RCA 2021 DAS experiment.

File layout (from the DAS4Whales reader and the OOI files):

    /Acquisition                      attrs: GaugeLength, SpatialSamplingInterval, ...
    /Acquisition/Custom               attrs: 'Fibre Refractive Index', 'Output Channel Start (CSU)'
    /Acquisition/Raw[0]               attrs: OutputDataRate, NumberOfLoci
    /Acquisition/Raw[0]/RawData       phase counts, shape (channels, samples) or transposed
    /Acquisition/Raw[0]/RawDataTime   POSIX time in microseconds, attrs: Count

Raw values are differential phase in counts, where 2**16 counts = 2*pi rad.
Strain follows Xenaki et al. (2025), Eq. (26):  eps = lambda / (4*pi*n*xi*Lg) * dPhi.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import h5py
import numpy as np

LAMBDA_PROBE_M = 1550.12e-9  # probe laser wavelength (m), C-band
XI_PHOTOELASTIC = 0.78  # strain-optic (Pockels) scaling; the review paper uses 0.79
COUNTS_PER_2PI = 2**16  # OptaSense phase quantisation
C_VACUUM = 299_792_458.0  # m/s
ALL = slice(None)


@dataclass(frozen=True)
class DasMeta:
    """Acquisition parameters of one DAS file."""

    fs: float  # slow-time sampling rate (Hz), the output data rate
    dx: float  # channel spacing L_h (m)
    gauge_length: float  # L_g (m)
    n_refr: float  # fibre refractive index n
    n_channels: int  # number of channels n_h
    n_samples: int  # number of slow-time samples n_t
    start_dist: float  # distance of the first channel from the interrogator (m)
    start_time: datetime  # UTC time of the first sample
    data_shape: tuple[int, int]  # shape of RawData as stored on disk
    data_dtype: str  # dtype of RawData as stored on disk

    @property
    def duration(self) -> float:
        return self.n_samples / self.fs

    @property
    def fibre_length(self) -> float:
        return self.n_channels * self.dx

    @property
    def light_speed_in_fibre(self) -> float:
        return C_VACUUM / self.n_refr

    @property
    def max_pulse_rate(self) -> float:
        """Upper bound on the pulse repetition rate, f_r <= c_n / (2 L), where L is the
        distance from the interrogator to the farthest recorded channel."""
        return self.light_speed_in_fibre / (2 * (self.start_dist + self.fibre_length))

    @property
    def strain_per_count(self) -> float:
        return phase_to_strain_factor(self.n_refr, self.gauge_length) * 2 * np.pi / COUNTS_PER_2PI

    def as_dict(self) -> dict:
        d = asdict(self)
        d["start_time"] = self.start_time.isoformat()
        return d


def phase_to_strain_factor(
    n_refr: float,
    gauge_length: float,
    wavelength: float = LAMBDA_PROBE_M,
    xi: float = XI_PHOTOELASTIC,
) -> float:
    """Strain per radian of differential phase, lambda / (4 pi n xi L_g)."""
    return wavelength / (4 * np.pi * n_refr * xi * gauge_length)


def _scalar(v):
    """h5py attributes often come back as 1-element arrays or bytes."""
    if isinstance(v, bytes):
        return v.decode()
    arr = np.asarray(v)
    return arr.item() if arr.size == 1 else arr


def read_metadata(path: str | Path) -> DasMeta:
    """Read acquisition parameters without loading the data matrix."""
    with h5py.File(path, "r") as f:
        acq = f["Acquisition"]
        raw = acq["Raw[0]"]
        custom = acq["Custom"]
        dx = float(_scalar(acq.attrs["SpatialSamplingInterval"]))
        t_us = raw["RawDataTime"][0]
        return DasMeta(
            fs=float(_scalar(raw.attrs["OutputDataRate"])),
            dx=dx,
            gauge_length=float(_scalar(acq.attrs["GaugeLength"])),
            n_refr=float(_scalar(custom.attrs["Fibre Refractive Index"])),
            n_channels=int(_scalar(raw.attrs["NumberOfLoci"])),
            n_samples=int(_scalar(raw["RawDataTime"].attrs["Count"])),
            start_dist=float(_scalar(custom.attrs["Output Channel Start (CSU)"])) * dx,
            start_time=datetime.fromtimestamp(float(t_us) * 1e-6, tz=UTC),
            data_shape=tuple(raw["RawData"].shape),
            data_dtype=str(raw["RawData"].dtype),
        )


def load_strain(
    path: str | Path,
    channels: slice = ALL,
    samples: slice = ALL,
    meta: DasMeta | None = None,
    detrend: bool = True,
    dtype=np.float32,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load a block of the file as strain.

    Only the requested channels and samples are read from disk (h5py slicing).

    Returns
    -------
    strain : (n_ch, n_t) array, dimensionless strain
    t : (n_t,) seconds from file start
    x : (n_ch,) distance along the fibre from the interrogator (m)
    """
    meta = meta or read_metadata(path)
    with h5py.File(path, "r") as f:
        ds = f["Acquisition/Raw[0]/RawData"]
        if ds.shape[0] == meta.n_channels:
            block = ds[channels, samples]
        elif ds.shape[1] == meta.n_channels:  # stored as (samples, channels)
            block = ds[samples, channels].T
        else:
            raise ValueError(f"RawData shape {ds.shape} does not match {meta.n_channels} channels")
    data = block.astype(dtype)
    if detrend:
        data -= data.mean(axis=1, keepdims=True)  # remove the per-channel offset
    data *= dtype(meta.strain_per_count)

    ch_idx = np.arange(meta.n_channels)[channels]
    t_idx = np.arange(meta.n_samples)[samples]
    return data, t_idx / meta.fs, meta.start_dist + ch_idx * meta.dx


_OOI_RE = re.compile(
    r"(?P<cable>North|South)-(?P<fibre>C\d)-(?P<mode>[A-Z]+)-P(?P<prf>[\d.]+)kHz-"
    r"GL(?P<gl>[\d.]+)m-Sp(?P<sp>[\d.]+)m-FS(?P<fs>[\d.]+)Hz_(?P<time>\d{4}-\d{2}-\d{2}T\d{6})Z"
)


def parse_ooi_filename(name: str) -> dict:
    """Decode an OOI 2021 OptaSense file name into its acquisition settings.

    Example: North-C1-LR-P1kHz-GL50m-Sp2m-FS200Hz_2021-11-04T020002Z.h5
    The names carry rounded values (GL50m, Sp2m); the HDF5 attributes hold the exact ones.
    """
    m = _OOI_RE.search(Path(name).name)
    if not m:
        raise ValueError(f"Not an OOI OptaSense file name: {name}")
    g = m.groupdict()
    return {
        "cable": g["cable"],
        "fibre": g["fibre"],
        "mode": g["mode"],
        "pulse_rate_hz": float(g["prf"]) * 1e3,
        "gauge_length_m": float(g["gl"]),
        "spacing_m": float(g["sp"]),
        "fs_hz": float(g["fs"]),
        "start_time": datetime.strptime(g["time"], "%Y-%m-%dT%H%M%S").replace(tzinfo=UTC),
    }


def print_h5_tree(path: str | Path, max_attrs: int = 40) -> None:
    """Print every group, dataset and attribute in an HDF5 file."""

    def show(name, obj):
        depth = name.count("/")
        pad = "    " * depth
        if isinstance(obj, h5py.Dataset):
            print(f"{pad}{name.split('/')[-1]}  dataset {obj.shape} {obj.dtype}")
        else:
            print(f"{pad}{name.split('/')[-1]}/")
        for i, (k, v) in enumerate(obj.attrs.items()):
            if i >= max_attrs:
                print(f"{pad}    ... {len(obj.attrs) - max_attrs} more attrs")
                break
            v = _scalar(v)
            text = repr(v) if not isinstance(v, np.ndarray) else f"array{v.shape}"
            print(f"{pad}    @{k} = {text[:80]}")

    with h5py.File(path, "r") as f:
        f.visititems(show)
