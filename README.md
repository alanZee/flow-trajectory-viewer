# Flow Comparison Viewer

Compare two-dimensional velocity fields from different models in a browser. Select cases, models and prediction times, then download the comparison as PNG, PDF or SVG. You can inspect velocity components, speed, vorticity, divergence and streamlines. With a reference field, you can also plot velocity error.

## Start

Python 3.10–3.13 is recommended.

```sh
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell uses .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Open the local address printed in the terminal. Select **Example** for two synthetic cases. To test the same upload workflow as your own data, run `python examples/make_demo.py`, select **Import data** and upload the resulting `comparison-example.npz`. Files are read by the Streamlit process. Keep it running locally when working with private data.

## Import your comparison

Each upload is one **NumPy `.npz` file**. List models and cases in a small JSON description called `metadata`. Save arrays with the case ID as a prefix. For example, given arrays `x`, `y`, `times`, `prediction` and `reference`:

```python
import json
import numpy as np

metadata = {
    "schema": "flow-comparison-v1",
    "models": [{"id": "my_model", "label": "My model"}],
    "cases": [{"id": "wake", "label": "Cylinder wake"}],
}
np.savez_compressed(
    "my-comparison.npz",
    metadata=np.array(json.dumps(metadata)),
    wake__x=x,
    wake__y=y,
    wake__time=times,
    wake__my_model=prediction,
    wake__reference=reference,
)
```

| Array name | What to put in it |
| --- | --- |
| `CASE__x`, `CASE__y` | One-dimensional, strictly increasing physical coordinates. Each axis needs at least three points. |
| `CASE__time` | One-dimensional, strictly increasing times. All fields for the case share these times. Each row of the plot reports its own physical time. |
| `CASE__MODEL` | A real numeric array with shape `(time, 2, y, x)`. Component 0 is horizontal velocity and component 1 is vertical velocity. Use the same grid and units for all fields of the case. |
| `CASE__reference` | Optional reference velocity with the same shape. Error is the magnitude of the velocity-vector difference. |

- Add more entries to `models` and `cases`, then add the matching arrays. IDs start with a letter and use letters, digits or underscores. Keep IDs distinct within each list and avoid double underscores. The label is the displayed name.
- Omit a model's array if it was unavailable for a case. Each case needs at least one prediction. Nonfinite prediction cells are shown as missing data.
- The default `"boundary": "cartesian"` uses coordinate-aware finite differences to derive vorticity and divergence. On a uniformly spaced periodic grid, set `"boundary": "periodic"` and omit duplicate periodic endpoints. Streamlines need uniformly spaced axes. Interpolate staggered, curvilinear or unstructured fields to a common Cartesian grid first.
- The uploader accepts up to 24 cases and 12 models per pack. Split very large packs by case or time. The Streamlit upload limit applies to the compressed file and this app allows up to 512 MiB of uncompressed arrays.

In **Single step**, the order of selected cases and models controls row and column order. Deselect and reselect items to move them to the end. In **Trajectory**, select one case and model and choose a time range. The figure samples up to 28 original frames from that range. Use **Color scale** for custom limits across panels.

## 中文速览

启动后先选 **Example** 看示例。导入自己的数据时，按上方代码把数组保存成一个 `.npz` 文件，在侧栏选 **Import data** 并上传。每个案例可有多种模型，参考场可省略。速度数组必须按「时间、速度分量、y、x」排列，两个速度分量依次为水平、竖直速度。一个案例中的预测与参考必须共用网格、物理时刻和单位。选好案例及模型后，可下载 PNG、PDF 或 SVG。
