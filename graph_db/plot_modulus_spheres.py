"""画方向杨氏模量曲面（俗称"模量球 / anisotropy sphere"）。

E(n) = 1 / (S_ijkl n_i n_j n_k n_l)，S = C^{-1}
红色=硬，蓝色=软；球越接近球形越各向同性。
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "data", "tpms_tensors_raw.csv")
OUT = os.path.join(HERE, "figs")

PANELS = [("Gyroid", "surf"), ("Schwarz Primitive", "surf"),
          ("Schwarz Diamond", "surf"), ("Schoen IWP", "surf"),
          ("Neovius", "surf"), ("F-RD", "surf")]


def C_of(row):
    C = np.zeros((6, 6))
    C[0, 0], C[0, 1], C[1, 1] = float(row["C11"]), float(row["C12"]), float(row["C22"])
    C[0, 2] = C[1, 2] = float(row["C13"])
    C[2, 2] = float(row["C33"])
    C[3, 3] = C[4, 4] = C[5, 5] = float(row["C44"])
    return C


def surface_E(C, n_theta=90, n_phi=180):
    S = np.linalg.inv(C)
    th = np.linspace(0, np.pi, n_theta)
    ph = np.linspace(0, 2 * np.pi, n_phi)
    T, P = np.meshgrid(th, ph)
    x = (np.sin(T) * np.cos(P)) ** 2
    y = (np.sin(T) * np.sin(P)) ** 2
    z = np.cos(T) ** 2
    invE = (S[0, 0] * x ** 2 + S[1, 1] * y ** 2 + S[2, 2] * z ** 2
            + 2 * S[0, 1] * x * y + 2 * S[0, 2] * x * z + 2 * S[1, 2] * y * z
            + S[3, 3] * y * z + S[4, 4] * x * z + S[5, 5] * x * y)
    E = 1.0 / invE
    u = np.stack([np.sin(T) * np.cos(P), np.sin(T) * np.sin(P), np.cos(T)], axis=-1)
    return u, E


def main():
    rows = list(csv.DictReader(open(RAW, encoding="utf-8")))
    os.makedirs(OUT, exist_ok=True)
    fig = plt.figure(figsize=(16, 9))
    picked = []
    for name, fam in PANELS:
        cand = [r for r in rows if r["structure_name"] == name and r["family"] == fam]
        cand.sort(key=lambda r: abs(float(r["volume_fraction"]) - 0.20))
        if cand:
            picked.append((name, cand[0]))

    vmax = max(float(np.nanmax(surface_E(C_of(r))[1])) for _, r in picked) if picked else 1.0
    for i, (name, row) in enumerate(picked, 1):
        C = C_of(row)
        u, E = surface_E(C)
        z = E / float(row["C11"])  # 用 C11 归一化，只看形状差异
        r = z / z.max()           # 径向长度按真实 E(n) 比例，不放大失真
        ax = fig.add_subplot(2, 3, i, projection="3d")
        cvals = plt.cm.jet((E - E.min()) / max(E.max() - E.min(), 1e-12))
        ax.plot_surface(u[..., 0] * r, u[..., 1] * r, u[..., 2] * r,
                        facecolors=cvals, rstride=1, cstride=1,
                        linewidth=0, antialiased=False, shade=False)
        c11 = float(row["C11"]); c12 = float(row["C12"]); c44 = float(row["C44"])
        zener = 2 * c44 / (c11 - c12)
        ax.set_title(f"{name} · sheet · ρ={float(row['volume_fraction']):.2f}\n"
                     f"Zener = {zener:.2f}  (ΔE = {(E.max()-E.min())/E.max():.2f})",
                     fontsize=10)
        ax.set_box_aspect((1, 1, 1))
        ax.set_axis_off()
        ax.view_init(elev=22, azim=35)

    fig.suptitle("Directional Young's modulus surface  E(n) = 1/(S_ijkl n_i n_j n_k n_l)\n"
                 "TPMS sheet, relative density ≈ 0.20, color = stiffness (red high / blue low)",
                 fontsize=11)
    path = os.path.join(OUT, "modulus_spheres_rho020.png")
    fig.tight_layout()
    fig.savefig(path, dpi=170, bbox_inches="tight")
    print("saved", path)


if __name__ == "__main__":
    main()
