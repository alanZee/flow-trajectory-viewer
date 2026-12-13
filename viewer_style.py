"""Shared visual components for field comparison figures."""
import numpy as np

MODES = {
    "u": ("u", r"Horizontal velocity $u$"),
    "v": ("v", r"Vertical velocity $v$"),
    "speed": ("velocity_magnitude", r"Velocity magnitude $\|\mathbf{u}\|_2$"),
    "omega": ("vorticity", r"Vorticity $\omega$"),
    "divergence": ("divergence", r"Velocity divergence $\nabla\cdot\mathbf{u}$"),
    "streamlines": ("streamlines", "Instantaneous streamlines"),
    "vector_error": ("velocity_error_magnitude", r"Velocity error magnitude $\|\widehat{\mathbf{u}}-\mathbf{u}_{\mathrm{ref}}\|_2$"),
}
STYLE = {
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 7, "mathtext.fontset": "dejavusans", "pdf.fonttype": 42,
    "svg.fonttype": "none", "axes.linewidth": .4, "savefig.facecolor": "white",
}
WIDTH, PANEL, GAP, LEFT, PITCH = 178, 15.0, 1.45, 31.0, 19.65
ROW_LABEL_GAP = 3.5  # mm from the label to the first field panel


def clock_label(step, time=None):
    label = f"step = {int(step)}"
    return label if time is None else f"{label}, t = {float(time):.6g}"

def draw_row_caption(fig, x, y, label, prediction_clock):
    label = "\n".join(line for line in (label, prediction_clock) if line)
    fig.text(x, y, label, fontsize=6.25, va="center", ha="right", linespacing=1.16, parse_math=False)

def draw_input_clock(fig, x, y, height, clock):
    if clock:
        fig.text((x + PANEL / 2) / (fig.get_figwidth() * 25.4), (y - .65) / height, clock,
                 fontsize=5.9, ha="center", va="top")

def format_tick(value, _):
    if value == 0:
        return "0"
    exponent = int(np.floor(np.log10(abs(value))))
    if -2 <= exponent <= 1:
        return f"{value:.2g}".replace("-", "−")
    mantissa = value / 10.0**exponent
    if abs(mantissa) >= 9.95:
        exponent += 1
        mantissa /= 10
    if np.isclose(abs(mantissa), 1, atol=.05):
        return "$" + ("-" if mantissa < 0 else "") + rf"10^{{{exponent}}}$"
    return "$" + rf"{mantissa:.1f}\!\times\!10^{{{exponent}}}$"

def ticks_for(norm, mode):
    low, high = norm.vmin, norm.vmax
    if mode == "divergence":
        mid = float(norm.inverse(.75))
        power = 10.0**round(np.log10(mid))
        if .66 < norm(power) < .86:
            mid = power
        return [low, -mid, 0, mid, high]
    if mode == "vector_error":
        decades = np.arange(np.ceil(np.log10(low)), np.floor(np.log10(high)) + 1)
        if len(decades) >= 3:
            indexes = np.rint(np.linspace(0, len(decades)-1, min(5, len(decades)))).astype(int)
            return 10.0**decades[indexes]
        return np.geomspace(low, high, 3)
    return [low, (low + high) * .5, high]

def axes_mm(fig, x, y, width, height, total):
    figure_width = fig.get_figwidth() * 25.4
    return fig.add_axes([x / figure_width, y / total, width / figure_width, height / total])

def streamline(ax, u, v, x, y):
    if not (np.isfinite(u).all() and np.isfinite(v).all()):
        return
    scale = max(float(abs(u).max()), float(abs(v).max()), 1e-300)
    limits = ax.get_xlim(), ax.get_ylim()
    try:
        ax.streamplot(x, y, u / scale, v / scale, color="#222222", density=.65,
                      linewidth=.35, arrowsize=.45, minlength=.03)
    except (ValueError, RuntimeError):
        ax.text(.5, .5, "Streamlines\nunavailable", transform=ax.transAxes, ha="center",
                va="center", fontsize=5.6, backgroundcolor="white")
    ax.set(xlim=limits[0], ylim=limits[1])
