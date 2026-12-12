# 在 Windows 后台切片与核对

## 区分输入

先看扩展名和包内文件。STL 和只含几何的 3MF 需要工艺。带 `Metadata/project_settings.config`、部件设置或自定义工艺的 3MF 是工程，保留朝向、部件、负体积、盘、耗材顺序和局部设置。`Metadata/plate_N.gcode` 才表示该盘已有路径。多个盘要逐一选。已生成切片若匹配用户要求就复用，机型、喷嘴流量、板材、材料或支撑改变时从源几何或工程重新生成。不能改文件名、标签或 AMS 映射来替代工艺变更。来源不明或含未审查的自定义机控代码，优先用可靠的几何和已知系统预设重新生成。

## 单色单件

先确认 `bambu-studio.exe` 的实际安装路径和版本，按本机路径设置下例的 `$studio` 和 `$bbl`。在配套系统目录或安装目录的 `resources\profiles\BBL` 查 `machine`、`process`、`filament` 下的准确文件名。Windows 上保持当前窗口不动，用 CLI 独立数据目录。核对实际喷嘴、流量类型、板材、目标耗材与颜色。只验证指定条件时可直接使用用户给的工艺，无需登录、联网或读设备。

下例仅适合 P2S 0.4 High Flow、纹理 PEI 板、白色 PLA Basic，保留输入朝向并自动排盘。`$model` 是本次源模型。默认关自动支撑，需支撑才加 `--support`。`$out` 每次要用全新目录。

```powershell
$skill = Join-Path $env:USERPROFILE '.codex\skills\bambu-print'
$studio = Join-Path $env:ProgramFiles 'Bambu Studio\bambu-studio.exe'
$bbl = Join-Path $env:APPDATA 'BambuStudio\system\BBL'
$out = Join-Path $PWD ('work\slice-' + [guid]::NewGuid().ToString('N'))
$opts = @('--exe', $studio, '--bbl', $bbl,
  '--machine', 'Bambu Lab P2S 0.4 nozzle', '--volume', 'High Flow',
  '--process', '0.20mm Standard @BBL P2S', '--bed', 'Textured PEI Plate',
  '--filament', 'Bambu PLA Basic @BBL P2S', '--color', '#FFFFFF')
$result = python "$skill\scripts\slice_bambu.py" $model $out @opts
if ($LASTEXITCODE -ne 0) { throw '切片失败，请检查日志和预设' }
$summary = $result | ConvertFrom-Json
$file = $summary.file
$summary
```

脚本为 Bambu Studio 02.09.02.62 的单件流程验证过。按父配置、模板、本级设置展开系统预设。指定 `--nozzle-volume-type` 和 `--filament-colour`，回读 G-code 核实。只更改机器 JSON 的默认流量可能仍然得到 Standard。输出含 `.gcode.3mf`、日志、实际生效预设、`result.json`。只要验证时保存在任务工作区，不自动交付 G-code。

## 保留工程设置

只在用户明确需要时处理工程。先查看该版本 [Bambu Studio CLI](https://github.com/bambulab/BambuStudio/wiki/Command-Line-Usage) 和实际帮助。在新目录对副本执行 `--datadir <隔离目录> --slice <盘号> --export-3mf <文件名> --outputdir <输出目录> <工程.3mf>`，按需选盘，避免覆盖输入。不套用单件脚本的自动排盘、支撑和单色预设。需要完整预设时先展开继承。若缺少材料或机型数据，先定位原工程信息，不能让默认预设悄悄替换。

## 验证深度

- **只估算**。核对返回码、`result.json`、选盘、警告、单位、时间和各耗材克数。区分模型时间和含准备的预计时间。自动修复、缺件、越界、悬空提示需逐项解释。
- **核对切片**。对照 `slice_info.config` 的盘号、`outside`、`support_used`、实际体积类型和 `tray_info_idx`，以及 `plate_N.json` 的床型和包围盒。核对内嵌 G-code 的机型、材料、层数和实际挤出。`enable_support` 是开关，`support_used` 才是实际用量判断依据之一。几何自带的断齿和膜会计入模型。`Bridge` 可能是实体内部跨填充，不能仅凭名称断言外部有桥。
- **用户要求验证特征时**。按 `; CHANGE_LAYER`、`; FEATURE:`、`; LINE_WIDTH:` 等定位首层、特征前后、顶层与变化处。查看真实路径或提取挤出线段，考虑绝对和相对坐标、挤出模式、归零、回抽与圆弧。不能仅用中心线距离代表净空，斜槽要沿法线扣除两侧半线宽。检查模型线条与实际辅助路径是否都在允许范围。多盘多色还核对换色、擦料塔与盘顺序。
- **逐处看失效**。查首层小岛、底孔和耳片是否分离，桥两端与起始线、斜顶和内腔、活动缝是否被填死、薄齿是否漏掉、膜的层数、文字负形与顶面封口。明确区分脚本的层计数与真正检查过的特征。发现几何问题说明位置和改法，只有用户要求修模时才修改源模型。
