# 在 Windows 与 macOS 上生成和验证

## 找到可用工具

从本技能所在目录定位 `scripts`。模型和日志写入任务自己的目录，路径带空格时单独引用。先查 PATH，再核对常用安装目录和实际版本。以下命令用 `blender` 指代已确认的可执行文件。PowerShell 调用带引号的路径用 `& $blender`，macOS 用 `"$blender"`。

- Windows 用 `Get-Command blender,openscad -ErrorAction SilentlyContinue`。另查 Program Files、卸载项的 InstallLocation 或 DisplayIcon。Steam 版根据 Steam 目录下的 `config/libraryfolders.vdf` 查各库的 `steamapps/common/Blender/blender.exe`，以实际 `--version` 为准。OpenSCAD 优先用 `openscad.com`。
- macOS 只面向 Apple Silicon，使用 arm64 原生或包含 arm64 的通用构建。用 `command -v`、`/Applications` 和 `~/Applications` 查找，应用包内可执行文件在 `Contents/MacOS`。例如 `/Applications/Blender.app/Contents/MacOS/Blender`。用 `file "$blender"` 核对架构。[Blender 5.x 要求 macOS 13 或更高版本](https://www.blender.org/download/requirements/)。可选工具和 Python 扩展也要检查实际架构。
- 缺少首选工具时，用已安装且能满足交付格式的工具。下面的 Blender 脚本以 Blender 5.x 为基准，只用其自带 Python 和模块。无需另外安装 Python 包。

## 后台建模

用 [Blender 命令行](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html) 执行自己编写或检查过的脚本。固定使用独立后台进程。把自定义参数放在 `--` 后，退出码非零时先读异常。

```text
blender --background --factory-startup --python-exit-code 1 --python build.py -- part.stl
```

新建毫米场景的最小可运行示例。保持 1 个坐标单位对应 1 mm，STL 写原坐标。导入既有模型时先核对其实际单位，不要直接套用场景比例。

```python
import bpy, sys
from pathlib import Path

bpy.ops.wm.read_factory_settings(use_empty=True)
units = bpy.context.scene.unit_settings
units.system, units.scale_length, units.length_unit = "METRIC", 0.001, "MILLIMETERS"
x, y, z = 32, 18, 4
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, z / 2))
part = bpy.context.object
part.dimensions = (x, y, z)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
bpy.ops.wm.stl_export(filepath=str(out), export_selected_objects=True,
                      use_scene_unit=False, global_scale=1, apply_modifiers=True)
```

布尔工具要穿过切割面，避免仅相切。合并实体用布尔并集，`join` 只把对象放进同一网格。导出只选成品，排除辅助物体。留好可再生成的源文件或带必要资源的 .blend。

Blender 文字转网格后，封口和侧壁可能有坐标重合的独立顶点。在字形自身的网格上小容差焊接后先检查闭合，再做布尔。若文字加粗后内角开裂，检查 `font.offset` 产生的轮廓自交，可改为放大字号或换字重。不要用大范围自动补洞封掉文字内孔。

## 处理打印用 SVG

SVG 用 `width="30mm" height="20mm" viewBox="0 0 30 20"` 等明确尺寸。脚本处理简化后的实心闭合 path，内孔放入同一复合路径并反向绕行。先将文字、描边、基本形状、布尔运算和变换展开。去掉样式、蒙版、位图、引用及隐藏对象，检查曲线无自交、无搭接。多个路径合并后按嵌套关系形成孔。SVG 的 Y 方向与建模坐标不同，检查字向。只给视图投影线稿不能保证可拉伸。

```text
blender -b --factory-startup --python-exit-code 1 -P scripts/svg_to_stl.py -- plate.svg plate.stl --width 30 --thickness 2.4
blender -b --factory-startup --python-exit-code 1 -P scripts/check_stl.py -- plate.stl --size 30 20 2.4 --shells 1 --on-bed --model plate.3mf --preview plate.png
```

`--width` 指可见轮廓宽度，忽略画布留白，Y 等比缩放。核对拉伸后孔径、孔位与整体尺寸。此流程适合等厚件，做浮雕时用拉伸体与底板布尔合并或相减。参考 [Blender SVG 导入限制](https://docs.blender.org/manual/en/latest/files/import_export/svg_curve.html)。

## 检查 STL 与生成 3MF

任意工具导出的毫米 STL 均可单独运行上面的第二条命令。所有选项都可省略。对照目标给 `--size X Y Z`，默认允许各轴网格误差 0.05 mm，`--tolerance` 仅控制数值检查。单个无密闭内腔的实体一般用 `--shells 1`。封闭内腔也独立计数。需要落床的单件加 `--on-bed`，共享坐标的上层分色件单独检查时省去此项。

- 脚本比较原文件和导入后三角面数，检查非流形边与点、退化面、绕序、整体有向体积和不共享顶点的疑似相交面。有错误会停止。多壳需再核对内外和各壳方向。相交筛查可能漏掉共面重叠和共享顶点的穿插。
- `base_mm2` 是最低平面的近似接触面积。`steep_underside_mm2` 是除底面外、相对竖直超过约 45° 的朝下表面积。它包含可桥接区域。结合下方空腔、边界锚点与承力截面判断。脚本不测局部壁厚或真实承载。
- `--model` 从已检查的网格输出单对象、毫米制 [3MF](https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md)，仅含几何。回读 ZIP 内 3D/3dmodel.model，核对 unit、build 引用、顶点范围、面索引与数量。多对象文件还需应用各级变换后复核。可选 `--preview` 需要 Workbench 图形环境。不可用时单独运行无预览的检查，再用可用渲染器查看。

## 其他免费工具

- [OpenSCAD](https://openscad.org/about.html) 适合参数化规则件、阵列和二维轮廓拉伸。用 `openscad --hardwarnings --export-format binstl -o part.stl part.scad`。二维顶层几何可用 `openscad -o profile.svg profile.scad`。核对 [平台构建](https://openscad.org/downloads.html) 和本机 `--help`。Mac 选明确支持 Apple Silicon 的构建。若只有旧版或需要额外安装，优先用现有 Blender。
- [CadQuery](https://cadquery.readthedocs.io/en/latest/installation.html) 适合倒圆、孔阵列、精确装配和 STEP。系统 Python 或独立虚拟环境中验证 `import cadquery`，保留 .py 参数源。用 `cq.exporters.export(part, "part.step")` 和 `cq.exporters.export(part, "part.stl", tolerance=0.02, angularTolerance=0.1)`。[支持的交换格式](https://cadquery.readthedocs.io/en/latest/importexport.html) 中的 SVG 常是投影视图，使用前需整理成可填充轮廓。
