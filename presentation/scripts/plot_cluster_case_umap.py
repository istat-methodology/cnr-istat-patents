"""Pat-SPECTER Cluster C0: annotate real central and boundary patent examples.

Uses the precomputed Pat-SPECTER vectors, the saved 2026-11-18 reference-seed
K-means assignments, and the final workshop-paper patent examples.

The selected patent examples are included in the UMAP fit, so their plotted
locations are actual 2D coordinates produced by this run, not hand-placed pins.
K-means itself is NOT rerun. Central/boundary status is based on the original
768-D clustering and NOT on distances in the 2-D projection.

From the cloned repository root (after Colab downloads the embeddings):
    python presentation/scripts/plot_cluster_case_umap.py

Dependencies: numpy, pandas, pyarrow, matplotlib, scikit-learn, umap-learn.
"""

from pathlib import Path
import argparse
import csv
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from sklearn.preprocessing import normalize
from umap import UMAP

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper" / "outputs" / "paper-2026-11"
RUN = ROOT / "analysis" / "results" / "run_20261118T132255Z"

# IDs and exact titles are read from the final paper examples file and checked.
EXAMPLES = [
    ("JP-2023147695-A", "1", "central"),
    ("JP-2024018832-A", "2", "central"),
    ("US-12508478-B1", "B1", "boundary"),
    ("CN-119175828-A", "B2", "boundary"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embeddings-dir", type=Path, default=ROOT / "embeddings" / "pat-specter")
    parser.add_argument("--assignments", type=Path, default=RUN / "assignments" / "full__pat-specter.parquet")
    parser.add_argument("--examples", type=Path, default=PAPER / "profiles" / "full__pat-specter__k8__patent_examples.csv")
    parser.add_argument("--cards", type=Path, default=PAPER / "profiles" / "full__pat-specter__k8__cluster_cards.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "presentation" / "figures")
    parser.add_argument("--sample-size", type=int, default=6000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    matrix_path = args.embeddings_dir / "embeddings.npy"
    ids_path = args.embeddings_dir / "ids.parquet"
    for path in (matrix_path, ids_path, args.assignments, args.examples, args.cards):
        if not path.is_file():
            raise FileNotFoundError(f"Missing required input: {path}")

    ids = pd.read_parquet(ids_path)
    assignments = pd.read_parquet(args.assignments)
    examples = pd.read_csv(args.examples, keep_default_na=False)
    cards = pd.read_csv(args.cards)
    key = "publication_number"
    for table, required in [(ids, [key]), (assignments, [key, "cluster_k8"]),
                            (examples, [key, "cluster", "example_type", "title", "ipc_compatible_fields"]),
                            (cards, ["cluster", "n_patents"])]:
        missing = [k for k in required if k not in table]
        if missing:
            raise ValueError(f"Missing required columns: {missing}")
    if ids[key].duplicated().any() or assignments[key].duplicated().any():
        raise ValueError("Duplicated publication IDs in embedding identifiers or cluster assignments.")
    if len(assignments) != 63968:
        raise ValueError(f"Expected 63,968 assignments, got {len(assignments)}")
    card0 = cards.loc[cards["cluster"] == 0].iloc[0]
    if int(card0["n_patents"]) != 6373:
        raise ValueError("Unexpected paper cluster-C0 size; verify paper-run source.")

    assignments[key] = assignments[key].astype(str)
    ids[key] = ids[key].astype(str)
    example_ids = [i for i,_,_ in EXAMPLES]
    selected_examples = []
    for publication_id, tag, status in EXAMPLES:
        e = examples.loc[(examples[key].astype(str)==publication_id) &
                         (examples["cluster"].astype(int)==0) &
                         (examples["example_type"]==status)]
        if len(e) != 1:
            raise ValueError(f"Example not unique in paper file: {publication_id}")
        a = assignments.loc[assignments[key] == publication_id]
        if len(a) != 1 or int(a.iloc[0]["cluster_k8"]) != 0:
            raise ValueError(f"Paper example {publication_id} does not match reference C0 assignment")
        selected_examples.append({
            "tag":tag, "status":status,"publication_number":publication_id,
            "title":str(e.iloc[0]["title"]), "ipc_compatible_fields":str(e.iloc[0]["ipc_compatible_fields"]),
            "selection_fields":str(e.iloc[0].get("selection_fields", "")),
        })

    if args.sample_size < 200 or args.sample_size > len(assignments):
        raise ValueError("Sample size must be between 200 and corpus size")
    remaining = assignments.loc[~assignments[key].isin(example_ids)]
    random_sample = remaining.sample(n=args.sample_size-len(example_ids), random_state=args.seed)
    selected = pd.concat([random_sample,assignments.loc[assignments[key].isin(example_ids)]], ignore_index=True)
    # Force order of highlighted examples at the end so we can map all four pins.
    if len(selected) != args.sample_size or selected[key].nunique() != args.sample_size:
        raise ValueError("Sample contains duplicate publications")

    lookup = pd.Index(ids[key]).get_indexer(selected[key])
    if (lookup < 0).any():
        raise ValueError("Not all assigned patents are present in the embedding matrix")
    data = np.load(matrix_path, mmap_mode="r", allow_pickle=False)
    if data.shape[0] != len(ids):
        raise ValueError("Embedding matrix and ID table differ in row count")
    X = normalize(np.asarray(data[lookup], dtype=np.float32), norm="l2")
    if not np.isfinite(X).all():
        raise ValueError("Embedding matrix contains non-finite values")
    y = selected["cluster_k8"].to_numpy(dtype=int)
    if not set(np.unique(y)).issubset(set(range(8))) or len(np.unique(y)) != 8:
        raise ValueError("Unexpected cluster labels (must be K=8)")

    print(f"Fitting 2-D UMAP on {len(selected):,} sampled Pat-SPECTER embeddings; seed={args.seed}.")
    Z = UMAP(n_components=2,n_neighbors=30,min_dist=0.12,metric="cosine",random_state=args.seed).fit_transform(X)
    out = args.output_dir
    out.mkdir(parents=True,exist_ok=True)

    # Persist exact 2-D coordinates for transparent provenance and follow-up slides.
    coord = pd.DataFrame({key:selected[key],"cluster_k8":y,"UMAP_1":Z[:,0],"UMAP_2":Z[:,1]})
    coord["paper_example"] = coord[key].where(coord[key].isin(example_ids),"")
    coord.to_csv(out/"pat_specter_umap_k8_sample_with_examples.csv",index=False)

    # Research-paper style: zero decorative elements, suited to an ordinary Beamer frame.
    fig,ax = plt.subplots(figsize=(9.0,5.55))
    fig.patch.set_facecolor("white")
    fig.subplots_adjust(left=.075,right=.99,top=.955,bottom=.12)
    other = y!=0
    ax.scatter(Z[other,0],Z[other,1],s=7,c="#b8bec7",alpha=.35,linewidths=0,rasterized=True,label="Other clusters")
    in_c0 = y==0
    ax.scatter(Z[in_c0,0],Z[in_c0,1],s=12,c="#a51c30",alpha=.72,linewidths=0,rasterized=True,label="Cluster C0")
    selected_index = pd.Series(np.arange(len(selected)),index=selected[key])
    for e in selected_examples:
        idx=int(selected_index[e["publication_number"]]); tag=e["tag"]
        x,y0 = float(Z[idx,0]), float(Z[idx,1])
        color = "#b8860b" if e["status"]=="central" else "#176c84"
        ax.scatter(x,y0,s=150,edgecolor="white",linewidths=2,facecolor=color,zorder=11)
        ax.scatter(x,y0,s=150,edgecolor="#19212b",linewidths=.8,facecolor="none",zorder=12)
        dx,dy = {"1":(10,14),"2":(11,-17),"B1":(-14,15),"B2":(-14,-18)}[tag]
        ha="left" if dx>0 else "right"
        txt=ax.annotate(tag,(x,y0),xytext=(dx,dy),textcoords="offset points",ha=ha,va="center",
                    fontsize=12,weight="bold",color="#19212b",zorder=15,
                    arrowprops=dict(arrowstyle="-",lw=.8,color="#3f4650"),
                    bbox=dict(boxstyle="round,pad=0.17",facecolor="white",edgecolor="#cdd2d8",alpha=.93))
    ax.set_xlabel("UMAP dimension 1",fontsize=11)
    ax.set_ylabel("UMAP dimension 2",fontsize=11)
    ax.tick_params(labelsize=9,colors="#586572")
    ax.spines[['top','right']].set_visible(False)
    ax.spines[['left','bottom']].set_color("#cbd0d5")
    ax.grid(color="#eceff1",linewidth=.45,alpha=.7)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right",frameon=False,fontsize=9,markerscale=2)
    fig.text(.075,.03,
             "Pat-SPECTER, K=8, seed 42. Sample: 6,000 patents (4 examples included). "
             "Pins are actual UMAP locations; central/boundary defined in 768-D K-Means.",
             fontsize=8,color="#586572")
    base="fig_cluster_c0_annotated_umap"
    for ext in ("pdf","png"):
        target=out/f"{base}.{ext}"
        fig.savefig(target,dpi=240,bbox_inches="tight")
        print("Saved",target)
    plt.close(fig)

    # A small fact sheet with exact metadata for copy/paste into Beamer.
    manifest=out/"cluster_c0_example_manifest.csv"
    with manifest.open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=selected_examples[0].keys());writer.writeheader();writer.writerows(selected_examples)
    print("Saved",manifest)
    for e in selected_examples:
        print(e["tag"], e["status"], e["publication_number"], e["title"],"WIPO",e["ipc_compatible_fields"])
    print("NOTE: assigns come from the saved 2026-11-18 run, while example metadata comes from paper-2026-11. Exact equality with all paper-run assignments has not been independently checked.")


if __name__=="__main__":
    main()

# Placeholder
