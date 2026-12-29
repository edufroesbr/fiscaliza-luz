"""Corrige o encaixe imperfeito de cada passagem na grade.

Cada noite chega deslocada e borrada de forma um pouco diferente. O brilho esperado de um
pixel é estimado pelos vizinhos: a referência e suas inclinações, ajustadas à noite. O próprio
pixel fica fora do ajuste, para que uma falha nele não seja absorvida.
"""

import numpy as np
from scipy.ndimage import uniform_filter

LADO = 5


def esperado(rad: np.ndarray, referencia: np.ndarray) -> np.ndarray:
    referencia = np.where(np.isfinite(referencia), referencia, 0).astype("float64")
    dy, dx = np.gradient(referencia)
    base = np.stack([referencia, np.ones_like(referencia), dx, dy], -1)
    valido = np.isfinite(rad)
    base = np.where(valido[..., None], base, 0)
    alvo = np.where(valido, rad, 0).astype("float64")
    peso = np.where(valido, 1 / np.maximum(referencia, 5), 0)

    def vizinhos(m):
        return uniform_filter(m, LADO, mode="constant") * LADO**2 - m

    n = base.shape[-1]
    a, b = np.empty(rad.shape + (n, n)), np.empty(rad.shape + (n,))
    for i in range(n):
        b[..., i] = vizinhos(base[..., i] * alvo * peso)
        for k in range(i, n):
            a[..., i, k] = a[..., k, i] = vizinhos(base[..., i] * base[..., k] * peso)
    a += np.eye(n) * (1e-3 * np.einsum("...ii->...i", a)[..., None, :] + 1e-6)
    previsto = (base * np.linalg.solve(a, b[..., None])[..., 0]).sum(-1)
    return np.where(valido & (vizinhos(valido.astype("float64")) > 0.7 * (LADO**2 - 1)), previsto, np.nan)


def razoes(camadas: np.ndarray, referencia: np.ndarray) -> np.ndarray:
    """Brilho de cada passagem dividido pelo esperado."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.array([c / esperado(c, referencia) for c in camadas])
