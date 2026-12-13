"""Generate a synthetic example that works with the upload control."""
import io
import json
import sys
from pathlib import Path

import numpy as np


def demo():
    metadata = {
        'schema': 'flow-comparison-v1',
        'models': [
            {'id': 'coarse', 'label': 'Coarse model'},
            {'id': 'refined', 'label': 'Refined model'},
        ],
        'cases': [
            {'id': 'shear', 'label': 'Bending shear layer', 'boundary': 'periodic'},
            {'id': 'vortices', 'label': 'Drifting vortices', 'boundary': 'cartesian'},
        ],
    }
    arrays = {'metadata': np.array(json.dumps(metadata))}
    for index, case in enumerate(metadata['cases']):
        x = np.linspace(0, 6, 54, endpoint=False)
        y = np.linspace(0, 4, 36, endpoint=False)
        t = np.linspace(.15, 1.2, 8)
        tt, yy, xx = np.meshgrid(t, y, x, indexing='ij')
        if index == 0:
            phase = 2 * np.pi * yy / 4 + .5 * np.sin(2 * np.pi * (xx - tt) / 6)
            u = np.sin(phase)
            v = .22 * np.cos(phase + 2 * np.pi * xx / 6)
        else:
            xx = xx - 1.6 - tt
            yy = yy - 1.65 - .4 * tt
            core = np.exp(-xx**2 - 1.7 * yy**2)
            u = -.9 * yy * core
            v = 1.7 * xx * core
        delta = np.sin(.8 * xx + 1.4 * yy) * np.sin(tt)
        prefix = case['id'] + '__'
        arrays.update({prefix + 'time': t, prefix + 'x': x, prefix + 'y': y,
                       prefix + 'reference': np.stack((u, v), axis=1),
                       prefix + 'coarse': np.stack((u + .3 * delta, .91 * v), axis=1),
                       prefix + 'refined': np.stack((u + .07 * delta, .98 * v), axis=1)})
    output = io.BytesIO()
    np.savez_compressed(output, **arrays)
    output.seek(0)
    return output


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('comparison-example.npz')
    path.write_bytes(demo().getvalue())
    print(path)
