# Kaoly (.kao) · Remontada Analysis

[![使用 Kaoly 编写](../../assets/kaoly.svg)](../../KAOLY.md)

[English](../../README.md) · [Español](../es/README.md) · [Català](../ca/README.md) · [简体中文](README.md) · [Français](../fr/README.md) · [Nederlands](../nl/README.md)

> 我是 Gabriel。我用自己设计的编程语言 **Kaoly** 做了这个项目。 **想试试 .kao 吗？**[告诉我你想用它做什么](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20)。一句话就够了。

*Cada passada, una nota.* 每一次传球，都是一个音符。听听梅西在温布利球场的 97 次成功传球，重温比利亚将比分改写为 4–0 的那次进攻，或者看看跟踪系统跟丢球员后会发生什么。

[聆听《Para Leo》](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [下载 v0.8.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0) · [Kaoly 指南](../../KAOLY.md) · [Python 库](../../LIBRARY.md)

## 编程语言与技术栈

| 编程语言 | [**Kaoly (`.kao`)**](../../KAOLY.md) |
| --- | --- |
| 运行环境 | Python 3 |
| 球员跟踪 | YOLO11n · ByteTrack |
| 声音与音乐 | NumPy · MIDI |
| 图形与视频 | Pillow · SVG · FFmpeg |

## Messi 10 · 跟踪一名球员

**[下载 Messi 10](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip)**，解压后打开 `follow.html`。在匿名球员模拟训练中，选择 `1.10` 或其他任意 ID 进行跟踪。白色箭头指向可能正在控球的球员。

安装命令行工具后，在仓库根目录下[打开 .messi 文件](../../docs/MESSI.md)。

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
```

用原始视频[校准两队球衣](../../docs/SHIRTREF.md)。[四种对比配色](../../docs/KITVIEW.md)只影响显示效果。暂停视频后，可以[手动标记足球位置](../../docs/SEEDBALL.md)、[查看可能的控球情况](../../docs/TOUCH.md)或检查[压缩后的运动轨迹](../../docs/ROUTES.md)。

[跟踪基准测试](../../benchmark/ID-GAPS.md)介绍了 HOTA 如何综合评估检测与跟踪效果，以及 IDF1 如何衡量每名球员能否始终匹配正确的 ID。[Claude Code 指南](../../CLAUDE.md)

## 用 Kaoly 做五个实验

[下载离线实验室](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip)，解压后打开 `lab.html`。

用 [Messi Vision 和 Football Multiverse](../../benchmark/VISION.md) 给传球方案排序，移动一名防守球员，看看排名如何变化。在 **3D Digital Twin** 中从球场视角体验模拟训练。用 [Kaoly Football Queries 和 Camp Nou Orchestra](../../docs/FOOTBALL.md) 筛选传球，把 2011 年温布利决赛谱成 1,059 个音符。

[实验室指南](../../docs/LAB.md) · [只发送需要的文件](../../docs/PACKETS.md)

[温布利的五次射门](../../docs/SHOTS.md) · [实时追踪](../../docs/LIVE.md) · [加速筛选](../../docs/PREPARED.md)

## 足球跟踪 · 给 ID 排序

一段仅三秒的德甲比赛视频产生了 **37 个临时 ID**。系统跟丢一名球员后，可能会给同一个人分配多个 ID。哪些轨迹属于同一个人？

**[在线查看全部 37 个 ID](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)**

点击 **Start review**，从得分最低的建议开始比较轨迹。选择 **Below cutoff** 可只查看低于阈值的建议。两段轨迹是否属于同一个人？请选择 **Same**（是）、**Different**（否）或 **Unsure**（不确定）。标注不会合并 ID。

[下载交互式示例](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html)，在本地打开 `ids.html`。关闭标签页前，点击 **Download JSON** 保存标注。下次打开同一份报告时，点击 **Load JSON** 即可继续审核。

### 同样是九帧，为什么权重不同？

ID `1.24` 和 `1.47` 各出现了九帧，平均信息量（`information_value`）分别为 **0.230** 和 **0.135**。位置重复时，新增信息很少。每次观测的权重取决于相邻帧之间的位移、可见度以及与其他轨迹的距离。

模型结合这些信息、轨迹覆盖率、中断情况和运动特征，估计每个 ID 持续跟踪同一人的程度。两个 ID 的 `identity_weight` 分别为 **0.765** 和 **0.077**。另一个模型比较前一条轨迹的终点与后一条轨迹的起点，给出的连接得分（`selection_score`）为 **0.942**。这些分数未经概率校准，球员身份仍未核实。

下面这段 **Kaoly**（`.kao`）代码可以生成排名。

```kao
from remontada.selection import select_ids
import json
from pathlib import Path
let report = json.loads(Path('examples/tracks.json').read_text())
let result = select_ids(report)
for track in result['tracks']:
    if track['id'] in ('1.24', '1.47'):
        show(track['id'], track['information_value'], track['identity_weight'])
for link in result['links']:
    if link['selected']:
        show(link['source'], link['target'], link['selection_score'])
```

在本地仓库中运行时，请使用 Python 3.10 或更高版本的虚拟环境。Kaoly 编译器目前尚未公开。安装包里包含原始源码和编译生成的 Python 代码，因此无需编译器即可运行以下命令。

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada select examples/tracks.json --out my-selection.json
remontada review examples/tracks.json --out my-review.html
```

你可以将输出与[示例排名](../../examples/ranking.json)对照。**SportsMOT 基准测试**是一项独立实验。我们从标注好的球员边界框中随机删除一部分，对其余框的位置施加扰动，再按帧输入 ByteTrack。实验使用 15 段足球视频进行训练，另用 15 段进行验证，以观察排名方法在可控误差下的表现。前面提到的 37 个 ID 所对应的球员身份未经核实。

### v0.6 · 当球员交叉跑动时

如果有球衣数据，`--hybrid` 会结合外观和运动信息进行匹配。它会标记需要人工复核的模糊匹配，并在缺乏视觉信息时仅根据运动轨迹判断。 [比较完整和部分球衣数据下的结果](../../benchmark/HYBRID.md)

### v0.5 · 在 SportsMOT 上找回更多轨迹连接

在同一次 SportsMOT 受控验证回放中，可选的 `--recall` 模型找回了 **740 个符合条件的真实连接中的 717 个**（**召回率 96.89%**）。模型选出的 731 个连接中有 14 个错误（**精确率 98.08%**）。在 v0.4 漏掉的 227 个连接中，新模型找回了 205 个，同时漏掉了 1 个 v0.4 已识别的连接。

在另一项模拟球员交叉跑动的测试中，召回率升至 44.67%，精确率降至 56.36%。合并轨迹前，请先核对建议的关联。

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

[对比两种模型在此次回放中的表现](../../benchmark/RECALL.md)

### v0.4 · SportsMOT 上的精确率为 96.98%，召回率为 69.32%

在预印本使用的同一组 15 段验证视频上，v0.4 仅凭运动数据选出了 **529 个轨迹连接**，其中 **513 个正确，16 个错误**。在 740 个符合条件的真实连接中，模型找回了 513 个。汇总结果超过了 95% 的精确率目标和 25% 的最低召回率要求。其中一个源视频的精确率低于 95%。

在另一个包含 120 个球员交叉跑位片段的模拟测试中，启用全部可选特征后，选择器的**精确率为 60.91%，召回率为 29.08%**。针对这些错误，我们又开发了一个可选的球衣与运动核验模块。[新模拟的测试结果](../../benchmark/VERIFICATION.md)仅适用于该生成器。真实比赛画面上的视觉核验准确率仍待评估。

[Kaoly 轨迹连接筛选源码](../../src/remontada/selection.kao) · [全部基准测试和方法](../../benchmark/SUITE.md)

#### 早期版本的结果

**v0.2** · 在同样保留 **80% 观测数据**的条件下，与按轨迹长度排序相比，各 ID 中不属于该 ID 下出现次数最多的那名球员的观测占比从 **6.82% 降至 4.25%**。模型提出了 775 个轨迹连接建议，其中 653 个正确，122 个错误。

**v0.3** · 将训练集上选定的阈值用于验证集后，**775 个建议中有 376 个**被列入待审核清单，其中包括 **122 个错误建议中的 92 个**和 284 个正确建议。其余 30 个错误建议未被标记。

[排名算法源码](../../src/remontada/identity.kao) · [英文预印本](../../paper/identity.pdf) · [复现基准测试](../../benchmark/README.md) · [Cui 等人的 SportsMOT 数据集](https://github.com/MCG-NJU/SportsMOT)（CC BY-NC 4.0）

## Para Leo · 97 次传球，97 个音符

2011 年在温布利球场，梅西把球传给了 11 位队友。每位接球队友在乐曲中都对应一种独特的音色。第二张图记录了巴萨以 5–0 获胜的那场西班牙国家德比中，梅西用左脚为大卫·比利亚送出的两次助攻。

<img width="20%" alt="2017 年 4 月 23 日，梅西举起自己的 10 号球衣。" src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="38%" src="../../examples/para-leo/para-leo.png" alt="《Para Leo》唱片上的 97 个彩色标记，分别代表梅西的 97 次成功传球。"></a>
<a href="../../examples/para-leo/antes-del-gol.svg"><img width="38%" src="../../examples/para-leo/antes-del-gol.png" alt="2010 年西班牙国家德比中梅西传给比利亚的两脚球。"></a>

[西班牙语献词](../../examples/para-leo/) · [温布利比赛研究](../../WEMBLEY.md) · [MP4、MP3、MIDI 和插图](../../downloads/README.md) · [Kaoly 源码](../../src/remontada/)

### Para Leo · 最后 46 个音符

我用 Kaoly、Pillow 和 FFmpeg 预处理了这段 20.5 秒的竖屏视频。下面的提示词可以直接粘贴到 Mac 版 Compound 中。最后的润色仍待在 Compound 中完成。

**[观看视频并复制提示词](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/)** · [下载预处理后的 MP4](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [制作流程和致谢](../../examples/compound/) · [提示词文件](../../examples/compound/prompt.txt) · [Compound 剪辑包](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip)

<details>
<summary>复制 Compound 提示词</summary>

```text
Finish para-leo-vertical.mp4 as a 9:16 tribute to Leo Messi in the style of a printed record sleeve. Warm the paper slightly, add a faint print texture to the blank margins and keep the navy disc crisp. Preserve all 615 frames in order, the pass colours, names, credits and original stereo mix in sync. Hold the existing “Gràcies, Leo.” ending. Add no footage, captions, logos, voice or music. Export 20.5 seconds at 1080 × 1920, 30 fps, H.264 with stereo AAC.
```

</details>

Editing workflow inspired by [Compound](https://compound.mov/).

### 用 Python 绘制一次传球

安装完成后，绘制一个场景，同时导出为 SVG 和 PNG 文件。

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

有关 Pillow、FFmpeg 和音乐生成的示例，请参阅[库使用指南](../../LIBRARY.md)。

## 探索比赛

| 巴塞罗那 5–0 皇家马德里 · 第四个进球 | 视频跟踪 · 另一场德甲比赛的片段 |
| --- | --- |
| ![金色线条表示梅西给比利亚的最后一传](../../examples/goal-4.png) | ![球员在球场上的估计脚部位置和短时运动轨迹](../../examples/pitch.png) |
| [1–0](../../examples/goal-1.png) · [2–0](../../examples/goal-2.png) · [3–0](../../examples/goal-3.png) · [4–0](../../examples/goal-4.png) · [5–0](../../examples/goal-5.png) | [观测记录](../../examples/tracks.json) · [标定点](../../sample.json) |

[架构与技术栈](../../ARCHITECTUUR.md) · [足球分析技能](../../SKILL.md) · [视频跟踪](../../trace.kao) · [比赛分析](../../barca.kao)

### 从球场位置图开始

在仓库根目录运行以下命令。生成球场位置图和战术板时，除 Python 标准库外只需要安装 Pillow。测试环境为 Linux、Python 3.12 和 DejaVu Sans Bold 字体。在 Debian 和 Ubuntu 上，可通过 `fonts-dejavu-core` 软件包安装该字体。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

打开 `pitch.png`。示例共 75 帧，若想查看其他帧，可以试试 `FRAME=39 python generated/map.py`。

### 巴萨战术板

获取数据前，请阅读 [StatsBomb 使用条款](https://github.com/hudl/open-data/blob/master/LICENSE.pdf)。下载程序会校验四个文件的 SHA-256 摘要，任何一项不匹配都会停止下载。

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

用浏览器打开本地文件 `Barca.html`，选择 2010 年西班牙国家德比或 2011 年欧冠决赛。拖动滑块查看球的传递过程，再在射门时刻点选球员。这里的坐标来自比赛事件记录。视频跟踪系统独立运行。

### 跟踪自己的视频片段

安装支持 libx264 的 FFmpeg，以及适合你硬件的 [PyTorch 和 torchvision](https://pytorch.org/get-started/locally/)。CPU 测试使用了 torch 2.15.0 和 torchvision 0.29.2。请使用恒定帧率的视频。首次运行时可能会下载 YOLO11n YOLO 检测器权重。如需跳过下载，请把 `MODEL` 设为可信的本地权重文件路径。

```sh
python -m pip install -r requirements.txt
CLIP=/path/to/attack.mp4 FRAMES=150 python generated/trace.py
```

再次运行前，请先备份之前的结果。脚本会在工作目录中生成无声视频 `review.mp4` 和 `tracks.json`。每个 ID 只在同一个镜头内有效，裁判也可能获得 ID。检测到的足球位置仍需核实。球员所属球队、姓名、控球权以及视频与比赛计时的同步关系都需要另行确认。

为 `generated/trace.py` 添加 `--enrich` 参数，可补偿镜头移动、提取球衣颜色特征、初步划分球衣组别并估计遮挡程度。[反馈模块](../../src/remontada/feedback.kao)可根据 **Same** 和 **Different** 标签调整审核顺序，优先显示不确定的配对。筛选结果保持不变。

如需**将位置投影到球场上**，每个标定帧至少需要四对对应点。让标定点分散在球场各处，避免共线。将图像缩放至 960 像素宽后，把每个标定点的像素坐标与球场坐标配对。球场尺寸为 105 × 68 米，坐标原点在左上角，单位为米。随附的 `sample.json` 仅适用于 Roboflow 示例片段。在 `CUTS` 中列出每次切换镜头后首帧的编号，帧号从零开始。每次切换镜头后都要重新标定，并检查投影是否漂移、ID 是否发生切换。

```sh
CLIP=/path/to/attack.mp4 PITCH=pitch.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### 使用 Kaoly 开发

`generated/` 中的文件由 Kaoly 1.2.0 编译生成。请编辑项目根目录中对应的 `.kao` 源文件。如果你可以使用编译器，请保留相同的环境变量，执行 `kaoly run <name>.kao`。编译器只会创建新文件，因此请将编译结果写入尚不存在的文件。

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## 验证与致谢

- [检查脚本](../../check.kao)会验证五张进球示意图、九个进球、球场投影和已有观测记录。运行 Python 时请勿开启优化，以免断言失效。
- [Roboflow Sports 示例](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh)使用 `2e57b9_0.mp4` 的前 75 帧，帧率为每秒 25 帧。设置 `PITCH=sample.json FRAMES=75` 后，跟踪系统共记录了 1,339 条可见人员观测。同一个人可以在多帧中重复出现。跟踪准确率需要单独评估。
- 比赛 69299 和 18236 的数据由 [StatsBomb Open Data](https://github.com/hudl/open-data) 提供。分析结果仅限非商业用途。请保留[标志](https://github.com/hudl/open-data/tree/master/img)，遵守数据使用条款。下载的 JSON 文件和嵌入比赛数据的 HTML 战术板仅供本地使用。
- 本仓库不包含比赛视频、YOLO 检测器权重或 Kaoly 编译器。复用前请核对 [Ultralytics 许可协议](https://www.ultralytics.com/license)和视频使用权。

<img src="../../assets/statsbomb.png" width="210" alt="StatsBomb">
