# P2S 实时状态、AMS 映射和发送

## PowerShell 入口

`scripts/p2s.py` 在 Ubuntu WSL 运行，只用标准库。通过 `stofancy/bambuprint` 读取默认机型，输出时略去账号、序列号和访问码。一次会话中保留下面的路径变量。若技能安装目录改变，按当前技能目录定位。WSL 在沙箱内报 `Wsl/E_ACCESSDENIED` 时，从获准的主机上下文运行。

```powershell
$skill = Join-Path $env:USERPROFILE '.codex\skills\bambu-print'
$helper = (wsl.exe -d Ubuntu --exec wslpath -a -u "$skill\scripts\p2s.py").Trim()
wsl.exe -d Ubuntu --exec python3 -B $helper status
```

状态查询到这里结束。`gcode_state` 是任务状态，`subtask_name` 为任务名，`mc_percent` 是进度，`mc_remaining_time` 单位为分钟。直接报告 `layer_num / total_layer_num`，进度百分比与层数比例可以不同。`tray_now` 是当前送料槽，`ams` 是所有已识别的料槽。`remain` 是估计百分比，负值表示未知，不能换算成精确克数。

## 一次预检

以下命令的 `$file` 是实际已切片文件的 Windows 路径。检查一份文件使用同一条绝对路径，并固定简短唯一的任务名。预检后重新切片或改料要重新检查。`check` 会读当前状态，只有可用时才进一步让 CLI 运行 `--dry-run`。

```powershell
$bed = 'Textured PEI Plate'  # 以本次实际热床为准
$source = (Resolve-Path -LiteralPath $file).Path
$job = (wsl.exe -d Ubuntu --exec wslpath -a -u "$source").Trim()
$task = ([IO.Path]::GetFileNameWithoutExtension($source) -replace '\.gcode$','') + '-' + (Get-Date -Format 'MMdd-HHmmss')
wsl.exe -d Ubuntu --exec python3 -B $helper check $job --bed $bed --name $task
```

- 脚本针对单盘、单料、已切片的 P2S 文件。读取 `slice_info.config`、项目配置、G-code 标头、校验和与热床信息。核对设备上的喷嘴直径、流量族和料槽。当前已核对的组合为 `HH01`、0.4 mm、High Flow。其他喷嘴有疑问时对照实物和机型资料，未知型号不套用本例。社区的 [喷嘴代码处理](https://github.com/maziggy/bambuddy/blob/main/backend/app/services/bambu_mqtt.py) 供查证。
- `GFA00` 对应 Bambu PLA Basic，`GFA18` 对应 Bambu PLA Lite，二者均可报告为 `PLA`。切片颜色 `#FFFFFF` 对应 AMS `FFFFFFFF`。直接比较编号和颜色。相同编号的不同颜色也不能混用。用户指定当前机内耗材时先查现有槽位，以当前设备报告为准。
- `AMS A1` 在首台四槽单元上为 `--slot 0`，一般槽号为 `4 × 单元零基编号 + 料槽零基编号`。AMS HT 使用 128 起的单元号。匹配唯一时自动选定。多个完全相同的可用槽优先沿用用户指定或当前已在用的匹配槽，按实际选择在两次命令中都加 `--slot N`。外置料卷和多色不走此单料脚本。
- `AMS slot N 匹配` 只说明映射匹配。看退出码和最后一行。`RUNNING`、`PAUSE`、`PREPARE` 或状态不明都会停止，不能称为试运行通过。`FINISH` 仍可能有成品留在床上。核实板材、余量和台面，余量未知不宣称足够。设备状态无法证实的项目按当次实物信息判断。

## 明确要求实打后

仅当上述检查通过、用户授权仍适用于同一个文件和任务时，单独运行一次以下命令。根据预检结果显式写入 `$slot`。不要把发送命令与前面的示例批量执行。

```powershell
wsl.exe -d Ubuntu --exec python3 -B $helper send $job --slot $slot --bed $bed --name $task
```

`send` 在发送前重读设备和切片，调用 fork 的 `print ... --ams N --name ...`。保留自动调平，默认不开额外动态流量校准、振动校准和延时摄影。用户指定这些选项时先核对 fork 的 `print --help` 与设备支持。切片阶段和设备阶段的参数各自生效。

随后用 `status` 只读复查，比较原任务和本次唯一任务名。准备时报告准备中。确认同名任务 `RUNNING` 且层号 ≥1 才称开始成形。`FINISH` 是设备报告结束，外观、配合及是否取件仍需实际观察。若短时间仍是旧任务，只轮询状态，检查云端任务记录。没有新证据时报告未确认，不能据此补发。出现设备错误时保留错误码和任务阶段。

## 多料、多盘与现有工程

先用 [本地切片](slice.md) 核对每盘真实路径与用料。以下源码链接对应 `d0b0df4`。使用 [fork 的 print 参数](https://github.com/stofancy/bambuprint/blob/fix/ams-filament-id-tiebreak/src/main.rs#L162-L211) 明确 `--plate N`。按目标盘实际使用的 1 起始耗材 ID 完整列出 `--ams 1:0,3:2` 一类映射。核实每一项及所有未用项。外置料用 `--no-ams` 并单独核实实物。先试运行，核对 `ams_mapping` 和 `ams_mapping2`，按同样的授权、状态和防重复规则决定能否下发。

此版本仅对同材质且颜色距离相等的候选优先匹配耗材编号。[显式选槽路径](https://github.com/stofancy/bambuprint/blob/fix/ams-filament-id-tiebreak/src/main.rs#L663-L713) 在实时查询失败时可能继续。所以不要把传入 `--ams` 当作已经验证状态和材料。
