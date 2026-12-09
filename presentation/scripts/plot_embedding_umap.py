"""Plot a 2-D sample of Pat-SPECTER vectors, coloured with FINAL paper K-means labels.

This script does NOT train an encoder or refit K-means. It only projects a
reproducible sample of precomputed embeddings with UMAP.

Run from the repository root, after obtaining the final paper assignment file:
    python presentation/scripts/plot_embedding_umap.py

Dependencies:
    pip install numpy pandas pyarrow matplotlib scikit-learn umap-learn
"""

from pathlib import Path
import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize
import umap


REPO_ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--embeddings-dir", type=Path,
        default=REPO_ROOT / "embeddings" / "pat-specter",
        help="Directory containing embeddings.npy and ids.parquet.",
    )
    parser.add_argument(
        "--assignments", type=Path,
        default=(
                    REPO_ROOT
                    / "analysis"
                    / "results"
                    / "run_20261118T132255Z"
                    / "assignments"
                    / "full__pat-specter.parquet"
                    ),
        help="Full-corpus, reference-seed assignments from paper-2026-11.",
    )
    parser.add_argument(
        "--output-dir", type=Path,
        default=REPO_ROOT / "presentation" / "figures",
    )
    parser.add_argument("--sample-size", type=int, default=6000)
    args = parser.parse_args()

    matrix_path = args.embeddings_dir / "embeddings.npy"
    ids_path = args.embeddings_dir / "ids.parquet"
    for path in (matrix_path, ids_path, args.assignments):
        if not path.is_file():
            raise FileNotFoundError(
                f"Required file missing: {path}\n"
                "Do not substitute the Observatory's MiniLM results. "
                "Get the final paper-run assignments and Pat-SPECTER vectors first."
            )

    ids = pd.read_parquet(ids_path)
    labels = pd.read_parquet(args.assignments)
    key = "publication_number"
    if key not in ids or not {key, "cluster_k8"}.issubset(labels.columns):
        raise ValueError("Missing publication_number or cluster_k8 in inputs.")
    if ids[key].duplicated().any() or labels[key].duplicated().any():
        raise ValueError("Duplicated publication identifiers are not allowed.")
    if len(labels) != 63968:
        raise ValueError(
            f"Expected 63,968 full-corpus paper assignments; found {len(labels):,}."
        )
    if args.sample_size < 100:
        raise ValueError("Set --sample-size to at least 100.")

    X_all = np.load(matrix_path, mmap_mode="r", allow_pickle=False)
    if X_all.ndim != 2 or X_all.shape[0] != len(ids):
        raise ValueError("Embedding matrix size does not match ids.parquet.")
    selected = labels.sample(n=min(args.sample_size, len(labels)), random_state=42).copy()
    position = pd.Index(ids[key].astype(str)).get_indexer(
        selected[key].astype(str)
    )
    if (position < 0).any():
        raise ValueError("Some paper-run publication IDs are absent from embeddings.")
    X = normalize(np.asarray(X_all[position], dtype=np.float32), norm="l2")
    if not np.isfinite(X).all():
        raise ValueError("Embeddings contain NaN or infinite values.")
    y = selected["cluster_k8"].to_numpy(dtype=int)
    if not set(np.unique(y)).issubset(set(range(8))):
        raise ValueError("Unexpected K=8 cluster labels.")

    projection = umap.UMAP(
        n_components=2, n_neighbors=30, min_dist=0.12,
        metric="cosine", random_state=42,
    ).fit_transform(X)

    fig, ax = plt.subplots(figsize=(11, 6.4), constrained_layout=True)
    palette = plt.get_cmap("tab10")
    for cluster in sorted(np.unique(y)):
        loc = y == cluster
        ax.scatter(
            projection[loc, 0], projection[loc, 1],
            s=7, alpha=0.65, linewidths=0,
            color=palette(int(cluster) % 10), label=f"Cluster {cluster}",
            rasterized=True,
        )
    ax.set_title("Pat-SPECTER embeddings by K-means cluster (K=8)", loc="left")
    ax.set_xlabel("UMAP dimension 1")
    ax.set_ylabel("UMAP dimension 2")
    ax.legend(loc="best", frameon=False, fontsize=9, ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    fig.text(
        0.02, 0.01,
        f"UMAP: {len(selected):,} sampled publications; K-means labels: "
        "full 63,968-publication paper run, seed 42. "
        "Projection is illustrative, not the clustering space.",
        fontsize=8, color="dimgray",
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for extension in ("pdf", "png"):
        output_path = args.output_dir / f"fig_umap_pat_specter_k8.{extension}"
        fig.savefig(output_path, dpi=220, bbox_inches="tight")
        print(f"Saved: {output_path}")
    plt.close(fig)


if __name__ == "__main__":
    main()
