#!/usr/bin/env python3
"""Generate conventional academic figures for the ISTAT workshop slides.

Reads only paper-2026-11 output CSVs; does NOT fit/retrain anything.
Run from anywhere: python presentation/scripts/make_support_figures.py

Outputs PNG + PDF (Beamer-friendly) under presentation/figures/.
"""
from pathlib import Path
import argparse
import re
import textwrap
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / 'paper' / 'outputs' / 'paper-2026-11'
INK = '#252525'
RED = '#9b1c31'
MUTED = '#6e7378'
SOFT = '#c9ccd0'


def setup():
    plt.rcParams.update({
        'figure.facecolor': 'white', 'axes.facecolor': 'white',
        'font.family': 'DejaVu Sans', 'font.size': 11,
        'axes.labelcolor': INK, 'text.color': INK,
        'axes.edgecolor': SOFT, 'axes.spines.top': False,
        'axes.spines.right': False,
        'savefig.facecolor': 'white',
        'pdf.fonttype': 42,
    })


def export(fig, dest, stem):
    for suffix in ('pdf', 'png'):
        f = dest / f'{stem}.{suffix}'
        fig.savefig(f, dpi=220, bbox_inches='tight')
        print('Saved:', f)
    plt.close(fig)


def office_figure(dest):
    d = pd.read_csv(PAPER / 'audit' / 'office_counts.csv')
    total = int(d['size'].sum())
    assert total == 63968, f'Unexpected office count {total}'
    d = d.sort_values('size', ascending=False)
    first = d.head(7).copy()
    names = first['office'].tolist() + ['Other offices']
    nums = first['size'].astype(int).tolist() + [int(d.iloc[7:]['size'].sum())]
    perc = np.asarray(nums) / total * 100
    fig, ax = plt.subplots(figsize=(10.8, 5.3))
    colors = [RED if n == 'CN' else SOFT for n in names]
    bars = ax.bar(names, perc, color=colors, width=.7)
    for b, value, n in zip(bars, perc, nums):
        ax.annotate(f'{value:.1f}%', (b.get_x()+b.get_width()/2, b.get_height()),
                    xytext=(0, 5), textcoords='offset points', ha='center', va='bottom', fontsize=10)
    ax.set_ylim(0, max(perc)*1.15)
    ax.set_ylabel('Share of publications (%)')
    ax.set_title('Publication office composition', loc='left', fontweight='bold', pad=12)
    ax.text(0, -0.15, f'Source: paper-2026-11/audit/office_counts.csv  ·  n = {total:,} publications.\n'
             'Office refers to the publication number prefix, not inventor country.',
             transform=ax.transAxes, ha='left', va='top', fontsize=8.5, color=MUTED)
    fig.subplots_adjust(bottom=.24)
    export(fig, dest, 'fig_office_composition')


def overlap_figure(dest):
    d = pd.read_csv(PAPER / 'audit' / 'ipc_wipo_overlap_distribution.csv')
    total = int(d['n_publications'].sum())
    assert total == 63968
    labels = ['1 field', '2 fields', '3 fields', '4+ fields']
    vals = [int(d.loc[d.n_ipc_compatible_fields == n, 'n_publications'].sum()) for n in (1,2,3)]
    vals += [int(d.loc[d.n_ipc_compatible_fields >= 4, 'n_publications'].sum())]
    pct = np.array(vals)/total*100
    fig, ax = plt.subplots(figsize=(9.8, 5.4))
    bars = ax.bar(labels, pct, color=[RED, SOFT, SOFT, SOFT], width=.65)
    for b, p in zip(bars, pct):
        ax.annotate(f'{p:.1f}%', (b.get_x()+b.get_width()/2,b.get_height()), xytext=(0,5),
                    textcoords='offset points', ha='center', fontsize=11)
    ax.set_ylim(0, max(pct)*1.17)
    ax.set_ylabel('Share of publications (%)')
    ax.set_title('IPC-compatible WIPO fields per patent', loc='left', fontweight='bold', pad=12)
    ax.text(0,-.17,'WIPO technological membership is not mutually exclusive.\n'
            'Source: paper-2026-11/audit/ipc_wipo_overlap_distribution.csv.',
            transform=ax.transAxes,ha='left',va='top',fontsize=8.5,color=MUTED)
    fig.subplots_adjust(bottom=.23)
    export(fig, dest, 'fig_wipo_overlap')


def cluster_sizes_figure(dest):
    cards = pd.read_csv(PAPER / 'profiles' / 'full__pat-specter__k8__cluster_cards.csv')
    cards = cards.sort_values('cluster')
    assert len(cards)==8 and int(cards.n_patents.sum())==63968
    fig, ax = plt.subplots(figsize=(10.8,5.1))
    clust = cards.cluster.astype(int).tolist()
    nums = cards.n_patents.astype(int).tolist()
    bar = ax.bar([f'C{k}' for k in clust], nums, color=[RED if k==0 else SOFT for k in clust])
    ax.set_title('Pat-SPECTER: sizes of the K = 8 clusters', loc='left', fontweight='bold',pad=12)
    ax.set_ylabel('Number of publications')
    ax.set_ylim(0,max(nums)*1.17)
    for b,n in zip(bar,nums):
        ax.annotate(f'{n:,}',(b.get_x()+b.get_width()/2,b.get_height()),xytext=(0,5),
                    textcoords='offset points',ha='center',fontsize=10)
    ax.text(0,-.18,'Full corpus (n = 63,968), reference seed 42. Cluster identifiers are arbitrary; C0 is highlighted for the case study.\n'
            'Source: paper-2026-11/profiles/full__pat-specter__k8__cluster_cards.csv.',
            transform=ax.transAxes,ha='left',va='top',fontsize=8.2,color=MUTED)
    fig.subplots_adjust(bottom=.22)
    export(fig,dest,'fig_pat_specter_cluster_sizes')


def cluster_case_figure(dest, cluster=0):
    cards = pd.read_csv(PAPER / 'profiles' / 'full__pat-specter__k8__cluster_cards.csv')
    examples = pd.read_csv(PAPER / 'profiles' / 'full__pat-specter__k8__patent_examples.csv', dtype={'selection_fields':str,'ipc_compatible_fields':str})
    card = cards.loc[cards.cluster == cluster].iloc[0]
    pats = examples.loc[(examples.cluster == cluster) & examples.example_type.isin(['central','boundary'])]
    pats = pats.sort_values('rank').groupby('example_type',sort=False).head(2)
    # Extract the five leading IPC-compatible WIPO field percentages from the saved textual cluster card.
    fields=[]; shares=[]
    for piece in str(card.top_ipc_compatible_wipo).split(' | '):
        m = re.match(r'\s*\d+\s+(.+?)\s+\(([0-9.]+)%;',piece)
        if m:
            fields.append(m.group(1));shares.append(float(m.group(2)))
    if len(fields)<3:
        raise ValueError('Unable to parse WIPO field shares in cluster card')
    fig = plt.figure(figsize=(12.2, 8.0), facecolor='white')
    ax=fig.add_axes([.09,.49,.82,.39])
    ii=np.arange(len(fields))
    ax.barh(ii[::-1],shares, color=[RED]+[SOFT]*(len(fields)-1))
    ax.set_yticks(ii[::-1], fields, fontsize=10)
    ax.set_xlim(0,max(shares)*1.22)
    ax.set_xlabel('Share of cluster publications with IPC-compatible WIPO field (%)')
    for y,v in zip(ii[::-1],shares):ax.text(v+.7,y,f'{v:.1f}%',va='center',fontsize=9)
    fig.suptitle(f'Pat-SPECTER cluster C{cluster} (n = {int(card.n_patents):,}): real patent examples',
                 x=.09,y=.97,ha='left',fontweight='bold',fontsize=15)
    fig.text(.09,.915,'WIPO fields are multi-label; percentages need not sum to 100%.',color=MUTED,fontsize=9)
    fig.text(.09,.402,'Selected patents: central versus near the cluster boundary',fontweight='bold',fontsize=11)
    positions=[.359,.292,.225,.158]
    for y,(_,row) in zip(positions,pats.iterrows()):
        title=str(row.title)
        if len(title)>87:title=title[:84]+'…'
        fig.text(.095,y,f'{str(row.example_type).capitalize():8s}  {row.publication_number}  ·  {title}',fontsize=9.4)
        fig.text(.104,y-.026,f'Selection field(s): {row.selection_fields}    IPC-compatible field(s): {row.ipc_compatible_fields}',
                 fontsize=8.6,color=MUTED)
    fig.text(.09,.052,'Source: paper-2026-11/profiles/full__pat-specter__k8__cluster_cards.csv and patent_examples.csv.\n'
             'Central / boundary are geometric diagnostics based on original K-Means distances, not validation labels.',
             fontsize=8.5,color=MUTED)
    export(fig,dest,'fig_pat_specter_cluster0_examples')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',type=Path,default=ROOT/'presentation'/'figures')
    a=p.parse_args();a.output_dir.mkdir(exist_ok=True,parents=True)
    setup();office_figure(a.output_dir);overlap_figure(a.output_dir)
    cluster_sizes_figure(a.output_dir);cluster_case_figure(a.output_dir)
    print('Finished 4 figures (PDF+PNG each); no model was fitted or rerun.')

if __name__=='__main__':main()
