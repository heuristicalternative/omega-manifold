from __future__ import annotations
import json, time
from pathlib import Path
import numpy as np

def temporal_center_residual(z: np.ndarray, window: int = 4) -> tuple[np.ndarray, np.ndarray]:
    z32 = np.asarray(z, dtype=np.float32)
    b, t, d = z32.shape
    z_bar = np.empty_like(z32)
    for i in range(t):
        z_bar[:, i, :] = z32[:, max(0, i - window + 1):i + 1, :].mean(axis=1)
    return z_bar, z32 - z_bar

def epps_pulley_1d(x: np.ndarray, n_slices: int = 64, n_knots: int = 17, t_max: float = 3.0, seed: int = 0) -> float:
    x32 = np.asarray(x, dtype=np.float32)
    n, d = x32.shape
    rng = np.random.default_rng(seed)
    dirs = rng.standard_normal((d, n_slices), dtype=np.float32)
    dirs /= np.linalg.norm(dirs, axis=0, keepdims=True) + np.float32(1e-12)
    proj = x32 @ dirs
    knots = np.linspace(0.0, t_max, n_knots, dtype=np.float32)
    dt = np.float32(t_max / max(n_knots - 1, 1))
    trap = np.ones(n_knots, dtype=np.float32); trap[0] = trap[-1] = 0.5
    phi_t = np.exp(-0.5 * knots * knots)
    w = np.exp(-0.5 * knots * knots) * trap * dt
    total = np.float32(0.0)
    for s in range(n_slices):
        ang = proj[:, s:s + 1] * knots[None, :]
        err2 = (np.cos(ang).mean(axis=0) - phi_t) ** 2 + (np.sin(ang).mean(axis=0)) ** 2
        total += np.float32(n) * np.dot(err2, w)
    return float(total / n_slices)

def sadl_probe(z: np.ndarray, ridge: float = 1e-4) -> dict[str, float]:
    z32 = np.asarray(z, dtype=np.float32)
    zc = z32 - z32.mean(axis=0, keepdims=True)
    cov = (zc.T @ zc) / np.float32(max(zc.shape[0] - 1, 1))
    cov_r = cov + np.float32(ridge) * np.eye(cov.shape[0], dtype=np.float32)
    eig = np.maximum(np.linalg.eigvalsh(cov_r), np.float32(1e-12))
    p = eig / eig.sum()
    return {
        "eff_rank": float(np.exp(-np.sum(p * np.log(p)))),
        "cond_number": float(eig[-1] / eig[0]),
    }

rng = np.random.default_rng(42)
z_iso = rng.standard_normal((64, 8, 16), dtype=np.float32)
_, r_iso = temporal_center_residual(z_iso, window=4)
z_shift = np.float32(5.0) * rng.standard_normal((64, 1, 16), dtype=np.float32) + z_iso
_, r_shift = temporal_center_residual(z_shift, window=4)

iso_spec = sadl_probe(z_iso.reshape(-1, 16))
out = {
    "healthy_iso_eff_rank": round(iso_spec["eff_rank"], 4),
    "healthy_iso_cond": round(iso_spec["cond_number"], 4),
    "tc_ep_iso": round(epps_pulley_1d(r_iso.reshape(-1, 16), seed=42), 6),
    "tc_ep_shift": round(epps_pulley_1d(r_shift.reshape(-1, 16), seed=42), 6),
    "raw_ep_shift": round(epps_pulley_1d(z_shift.reshape(-1, 16), seed=42), 6),
    "measured_at": int(time.time()),
}
print(json.dumps(out, indent=2))

summary_path = Path("/var/lib/omega/jepa/latest_summary.json")
if summary_path.exists():
    s = json.loads(summary_path.read_text("utf-8"))
    s["sadl_eff_rank"] = out["healthy_iso_eff_rank"]
    s["sadl_kappa2_hi"] = out["healthy_iso_cond"]
    s["tc_sigreg_ep"] = out["tc_ep_shift"]
    s["run_unixtime"] = out["measured_at"]
    summary_path.write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")
