# Flow Comparison Viewer

[English](#english) · [简体中文](#简体中文)

## English

Flow Comparison Viewer is a local browser app for comparing saved two-dimensional velocity fields. It shows horizontal and vertical velocity, velocity magnitude, vorticity, divergence, streamlines, and velocity error when a reference is provided. Figures export as PNG, PDF, or SVG.

### Installation and launch

Use Python 3.10–3.13. Open a terminal in the repository directory and create an environment.

```sh
python -m venv .venv
```

On macOS or Linux, activate it with `source .venv/bin/activate`. On Windows PowerShell, use `.\.venv\Scripts\Activate.ps1`. Install the dependencies and start the app.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Open the local address printed in the terminal, usually `http://127.0.0.1:8501`. Choose **Example** in the sidebar to see two generated cases. To try the upload workflow, run `python examples/make_demo.py`, choose **Import data**, and upload `comparison-example.npz`. The app reads the file on the machine where it runs. Press Ctrl+C in the terminal to stop it.

### Comparing fields

- **Single step** places the selected cases in rows and models in columns. The selection order sets the order in the figure. Compare by output step or by progress through each case's time window. Each row shows its actual step and physical time.
- **Trajectory** shows one case and one model at up to 28 recorded times in the selected range, with a matching reference when available.
- Use **Quantity** to choose the field and **Color scale** to adjust the limits. Use the download buttons below the figure for PNG, PDF, or SVG.

### Importing your data

Put the cases and models you want to compare into one NumPy `.npz` file. Its `metadata` array stores a single JSON string. Each data array starts with a case ID followed by two underscores.

Here is a complete example that writes one case, one model, and a reference. Replace the arrays with your own results.

```python
import json
import numpy as np

x = np.linspace(0.0, 2.0, 9)
y = np.linspace(0.0, 1.0, 5)
times = np.array([0.1, 0.2, 0.3])
yy, xx = np.meshgrid(y, x, indexing="ij")
u = np.sin(np.pi * yy)[None, :, :] * np.exp(-times[:, None, None])
v = 0.1 * np.cos(np.pi * xx)[None, :, :] * np.exp(-times[:, None, None])
reference = np.stack((u, v), axis=1)
prediction = 0.97 * reference

metadata = {
    "schema": "flow-comparison-v1",
    "models": [{"id": "my_model", "label": "My model"}],
    "cases": [{"id": "wake", "label": "Example flow", "boundary": "cartesian"}],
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

| Array name | Contents |
| --- | --- |
| `CASE__x`, `CASE__y` | One-dimensional, finite, strictly increasing physical coordinates. Use at least three points per axis. |
| `CASE__time` | One-dimensional, finite, strictly increasing physical times. One or more time values are supported. |
| `CASE__MODEL` | A real array with shape `(time, 2, y, x)`. Component 0 is horizontal velocity and component 1 is vertical velocity. |
| `CASE__reference` | Optional finite reference velocity with the same shape. Velocity error is the magnitude of the vector difference at the same time. |

- Within each case, every model and its reference must use the same grid, physical times, and units. Add entries to `models` and `cases` and provide the corresponding arrays. If a model is missing for a case, omit its array. Each case needs at least one model.
- IDs are 1–40 ASCII letters, digits, or underscores, start with a letter, and contain no double underscores. Keep IDs unique within each list. The user-facing `label` can be up to 60 characters. The names `metadata`, `reference`, `initial`, `time`, `x`, and `y` are reserved.
- `"boundary": "cartesian"` is the default and supports nonuniform Cartesian coordinates. For `"boundary": "periodic"`, use uniformly spaced axes and omit duplicate periodic endpoints. Streamlines need uniform spacing. Interpolate staggered, curvilinear, or unstructured fields to a shared Cartesian grid before importing.
- Nonfinite prediction cells are marked in the figure. Each pack supports up to 24 cases, 12 models, and 512 MiB of uncompressed arrays. For large data, try a smaller range of times or split the cases into several packs. The Streamlit server also limits the compressed upload size.

## 简体中文

流场对比查看器在本机浏览器中运行，用于对比已经保存的二维速度场。可以查看水平和竖直速度、速度幅值、涡量、散度和流线。提供参考场后，还可以查看速度误差。图件支持导出 PNG、PDF 或 SVG。

### 安装和启动

使用 Python 3.10–3.13。在本仓库目录打开终端并创建虚拟环境。

```sh
python -m venv .venv
```

macOS 或 Linux 用 `source .venv/bin/activate` 激活环境。Windows PowerShell 用 `.\.venv\Scripts\Activate.ps1`。然后安装依赖并启动工具。

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

在浏览器打开终端显示的本地地址，通常是 `http://127.0.0.1:8501`。在侧栏选 **Example** 可查看两个合成案例。要试用上传流程，运行 `python examples/make_demo.py`，选择 **Import data**，再上传生成的 `comparison-example.npz`。文件由运行工具的本机读取。要停止，在终端按 Ctrl+C。

### 对比流场

- **Single step（单步对比）** 将案例排成行、模型排成列，选择顺序就是图中的排列顺序。可按输出步号对齐，也可按各案例时间窗内的预测进度对齐。每行标出实际步号和物理时刻。
- **Trajectory（轨迹对比）** 展示一个案例、一个模型在所选时间范围内的至多 28 个已保存时刻。有参考场时会同时显示同一时刻的参考解。
- 在 **Quantity** 中选择场量，在 **Color scale** 中调整色标。用图下方的按钮下载 PNG、PDF 或 SVG。

### 导入自己的数据

把要对比的案例和模型保存到一个 NumPy `.npz` 文件中。`metadata` 保存一段 JSON 字符串。每个数据数组的键都以案例 ID 开头，后接两个下划线。

以下是一份可以直接运行的示例，包含一个案例、一个模型和参考场。使用时换成你自己的数组即可。

```python
import json
import numpy as np

x = np.linspace(0.0, 2.0, 9)
y = np.linspace(0.0, 1.0, 5)
times = np.array([0.1, 0.2, 0.3])
yy, xx = np.meshgrid(y, x, indexing="ij")
u = np.sin(np.pi * yy)[None, :, :] * np.exp(-times[:, None, None])
v = 0.1 * np.cos(np.pi * xx)[None, :, :] * np.exp(-times[:, None, None])
reference = np.stack((u, v), axis=1)
prediction = 0.97 * reference

metadata = {
    "schema": "flow-comparison-v1",
    "models": [{"id": "my_model", "label": "我的模型"}],
    "cases": [{"id": "wake", "label": "流动示例", "boundary": "cartesian"}],
}
np.savez_compressed(
    "my-comparison.npz",
    metadata=np.array(json.dumps(metadata, ensure_ascii=False)),
    wake__x=x,
    wake__y=y,
    wake__time=times,
    wake__my_model=prediction,
    wake__reference=reference,
)
```

| 数组名 | 含义与要求 |
| --- | --- |
| `CASE__x`、`CASE__y` | 一维物理坐标，数值有限且严格递增，每个方向至少 3 个点。 |
| `CASE__time` | 一维物理时间，数值有限且严格递增，可提供一个或多个时刻。 |
| `CASE__MODEL` | 实数数组，形状为 `(时间, 2, y, x)`。第 0 个分量是水平速度，第 1 个分量是竖直速度。 |
| `CASE__reference` | 可选的参考速度场。形状相同，数值有限。速度误差取同一时刻预测与参考的速度向量差的幅值。 |

- 同一案例的模型和参考场共用网格、物理时刻和单位。在 `models` 和 `cases` 中增加条目时，同时补上对应数组。某个案例缺少某个模型时，可省略该模型的数组。每个案例至少有一个模型。
- ID 长度为 1–40，只用英文字母、数字和下划线，以字母开头，且不能含连续两个下划线。每个列表中的 ID 各自唯一。图中显示的 `label` 最长 60 个字符。`metadata`、`reference`、`initial`、`time`、`x`、`y` 为保留名。
- 默认 `"boundary": "cartesian"` 支持非均匀笛卡尔坐标。`"boundary": "periodic"` 要用均匀网格，并去掉周期方向重复的端点。流线需要均匀网格。交错、曲线或非结构网格应先插值到共同的笛卡尔网格。
- 图中会标出预测场的非有限值。单个文件最多支持 24 个案例、12 个模型和 512 MiB 的解压后数组。文件过大时，可缩短时间范围或分包上传。Streamlit 还限制上传文件压缩后的大小。
