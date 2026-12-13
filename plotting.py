"""Display-only operators reused from the experiment's frozen plotting code.
No model loading, inference, or training imports.
"""
import io
import textwrap
from threading import RLock

import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, LogNorm, SymLogNorm, ListedColormap
from matplotlib.ticker import FuncFormatter
def periodic_derivative(a,L,axis):
 k=2*np.pi*np.fft.fftfreq(a.shape[axis],d=L/a.shape[axis]);shape=[1]*a.ndim;shape[axis]=len(k)
 return np.fft.ifft(np.fft.fft(a,axis=axis)*(1j*k.reshape(shape)),axis=axis).real

def physical_fields(a,kind,domain,d):
 """Return cell/nodal u,v,curl and physical coordinates, never structural padding."""
 a=np.asarray(a,dtype=np.float64)
 if kind=='cavity_mac':
  n=a.shape[-1]-1;dx=domain[0]/n;dy=domain[1]/n;u=a[0,:n,:n+1];v=a[1,:n+1,:n]
  dvdx=np.empty((n+1,n+1));dudy=np.empty_like(dvdx)
  dvdx[:,1:n]=np.diff(v,axis=1)/dx;dudy[1:n,:]=np.diff(u,axis=0)/dy
  # Quadratic Dirichlet closure through wall and first two staggered samples.
  dvdx[:,0]=(9*v[:,0]-v[:,1])/(3*dx);dvdx[:,-1]=(-9*v[:,-1]+v[:,-2])/(3*dx)
  lid=np.ones(n+1);lid[[0,-1]]=0 # singular lid corners obey normal priority
  dudy[0,:]=(9*u[0,:]-u[1,:])/(3*dy);dudy[-1,:]=(8*lid-9*u[-1,:]+u[-2,:])/(3*dy)
  w=dvdx-dudy;w=.25*(w[:-1,:-1]+w[1:,:-1]+w[:-1,1:]+w[1:,1:])
  return .5*(u[:,:-1]+u[:,1:]),.5*(v[:-1,:]+v[1:,:]),w,(np.arange(n)+.5)*dx,(np.arange(n)+.5)*dy
 u=a[0];v=a[1] if len(a)>1 else np.zeros_like(u)
 x=d.get('x',np.arange(u.shape[1])*domain[0]/u.shape[1]);y=d.get('y',np.arange(u.shape[0])*domain[1]/u.shape[0])
 if kind=='cartesian':w=np.gradient(v,x,axis=1,edge_order=2)-np.gradient(u,y,axis=0,edge_order=2)
 elif kind=='periodic_velocity':w=periodic_derivative(v,domain[0],1)-periodic_derivative(u,domain[1],0)
 else:w=periodic_derivative(v,domain[0],1)-np.gradient(u,y,axis=0,edge_order=2)
 return u,v,w,x,y

def derivative(a,L,axis):
 n=a.shape[axis];k=2*np.pi*np.fft.fftfreq(n,d=L/n)
 if n%2==0:k[n//2]=0
 sh=[1]*a.ndim;sh[axis]=n
 return np.fft.ifft(np.fft.fft(a,axis=axis)*(1j*k.reshape(sh)),axis=axis).real

def native_fields(a,kind,domain):
 a=np.asarray(a,dtype=np.float64)
 if kind=='cavity_mac':
  n=a.shape[-1]-1;dx=domain[0]/n;dy=domain[1]/n;u=a[...,0,:n,:];v=a[...,1,:,:n]
  div=np.diff(u,axis=-1)/dx+np.diff(v,axis=-2)/dy
  dvdx=np.empty((*u.shape[:-2],n+1,n+1));dudy=np.empty_like(dvdx)
  dvdx[...,1:n]=np.diff(v,axis=-1)/dx;dudy[...,1:n,:]=np.diff(u,axis=-2)/dy
  dvdx[...,0]=(9*v[...,0]-v[...,1])/(3*dx);dvdx[...,-1]=(-9*v[...,-1]+v[...,-2])/(3*dx)
  lid=np.ones(n+1);lid[[0,-1]]=0
  dudy[...,0,:]=(9*u[...,0,:]-u[...,1,:])/(3*dy);dudy[...,-1,:]=(8*lid-9*u[...,-1,:]+u[...,-2,:])/(3*dy)
  w=dvdx-dudy;w=.25*(w[...,:-1,:-1]+w[...,1:,:-1]+w[...,:-1,1:]+w[...,1:,1:]);return div,w
 u=a[...,0,:,:];v=a[...,1,:,:] if a.shape[-3]==2 else np.zeros_like(u)
 if kind=='periodic_velocity':return derivative(u,domain[0],-1)+derivative(v,domain[1],-2),derivative(v,domain[0],-1)-derivative(u,domain[1],-2)
 y=np.linspace(0,domain[1],u.shape[-2]);return derivative(u,domain[0],-1),-np.gradient(u,y,axis=-2,edge_order=2)

import viewer_style as plate

try:
    import viewer_local
except ModuleNotFoundError as exc:
    if exc.name != "viewer_local":
        raise
    viewer_local = None

MODEL_ORDER = viewer_local.MODEL_ORDER if viewer_local else ()
LABELS = viewer_local.LABELS if viewer_local else {"initial": "Input state", "reference": "Reference"}
FIELD_HEADERS = viewer_local.FIELD_HEADERS if viewer_local else {}
QUANTITIES = {'u': 'Horizontal velocity u', 'v': 'Vertical velocity v',
              'speed': 'Velocity magnitude', 'omega': 'Vorticity',
              'div': 'Velocity divergence', 'streamlines': 'Instantaneous streamlines',
              'error': 'Velocity error magnitude'}
STYLE = plate.STYLE
clock_label = plate.clock_label
FIGURE_LOCK = RLock()


def publication_title(mode):
    return plate.MODES[{'div': 'divergence', 'error': 'vector_error'}.get(mode, mode)][1]


def paper_case_id(case):
    return viewer_local.paper_case_id(case) if viewer_local else case['id']


def paper_case_label(case, numbered=False):
    return viewer_local.paper_case_label(case, numbered) if viewer_local else case['label']


def paper_case_order(case):
    return viewer_local.paper_case_order(case) if viewer_local else case['id']


def export_figure(fig, fmt, dpi=300):
    buffer = io.BytesIO()
    with FIGURE_LOCK, mpl.rc_context(STYLE):
        fig.savefig(buffer, format=fmt, dpi=dpi, facecolor='white')
    return buffer.getvalue()


def display(a, case, metadata, mode, reference=None):
    u,v,w,x,y=physical_fields(a,case['kind'],case['domain'],metadata)
    if mode=='u': z=u
    elif mode=='v': z=v
    elif mode in ('speed','streamlines'): z=np.hypot(u,v)
    elif mode=='omega':
        # Existing target_field_operators uses Nyquist-zero spectral derivatives.
        z = w if case['kind'] == 'cartesian' else native_fields(a,case['kind'],case['domain'])[1]
    elif mode=='div':
        if case['kind']=='cartesian':
            z = np.gradient(u,x,axis=1,edge_order=2) + np.gradient(v,y,axis=0,edge_order=2)
        elif case['kind']=='channel_relaxation':
            yy=np.linspace(0,case['domain'][1],a.shape[-2])
            z=derivative(u,case['domain'][0],-1)+np.gradient(v,yy,axis=-2,edge_order=2)
        else:z=native_fields(a,case['kind'],case['domain'])[0]
    elif mode=='error':
        ru,rv,_,_,_=physical_fields(reference,case['kind'],case['domain'],metadata)
        z=np.hypot(u-ru,v-rv)
    else: raise ValueError(mode)
    panel=dict(z=z,u=u,v=v,x=x,y=y)
    if reference is not None:
        refmode='speed' if mode=='error' else mode
        reference_panel=display(reference,case,metadata,refmode)
        panel['reference_z']=reference_panel['z']
        if mode in ('u','v'):
            panel['reference_speed']=np.hypot(reference_panel['u'],reference_panel['v'])
    return panel

def paper_norm(case, reference, mode, options):
    if viewer_local is None or not case or case.get('imported'):
        return None
    return viewer_local.paper_norm(case, reference, mode, options)


def norm_for(panels, mode, scale, symmetric, manual=None, archived=None):
    if archived is not None:
        return archived
    panels = [p for p in panels if p is not None]
    values = [p['z'][np.isfinite(p['z'])] for p in panels]
    references = [p['reference_z'][np.isfinite(p['reference_z'])]
                  for p in panels if 'reference_z' in p]
    if mode != 'div' and references:
        values = references
    values = [v for v in values if v.size]
    if scale == 'auto':
        scale = {'div': 'symlog', 'error': 'log'}.get(mode, 'linear')
    if manual is not None:
        low, high = manual
    elif values:
        low, high = min(float(v.min()) for v in values), max(float(v.max()) for v in values)
        if mode in ('speed', 'streamlines', 'error'):
            low, high = 0., 1.01 * high
        if mode in ('u', 'v', 'omega') or symmetric or scale == 'symlog':
            top = 1.01 * max(abs(low), abs(high))
            if top == 0 and mode in ('u', 'v'):
                top = 1.01 * max((float(np.max(p['reference_speed']))
                                  for p in panels if 'reference_speed' in p), default=0.)
            top = top or 1e-12
            low, high = -top, top
        if low == high:
            high = low + max(abs(low) * .01, 1e-12)
    else:
        low, high = 0., 1.
    if not np.isfinite([low, high]).all() or low >= high:
        raise ValueError('Color limits must be finite and min < max.')
    if scale == 'log':
        if mode not in ('speed', 'streamlines', 'error'):
            raise ValueError('Use a linear or symmetric logarithmic scale for signed fields.')
        if manual is not None and low <= 0:
            raise ValueError('Set a positive minimum for logarithmic color limits.')
        if low <= 0:
            positive = [float(v[v > 0].min()) for v in values if np.any(v > 0)]
            low = min(positive, default=high * 1e-4) if mode != 'error' else high * 1e-4
            if low >= high:
                low = high * .1
        return LogNorm(low, high)
    if scale == 'symlog':
        return SymLogNorm(max(abs(low), abs(high)) * 1e-3, vmin=low, vmax=high)
    return Normalize(low, high)


def field_colors(mode, norm):
    cmap = plt.get_cmap({'error': 'magma', 'streamlines': 'viridis'}.get(mode, 'RdBu_r')).copy()
    cmap.set_over('#FFB000')
    cmap.set_under('#76ADD8' if isinstance(norm, LogNorm) or mode == 'error' else '#111111')
    cmap.set_bad('#AEB3BD')
    return cmap


def draw(ax, panel, norm, cmap, mode, caption):
    ax.set(xticks=[], yticks=[], aspect='equal')
    if panel is None:
        ax.set_facecolor('#F1F1F1')
        label = 'Not\napplicable' if caption == 'Not applicable' else caption
        ax.text(.5, .5, label, transform=ax.transAxes, ha='center', va='center',
                fontsize=5.8, color='#3B414B', clip_on=True)
        return
    z = panel['z']
    shown = np.ma.masked_invalid(z)
    zero_white = mode == 'error' or isinstance(norm, LogNorm)
    if zero_white:
        shown = np.ma.masked_where(z == 0, shown)
    ax.pcolormesh(panel['x'], panel['y'], shown, shading='nearest', cmap=cmap, norm=norm, rasterized=mode != 'streamlines')
    if zero_white and np.any(z == 0):
        zero = ListedColormap(['white'])
        zero.set_bad((0, 0, 0, 0))
        ax.pcolormesh(panel['x'], panel['y'], np.ma.masked_where(z != 0, np.ones_like(z)),
                      shading='nearest', cmap=zero, vmin=0, vmax=1, rasterized=mode != 'streamlines')
    if mode == 'streamlines':
        plate.streamline(ax, panel['u'], panel['v'], panel['x'], panel['y'])
        ax.set_rasterization_zorder(2.25)
    if not np.isfinite(z).any():
        ax.text(.5, .5, 'Nonfinite\nprediction', transform=ax.transAxes, ha='center', va='center',
                fontsize=5.8, color='#3B414B', backgroundcolor='white')
    elif 'Nonfinite prediction' in caption:
        ax.text(.5, .04, 'Nonfinite cells', transform=ax.transAxes, ha='center', va='bottom',
                fontsize=5.4, color='#3B414B', backgroundcolor='white')


def colorbar(fig, ax, mode, norm, cmap, horizontal=False, *, publication=False, fit_symlog_ticks=False):
    extend = 'max' if mode in ('speed', 'streamlines') and norm.vmin <= 0 else 'both'
    if isinstance(norm, LogNorm):
        ticks = plate.ticks_for(norm, 'vector_error')
    elif isinstance(norm, SymLogNorm):
        if np.isclose(norm.vmin, -norm.vmax, rtol=1e-12, atol=0):
            ticks = plate.ticks_for(norm, 'divergence')
            if fit_symlog_ticks:
                height_pt = ax.get_position().height * fig.get_figheight() * 72
                if np.min(np.diff(norm(ticks))) * height_pt < 8.5:
                    ticks = norm.inverse(np.linspace(0, 1, 5))
        else:
            ticks = norm.inverse(np.linspace(0, 1, 4))
    else:
        ticks = plate.ticks_for(norm, 'speed')
    bar = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap=cmap), cax=ax, extend=extend,
                       orientation='horizontal' if horizontal else 'vertical',
                       ticks=ticks, format=FuncFormatter(plate.format_tick))
    fontsize = 7.2 if publication and isinstance(norm, (LogNorm, SymLogNorm)) else (6 if horizontal else 5.25)
    if (publication and isinstance(norm, (LogNorm, SymLogNorm))
            and fig.get_figwidth() <= plate.WIDTH / 25.4
            and max(abs(norm.vmin), abs(norm.vmax)) >= 1e10):
        fontsize = 6
    if publication and not horizontal and isinstance(norm, LogNorm) and len(ticks) > 2:
        height_pt = ax.get_position().height * fig.get_figheight() * 72
        minimum_gap = 1.3 * fontsize / max(height_pt, 1.)
        positions = np.asarray(norm(ticks), dtype=float)
        keep = [0]
        for index in range(1, len(ticks) - 1):
            if (positions[index] - positions[keep[-1]] >= minimum_gap
                    and positions[-1] - positions[index] >= minimum_gap):
                keep.append(index)
        keep.append(len(ticks) - 1)
        bar.set_ticks([ticks[index] for index in keep])
    bar.ax.tick_params(labelsize=fontsize, pad=1.1, length=1.8, width=.38)
    bar.minorticks_off()


def notes_for(mode, norms, archived_count, model_note=None):
    first = []
    if mode == 'streamlines':
        first.append('Color shows velocity magnitude.')
    if mode == 'div':
        first.append('Color limits match the final divergence field plates.' if archived_count
                     else 'Divergence limits use the displayed finite fields.')
    elif archived_count:
        first.append('Color limits use the reference fields where available.')
    if norms and all(isinstance(n, LogNorm) for n in norms):
        first.append('Logarithmic color scale.')
    elif norms and all(isinstance(n, SymLogNorm) for n in norms):
        first.append('Symmetric logarithmic color scale.')
    first = ' '.join(first)
    range_note = 'Gold denotes values above range. Grey denotes nonfinite cells.'
    if mode == 'error' or any(isinstance(n, LogNorm) for n in norms):
        range_note = 'White marks zero, blue positive values below range, gold above range, and grey nonfinite cells.'
    elif mode not in ('speed', 'streamlines') or any(n.vmin > 0 for n in norms):
        range_note = 'Gold and black mark above- and below-range values. Grey denotes nonfinite cells.'
    return [line for line in (first, range_note, model_note) if line]


def annotate(fig, title, notes, height):
    fig.text(.027, 1 - 2.4 / height, title, fontsize=8.3, fontweight='semibold', va='top')
    fig.text(.027, 2.1 / height, '\n'.join(notes), fontsize=5.9, va='bottom', linespacing=1.3)


def matrix(rows, names, mode, options, title, *, include_input=False,
           fit_symlog_ticks=False, model_labels=None):
    names = tuple(names)
    has_reference = any('reference' in row['panels'] for row in rows)
    columns = names if mode == 'error' else (
        (('initial',) if include_input else ()) + (('reference',) if has_reference else ()) + names
    )
    if model_labels is None:
        model_labels = LABELS
        extended = any(name not in MODEL_ORDER for name in names)
    else:
        extended = False
    pitch = plate.PANEL + (3.0 if extended else plate.GAP)
    max_columns = max(8, len(names) + 2) if extended else 8
    width = plate.WIDTH + max_columns * pitch - 8 * (plate.PANEL + plate.GAP)
    if extended:
        width += 8.0
    if model_labels is not LABELS:
        # Resolve longer uploaded names with wider columns and a compact artboard for small selections.
        longest = max(len(model_labels.get(name, name)) for name in names)
        pitch = max(plate.PANEL + plate.GAP + 2, min(27, 13 + longest * .45))
        width = max(104, plate.LEFT + len(columns) * pitch + 16)
        max_columns = len(columns)
    left = plate.LEFT + (max_columns - len(columns)) * pitch / 2
    label_x = (left - plate.ROW_LABEL_GAP) / width
    bar_x = left + len(columns) * pitch + 1.25
    if include_input and mode == 'div':
        bar_x -= 2.0
    footer = 12.5
    height = len(rows) * plate.PITCH + 12.6 + footer
    with FIGURE_LOCK, mpl.rc_context(STYLE):
        fig = plt.figure(figsize=(width / 25.4, height / 25.4), facecolor='white')
        norms = []
        archived_count = 0
        for i, row in enumerate(rows):
            y = footer + (len(rows)-1-i)*plate.PITCH + (plate.PITCH-plate.PANEL)/2
            label = '\n'.join(textwrap.fill(line, 22) for line in row['label'].splitlines())
            plate.draw_row_caption(fig, label_x, (y+plate.PANEL/2)/height, label, row.get("clock"))
            entries = [row['panels'].get(name, (None, 'Field\nunavailable')) for name in columns]
            fields = [field for field, _ in entries if field is not None]
            archived = row.get('archived_norm') if fields else None
            if archived is None and fields:
                archived = paper_norm(row.get('case'), row.get('reference'), mode, options)
            norm = norm_for(fields, mode, archived=archived, **options)
            cmap = field_colors(mode, norm)
            for j, (name, (panel, caption)) in enumerate(zip(columns, entries)):
                x = left + j * pitch
                if i == 0:
                    fig.text((x + plate.PANEL / 2) / width, (y + plate.PANEL + 1.9) / height,
                             model_labels.get(name, name) if model_labels is not LABELS else FIELD_HEADERS.get(name, LABELS.get(name, name)), ha='center', va='bottom',
                             fontsize=6.65, parse_math=False)
                ax = plate.axes_mm(fig, x, y, plate.PANEL, plate.PANEL, height)
                draw(ax, panel, norm, cmap, mode, caption)
                if name == 'initial':
                    plate.draw_input_clock(fig, x, y, height, row.get("initial_clock"))
            if fields:
                norms.append(norm)
                archived_count += int(archived is not None)
                colorbar(fig, plate.axes_mm(fig, bar_x, y, 1.25, plate.PANEL, height),
                         mode, norm, cmap, publication=include_input, fit_symlog_ticks=fit_symlog_ticks)
        model_note = viewer_local.figure_note(names) if viewer_local and model_labels is LABELS else None
        annotate(fig, title, notes_for(mode, norms, archived_count, model_note), height)
        return fig


def trajectory(entries, mode, options, title, *, case=None, reference=None):
    paired = mode != 'error' and any(entry['reference'][0] is not None for entry in entries)
    nrows = (len(entries)+3)//4
    footer, header, gap = 12., 19., 1.
    # Keep the full 28-time layout within a 244 mm portrait artboard.
    fields_per_row = 2 if paired else 1
    panel = min(24., (244.-header-footer-6*nrows)/(fields_per_row*nrows))
    pitch = fields_per_row*panel+6.
    height = footer+header+nrows*pitch
    with FIGURE_LOCK, mpl.rc_context(STYLE):
        fig = plt.figure(figsize=(plate.WIDTH/25.4, height/25.4), facecolor='white')
        fields = [entry[key][0] for entry in entries for key in (('prediction', 'reference')
                  if paired else ('prediction',)) if entry[key][0] is not None]
        archived = paper_norm(case, reference, mode, options) if fields else None
        norm = norm_for(fields, mode, archived=archived, **options)
        cmap = field_colors(mode, norm)
        for k, entry in enumerate(entries):
            row, col = divmod(k, 4)
            base = footer+(nrows-1-row)*pitch
            center = 37.5+col*34.5
            clock = entry.get('clock') or entry['reference'][1]
            fig.text(center/plate.WIDTH, (base+pitch-1.1)/height, clock,
                     ha='center', va='top', fontsize=6.25)
            for j, key in enumerate(('prediction', 'reference') if paired else ('prediction',)):
                y = base+(fields_per_row-1-j)*(panel+gap)+.65
                if col == 0 and paired:
                    name = entry['model'] if j == 0 else 'Reference'
                    label_x = (center - panel/2 - plate.ROW_LABEL_GAP) / plate.WIDTH
                    fig.text(label_x, (y+panel/2)/height, name,
                             fontsize=6.5, ha='right', va='center')
                ax = plate.axes_mm(fig, center-panel/2, y, panel, panel, height)
                field, caption = entry[key]
                draw(ax, field, norm, cmap, mode, caption)
        if fields:
            colorbar(fig, plate.axes_mm(fig, 40., height-10.5, 98., 1.65, height),
                     mode, norm, cmap, horizontal=True)
        model_note = viewer_local.figure_note([entries[0]['model']]) if viewer_local and not (case or {}).get('imported') else None
        notes = notes_for(mode, [norm] if fields else [], int(archived is not None), model_note)
        annotate(fig, title, notes, height)
        return fig
