"""从公开数据集 jwf23/Equation-Based-Lattice-Structure-Dataset 拉取 TPMS 均质化数据。

数据通路：GitHub 直连不可用，改走 jsDelivr CDN。
输出：graph_db/data/tpms_tensors_raw.csv（每个 specimen 一行）
"""
import csv
import json
import os
import sys
import urllib.request

import h5py
import numpy as np

CDN = ("https://cdn.jsdelivr.net/gh/jwf23/Equation-Based-Lattice-Structure-Dataset@main/"
       "Lattice%20Homogenization/Homogenization%20Data%20hdf5/{}_homogenization_data.h5")

# 只取 TPMS 曲面构型（不含桁架/杆型变体），命名与仓库一致
STRUCTURES = [
    ("Gyroid", "Gyroid"),
    ("P", "Schwarz Primitive"),
    ("D", "Schwarz Diamond"),
    ("IWP", "Schoen IWP"),
    ("Neovius", "Neovius"),
    ("Lidinoid", "Lidinoid"),
    ("FRD", "F-RD"),
    ("F", "F"),
    ("S", "S"),
    ("W", "W"),
    ("Y", "Y"),
    ("K", "K"),
    ("OCTO", "OCTO"),
]

H5_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "h5")


def download(code, force=False):
    os.makedirs(H5_DIR, exist_ok=True)
    path = os.path.join(H5_DIR, f"{code}.h5")
    if os.path.exists(path) and not force:
        return path
    url = CDN.format(code)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r, open(path, "wb") as f:
        f.write(r.read())
    return path


def tensor_metrics(C):
    """由 6x6 刚度矩阵算等效指标（立方对称假设下用 C11/C12/C44）。"""
    c11, c12, c44 = C[0, 0], C[0, 1], C[3, 3]
    E = (c11 ** 2 + c11 * c12 - 2 * c12 ** 2) / (c11 + c12)
    nu = c12 / (c11 + c12)
    G = c44
    K = (c11 + 2 * c12) / 3.0
    zener = 2 * c44 / (c11 - c12)
    # 方向模量采样，给出半径方向的最大/最小值（即"模量球"的范围）
    S = np.linalg.inv(C)
    n = 4000
    u = np.random.default_rng(20261129).normal(size=(n, 3))
    u /= np.linalg.norm(u, axis=1)[:, None]
    # Voigt 记法下的 S_ijkl n_i n_j n_k n_l
    voigt_pairs = [(0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1)]
    S4 = np.zeros((3, 3, 3, 3))
    for a, (i, j) in enumerate(voigt_pairs):
        for b, (k, l) in enumerate(voigt_pairs):
            val = S[a, b]
            for (p, q) in [(i, j), (j, i)]:
                for (r, s) in [(k, l), (l, k)]:
                    S4[p, q, r, s] = val
    E_dir = 1.0 / np.einsum("ni,nj,nk,nl,ijkl->n", u, u, u, u, S4)
    return dict(E=E, nu=nu, G=G, K=K, zener=zener,
                E_max=float(E_dir.max()), E_min=float(E_dir.min()),
                E_aniso_ratio=float(E_dir.max() / E_dir.min()))


def main():
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tpms_tensors_raw.csv")
    rows = []
    calibration = []  # 近实心样件，仅用于反推基材模量 E_ref
    for code, name in STRUCTURES:
        try:
            path = download(code)
        except Exception as exc:  # noqa: BLE001
            print(f"[skip] {code}: {exc}", file=sys.stderr)
            continue
        with h5py.File(path, "r") as f:
            for family in ("endo", "exo", "surf"):
                if f"{family}_C" not in f:
                    continue
                Cs = np.array(f[f"{family}_C"])
                VFs = np.array(f[f"{family}_VF"]).ravel()
                LVLs = np.array(f[f"{family}_LVL"]).ravel()
                RESs = np.array(f[f"{family}_RES"]).ravel() if f"{family}_RES" in f else [None] * len(VFs)
                for i in range(len(VFs)):
                    C = Cs[i]
                    vf = float(VFs[i]) / 100.0  # 源数据以百分数存储
                    if vf >= 0.85:
                        c = C[0, 0]; c12 = C[0, 1]
                        calibration.append((c ** 2 + c * c12 - 2 * c12 ** 2) / (c + c12))
                        continue
                    if not (0.03 <= vf <= 0.55):
                        continue  # 剔除近似实心(>0.55)与近乎无实体的退化单元
                    m = tensor_metrics(C)
                    if not np.isfinite(m["zener"]) or not (0.05 < m["zener"] < 5) or m["E"] <= 0:
                        continue  # 数值退化：C11≈C12 或负刚度
                    if np.linalg.eigvalsh(C).min() <= 0 or m["E_min"] <= 0:
                        continue  # 刚度矩阵非正定（低密度端常见的 FE 噪声）
                    rows.append(dict(
                        structure_name=name, structure_code=code, family=family,
                        specimen_index=i, volume_fraction=vf,
                        level_set=float(LVLs[i]), resolution=RESs[i],
                        C11=C[0, 0], C12=C[0, 1], C22=C[1, 1], C13=C[0, 2],
                        C33=C[2, 2], C44=C[3, 3], C55=C[4, 4], C66=C[5, 5],
                        E=m["E"], nu=m["nu"], G=m["G"], K=m["K"], zener=m["zener"],
                        E_max=m["E_max"], E_min=m["E_min"], E_aniso_ratio=m["E_aniso_ratio"],
                    ))
        print(f"[ok] {code}: {sum(1 for r in rows if r['structure_code'] == code)} specimens")

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    writer_rows = rows
    e_ref = float(np.median([v for v in calibration if np.isfinite(v) and v > 0]))
    cal_path = os.path.join(os.path.dirname(out_path), "e_ref.json")
    with open(cal_path, "w", encoding="utf-8") as fh:
        json.dump({"E_ref_pa": e_ref, "n_calibration": len(calibration),
                   "note": "由 VF>=0.85 的近实心样件反推，仅用于无量纲归一化"},
                  fh, ensure_ascii=False, indent=2)
    print(f"E_ref = {e_ref:.4e} Pa (calibration n={len(calibration)})")

    # 物理合理性校验（Gibson–Ashby 包络）：E/E_s 不可能超过体积分数本身，
    # 低密度端也不该低于 0.02·ρ²（弯曲主导的下限），否则是 FE 噪声。
    kept = []
    for r in writer_rows:
        rho = r["volume_fraction"]
        en = r["E"] / e_ref
        if not (0.02 * rho ** 2 <= en <= 1.3 * rho):
            continue
        kept.append(r)
    print(f"physics gate: {len(writer_rows)} -> {len(kept)} rows")

    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(kept[0].keys()))
        writer.writeheader()
        writer.writerows(kept)
    print(f"written {len(kept)} rows -> {out_path}")


if __name__ == "__main__":
    main()
