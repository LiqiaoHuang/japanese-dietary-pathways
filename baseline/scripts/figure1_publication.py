"""Draw the dietary, cost and nutrient data into the 16 cm publication artwork."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from lxml import etree
import matplotlib as mpl
from matplotlib.legend import Legend
import matplotlib.pyplot as plt
from PIL import Image

from . import figure1

SVG = '{http://www.w3.org/2000/svg}'
LAYOUT = Path(__file__).resolve().parents[1] / 'artwork' / 'Figure_1_layout.svg'


def render(path):
    artwork = etree.parse(str(LAYOUT))
    figure = plt.figure(figsize=figure1.CANVAS)
    for letter in 'abcdef':
        figure1.PANELS[letter](figure, figure1.RECTS[letter])

    width, height = figure.get_size_inches() * 72
    placements = []
    for ax in list(figure.axes):
        name = ax.get_gid()
        slots = artwork.xpath('//*[@id=$id]', id='slot-' + name)
        if not slots:
            figure.delaxes(ax)
            continue
        slot = slots[0]
        ax.set_xlim(*map(float, slot.get('data-xlim').split()))
        ax.set_ylim(*map(float, slot.get('data-ylim').split()))
        for item in list(ax.get_children()):
            if isinstance(item, Legend) or item in ax.texts:
                item.remove()
        ax.set_title('')
        ax.set_axis_off()
        ax.patch.set_alpha(0)
        position = ax.get_position()
        left, top, w, h = map(float, slot.get('data-rect').split())
        scale_x = w / (position.width * width)
        scale_y = h / (position.height * height)
        transform = (f'translate({left} {top}) scale({scale_x} {scale_y}) '
                     f'translate({-position.x0 * width} {-(1 - position.y1) * height})')
        placements.append((name, slot, transform))

    for item in list(figure.texts):
        item.remove()
    buffer = BytesIO()
    with mpl.rc_context({'svg.hashsalt': 'Japanese dietary pathways Figure 1'}):
        figure.savefig(buffer, format='svg', transparent=True, metadata={'Date': None})
    plt.close(figure)
    charts = etree.fromstring(buffer.getvalue())
    # IDs from the plotting backend also occur in the editor's layout.
    ids = {node.get('id') for node in charts.iter() if node.get('id')}
    for node in charts.iter():
        for key, value in list(node.attrib.items()):
            if key == 'id':
                node.set(key, 'plot-' + value)
            elif value.startswith('#') and value[1:] in ids:
                node.set(key, '#plot-' + value[1:])
            elif 'url(#' in value:
                node.set(key, re.sub(r'url\(#([^)]+)\)', r'url(#plot-\1)', value))
    defs = artwork.getroot().find(SVG + 'defs')
    for element in charts.findall(SVG + 'defs'):
        for child in element:
            if child.tag != SVG + 'style':
                defs.append(deepcopy(child))
    for name, slot, transform in placements:
        plot = charts.xpath('//*[@id=$id]', id='plot-' + name)[0]
        slot.set('transform', transform)
        slot.set('stroke-linejoin', 'round')
        slot.set('stroke-linecap', 'butt')
        slot.append(deepcopy(plot))
    for text in artwork.xpath('//*[@data-cost-panel]'):
        group = figure1.costs[text.get('data-cost-panel')]
        text.text = f"{group.loc[text.get('data-age'), 'total_cost']:,.0f}"
    for text in artwork.xpath('//*[@data-stat]'):
        stat = text.get('data-stat')
        value = figure1.regressions.loc[text.get('data-outcome'), stat]
        label = 'R²' if stat == 'R2' else 'Slope'
        text.text = f'{label} = {value:.2f}'.replace('-', '\u2212')
    artwork.write(str(path), encoding='UTF-8', xml_declaration=True)


def rasterize(svg_path, png_path, chromium):
    """Export the same vector artwork on a white canvas at 600 dpi."""
    with TemporaryDirectory() as temp:
        work = Path(temp)
        # Two device pixels per viewport pixel give an exact 3,780 × 4,070 export.
        style = ('html, body, svg {width: 1890px; height: 2035px; '
                 'margin: 0; overflow: hidden; background: white}')
        svg = etree.tostring(etree.parse(str(svg_path)).getroot(), encoding='unicode')
        html = work / 'figure.html'
        html.write_text(f'<!doctype html><meta charset="utf-8"><style>{style}</style>{svg}',
                        encoding='utf-8')
        screenshot = work / 'figure.png'
        subprocess.run([str(chromium), '--headless', '--hide-scrollbars',
                        f'--user-data-dir={work / "profile"}', '--window-size=1890,2035',
                        '--force-device-scale-factor=2', f'--screenshot={screenshot}',
                        html.as_uri()], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with Image.open(screenshot) as image:
            if image.size != (3780, 4070):
                raise ValueError(f'Unexpected PNG dimensions {image.size}')
            image.convert('RGB').save(png_path, dpi=(600, 600))
