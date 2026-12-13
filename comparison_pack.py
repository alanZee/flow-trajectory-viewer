"""Read a self-contained comparison pack without extracting files."""
from dataclasses import dataclass
import json
from math import prod
import re
from zipfile import ZipFile

import numpy as np

SCHEMA = 'flow-comparison-v1'
MAX_UNPACKED_BYTES = 512 * 1024**2
MAX_CASES = 24
MAX_MODELS = 12
ID = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,39}\Z')
RESERVED = {'metadata', 'reference', 'initial', 'time', 'x', 'y'}


@dataclass
class Dataset:
    metadata: dict
    fields: dict
    has_reference: bool


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def entries(items, kind, limit):
    require(isinstance(items, list) and 0 < len(items) <= limit, f'Provide 1–{limit} {kind} entries.')
    seen = set()
    for item in items:
        require(isinstance(item, dict), f'Each {kind} entry must be an object.')
        name, label = item.get('id'), item.get('label')
        require(isinstance(name, str) and ID.fullmatch(name) and '__' not in name and name not in RESERVED,
                f'Invalid {kind} ID. Use 1–40 letters, digits or underscores, beginning with a letter.')
        require(name not in seen, f'Duplicate {kind} ID: {name}.')
        require(isinstance(label, str) and label.strip() and len(label) <= 60 and label.isprintable(),
                f'Provide a printable {kind} label up to 60 characters for {name}.')
        seen.add(name)
        yield name, label.strip(), item


def vector(arrays, key, min_size):
    require(key in arrays.files, f'Missing array: {key}.')
    values = arrays[key]
    require(values.ndim == 1 and values.size >= min_size and values.dtype.kind in 'fiu'
            and np.isfinite(values).all(), f'{key} must be a finite numeric vector of length ≥ {min_size}.')
    values = values.astype(float, copy=False)
    require(np.all(np.diff(values) > 0), f'{key} must increase strictly.')
    return values


def velocity(arrays, key, shape, *, truth=False):
    data = arrays[key]
    require(data.shape == shape and data.dtype.kind in 'fiu',
            f'{key} must be a real array of shape {shape} in (time, component, y, x) order.')
    if truth:
        require(np.isfinite(data).all(), f'{key} contains nonfinite reference values.')
    return data


def read_fields(arrays):
    require('metadata' in arrays.files, 'The NPZ needs a scalar Unicode JSON string named metadata.')
    field = arrays['metadata']
    require(field.shape == () and field.dtype.kind == 'U' and field.nbytes <= 64 * 1024,
            'Save metadata as a scalar Unicode JSON string.')
    meta = json.loads(field.item())
    require(isinstance(meta, dict) and meta.get('schema') == SCHEMA, f'metadata.schema must be "{SCHEMA}".')
    models = {name: label for name, label, _ in entries(meta.get('models'), 'model', MAX_MODELS)}
    fields, cases = {}, []
    has_reference = False
    for key, label, record in entries(meta.get('cases'), 'case', MAX_CASES):
        prefix = f'{key}__'
        times, x, y = (vector(arrays, f'{prefix}{axis}', minimum)
                       for axis, minimum in (('time', 1), ('x', 3), ('y', 3)))
        shape = (len(times), 2, len(y), len(x))
        steps = np.arange(1, len(times) + 1)
        mode = record.get('boundary', 'cartesian')
        require(mode in ('cartesian', 'periodic'), f'{key}: boundary must be "cartesian" or "periodic".')
        domain = [float(x[-1] - x[0]), float(y[-1] - y[0])]
        if mode == 'periodic':
            for axis, grid in (('x', x), ('y', y)):
                spacing = np.diff(grid)
                require(np.allclose(spacing, spacing[0], rtol=1e-5, atol=1e-12),
                        f'{key}__{axis} must be uniformly spaced for a periodic grid.')
            domain = [(grid[1] - grid[0]) * len(grid) for grid in (x, y)]
        reference_key = prefix + 'reference'
        truth = velocity(arrays, reference_key, shape, truth=True) if reference_key in arrays.files else None
        has_reference |= truth is not None
        predictions = {}
        for name in models:
            array_key = prefix + name
            if array_key not in arrays.files:
                continue
            data = velocity(arrays, array_key, shape)
            states = np.where(np.isfinite(data).all(axis=(1, 2, 3)), 1, -1)
            predictions[name] = {'velocity': data, 'times': times, 'steps': steps, 'status': states}
        require(predictions, f'{key}: add a velocity array for at least one model.')
        reference = {'velocity': truth, 'x': x, 'y': y, 'times': times, 'steps': steps}
        cases.append({'id': key, 'label': label, 'imported': True, 'planned_steps': len(times),
                      'kind': 'periodic_velocity' if mode == 'periodic' else 'cartesian',
                      'domain': domain, 'models': {name: {'status': 'COMPLETE', 'file': name}
                                                   for name in predictions}})
        fields[key] = reference, predictions
    present = {name for case in cases for name in case['models']}
    return Dataset({'cases': cases, 'model_labels': {'reference': 'Reference', 'initial': 'Input state', **models},
                    'model_order': [name for name in models if name in present]}, fields, has_reference)


def check_payload(archive, member):
    # Compare declared array bytes with the archive size before NumPy allocates.
    with archive.open(member) as field:
        version = np.lib.format.read_magic(field)
        readers = {(1, 0): np.lib.format.read_array_header_1_0, (2, 0): np.lib.format.read_array_header_2_0}
        require(version in readers, f'Unsupported NumPy format in {member.filename}.')
        shape, _, dtype = readers[version](field, max_header_size=10000)
        expected_kind = 'U' if member.filename == 'metadata.npy' else 'fiu'
        require(dtype.kind in expected_kind and not dtype.hasobject, f'Unsupported dtype in {member.filename}.')
        require(prod(shape) * dtype.itemsize == member.file_size - field.tell(),
                f'Array size does not match its header in {member.filename}.')


def load_import(stream):
    stream.seek(0)
    with ZipFile(stream) as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        require(len(names) == len(set(names)) and 1 <= len(names) <= MAX_CASES * (MAX_MODELS + 4) + 1,
                'The NPZ contains duplicate or too many arrays.')
        require(all(re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*\.npy', name) for name in names),
                'The NPZ must contain flat, named NumPy arrays.')
        require(sum(member.file_size for member in members) <= MAX_UNPACKED_BYTES,
                'The NPZ exceeds 512 MiB after decompression. Export fewer times or lower grid resolution.')
        for member in members:
            check_payload(archive, member)
    stream.seek(0)
    with np.load(stream, allow_pickle=False, max_header_size=10000) as arrays:
        return read_fields(arrays)
