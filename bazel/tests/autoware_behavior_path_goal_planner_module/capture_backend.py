# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Capture the figures displayed by the unchanged native examples."""
import json
import os
from pathlib import Path

from matplotlib import _pylab_helpers
from matplotlib.backend_bases import FigureManagerBase
from matplotlib.backends.backend_agg import FigureCanvasAgg

FigureCanvas = FigureCanvasAgg
FigureManager = FigureManagerBase


def show(*args, **kwargs):
    output = Path(os.environ['GOAL_EXAMPLE_OUTPUT'])
    summaries = []
    for index, manager in enumerate(_pylab_helpers.Gcf.get_all_fig_managers()):
        figure = manager.canvas.figure
        figure.savefig(output / f'figure-{index}.png')
        summaries.append([len(axes.lines) for axes in figure.axes])
    (output / 'figures.json').write_text(json.dumps(summaries))
