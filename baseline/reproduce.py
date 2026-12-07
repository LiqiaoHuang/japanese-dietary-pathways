"""Rebuild main Figures 1–2, Supplementary Figure 1, Supplementary Tables 1–3 and the Supplementary Table 10 note."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from scripts import figure1, figure1_publication, figure2, supplement

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='Directory for PDFs and CSVs')
    parser.add_argument('--chromium', type=Path, help='Optional Chromium executable for a 600 dpi Fig. 1 PNG')
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    figure1.render(out)
    figure1_publication.render(out / 'Figure_1.svg')
    if args.chromium:
        figure1_publication.rasterize(out / 'Figure_1.svg', out / 'Figure_1.png', args.chromium)
    with matplotlib.rc_context({'font.family':'DejaVu Sans','font.size':7,'axes.linewidth':.5,
                               'xtick.major.width':.5,'ytick.major.width':.5,'legend.frameon':False}):
        figure2.render(out)
        supplement.render(out)
        supplement.notes(out)

if __name__=='__main__':
    main()
