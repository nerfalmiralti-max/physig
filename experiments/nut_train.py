"""Train a binary linear SVM on procedurally generated local luminance patches."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import minimize

from physiq.io import artifact_stage, write_json
from physiq.nut import features
from physiq.reporting import environment
from physiq.tracker import GX, GY

SEED = 824701
COUNT = 12000


def samples(seed: int, count: int) -> tuple[np.ndarray, np.ndarray]:
    """Isolated analytic patches. No clips, timestamps, reference centers or trial metadata."""
    rng = np.random.default_rng(seed)
    labels = np.where(np.arange(count) % 3 == 0, 1., -1.)
    patches = np.empty((count, 17, 17), np.uint8)
    for i, label in enumerate(labels):
        kind = -1 if label > 0 else (i//3*2 + (i % 3) - 1) % 8
        level = rng.uniform(20, 235)
        wall = level + rng.uniform(-10, 10)*GX + rng.uniform(-10, 10)*GY
        if rng.random() < .65:
            line = np.abs(GX - rng.uniform(-1.4, 1.4)*GY) < rng.uniform(.025, .13)
            wall[line & (GY < -.45)] = rng.uniform(15, 240)
        dx, dy = rng.uniform(-.13, .13, 2)
        angle = rng.uniform(0, 2*np.pi)
        u = (GX-dx)*np.cos(angle) + (GY-dy)*np.sin(angle)
        v = ((GY-dy)*np.cos(angle) - (GX-dx)*np.sin(angle)) / rng.uniform(.7, 1.05)
        radius = rng.uniform(.84, 1.19)
        if kind == 0:
            u += rng.uniform(.5, 1.5)
        if kind == 1:
            radius *= rng.choice([.5, 1.85])
        angle6 = np.arctan2(v, u)*3/np.pi + rng.uniform(-2, 2)
        border = .866*radius / np.cos((angle6-np.rint(angle6))*np.pi/3)
        dist = np.hypot(u, v)
        hole = radius*rng.uniform(.36, .62)
        signed = np.minimum(border-dist, dist-hole)
        if kind == 2:
            signed = radius - dist
        elif kind == 3:
            signed = .18 - np.abs(u)
        elif kind == 4:
            signed = u + dx
        elif kind == 5:
            signed = np.minimum(u+.45, v+.45)
        elif kind == 6:
            signed = np.maximum(.12-np.abs(u), .12-np.abs(v))
        elif kind == 7:
            signed = np.full_like(u, -1.)
        facets = rng.uniform(5, 250, 6)
        if rng.random() < .25 or kind >= 2:
            facets[:] = facets[0]
        metal = facets[np.rint(angle6).astype(int) % 6]
        cover = np.clip(.5 + signed/rng.uniform(.06, .28), 0., 1.)
        patch = wall + cover*(metal-wall)
        patch += rng.normal(0, rng.uniform(.5, 8), patch.shape)
        if rng.random() < .4:
            patch = cv2.GaussianBlur(patch, (3, 3), rng.uniform(.35, .9))
        patches[i] = np.clip(np.rint(patch), 0, 255)
    return features(patches).astype(float), labels


def train(path: Path) -> None:
    x, y = samples(SEED, COUNT)
    x = np.column_stack([x, np.ones(len(x))])

    def objective(params: np.ndarray) -> tuple[float, np.ndarray]:
        residual = np.maximum(1 - y*(x @ params), 0.)
        penalty = params.copy()
        penalty[-1] = 0.
        loss = residual @ residual/len(x) + .001*(penalty @ penalty)
        return float(loss), -2/len(x)*(x.T @ (y*residual)) + .002*penalty

    fit = minimize(objective, np.zeros(x.shape[1]), method="L-BFGS-B", jac=True,
                   options={"maxiter": 1200, "ftol": 1e-13, "gtol": 1e-8})
    if not fit.success or not np.isfinite(fit.x).all():
        raise RuntimeError(f"Nut training failed: {fit.message}")
    model = dict(schema="nut-v1", model="linear SVM", train_seed=SEED, train_count=COUNT,
                 environment=environment(), weights=fit.x[:-1].tolist(), bias=float(fit.x[-1]))
    with artifact_stage(path, directory=False) as dest:
        write_json(dest, model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    train(parser.parse_args().output)
