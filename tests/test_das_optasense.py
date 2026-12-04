from datetime import UTC, datetime

import numpy as np
import pytest

from pamkit.das import load_strain, parse_ooi_filename, phase_to_strain_factor, read_metadata
from pamkit.das.synthetic import write_synthetic_optasense


@pytest.fixture(scope="module")
def synth(tmp_path_factory):
    p = tmp_path_factory.mktemp("das") / "synthetic.h5"
    truth = write_synthetic_optasense(p, n_channels=400, duration=20.0)
    return p, truth


def test_metadata_matches_review_paper_table2(synth):
    p, _ = synth
    m = read_metadata(p)
    assert m.fs == 200.0
    assert m.dx == pytest.approx(2.0419)
    assert m.gauge_length == pytest.approx(51.05)
    assert m.n_channels == 400 and m.n_samples == 4000
    assert m.start_time == datetime(2021, 11, 4, 2, 0, 2, tzinfo=UTC)
    assert m.start_dist == pytest.approx(10000 * 2.0419)
    # bound uses the farthest channel (start + span), not the recorded span alone
    far = (10000 + 400) * 2.0419
    assert m.max_pulse_rate == pytest.approx(299_792_458.0 / 1.4682 / (2 * far))


def test_strain_scale_factor():
    # lambda / (4 pi n xi Lg) for the OOI north-cable settings
    assert phase_to_strain_factor(1.4682, 51.05) == pytest.approx(2.110e-9, rel=1e-3)


def test_load_strain_slices_and_units(synth):
    p, truth = synth
    s, t, x = load_strain(p, channels=slice(100, 200, 2), samples=slice(0, 1000))
    assert s.shape == (50, 1000) and t.shape == (1000,) and x.shape == (50,)
    assert np.allclose(s.mean(axis=1), 0, atol=1e-15)  # detrended
    assert 1e-10 < s.std() < 1e-8  # strain, not counts
    assert x[1] - x[0] == pytest.approx(2 * 2.0419)


def test_parse_ooi_filename():
    d = parse_ooi_filename("North-C1-LR-P1kHz-GL50m-Sp2m-FS200Hz_2021-11-04T020002Z.h5")
    assert d["cable"] == "North" and d["pulse_rate_hz"] == 1000.0
    assert d["gauge_length_m"] == 50.0 and d["fs_hz"] == 200.0
    assert d["start_time"] == datetime(2021, 11, 4, 2, 0, 2, tzinfo=UTC)
