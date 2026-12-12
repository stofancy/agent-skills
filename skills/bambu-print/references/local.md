# 本机安装与会话

- 切片只需 Windows 版 Bambu Studio。查询设备、预检和发送任务另需 Ubuntu WSL、Linux 网络插件及已登录的 CLI。
- `scripts/p2s.py` 调用 `~/.local/bin/bambuprint`。使用 [stofancy/bambuprint 的 d0b0df4 版本](https://github.com/stofancy/bambuprint/tree/fix/ams-filament-id-tiebreak)，其中包含 AMS 耗材编号匹配修复。源码来自 [ui-hater/bambuprint](https://github.com/ui-hater/bambuprint)。按项目说明安装，在设备操作前核对版本与输出格式。
- `plugin status` 检查插件，`status` 检查账号会话、设备和云端状态。
- CLI 配置在 `~/.config/bambuprint/config.json`。官方插件在 `~/.local/share/bambuprint/plugins`，独立登录会话在 `~/.local/share/bambuprint/agent`。不要读取、复制或输出凭据，不开启 `BAMBUPRINT_DEBUG`。原始设备列表与报告可能有隐私字段，只取所需项。

在 Ubuntu 中直接运行下列只读检查。PowerShell 可用 `wsl.exe -d Ubuntu --exec /bin/bash -c '"$HOME/.local/bin/bambuprint" plugin status'`。

```bash
~/.local/bin/bambuprint --version
~/.local/bin/bambuprint plugin status
```

首次使用或会话过期时，按账号地区登录。中国区示例为 `~/.local/bin/bambuprint login --region china`。在 Windows Chrome 登录拓竹官网，等待返回 `localhost:13618`。登录信息只在官网输入。若端口被占，先确认占用者，不关闭用户窗口或停服务。仅在插件缺失或明确不匹配时才执行 `plugin install`，以 `plugin status` 的 ABI 兼容性为准。登录后查 `printers`，本地指定准确序列号 `config set default-printer <serial>`，再从技能的 `status` 核对机型。不要凭前缀选择相似名称的多台设备。

仅在用户要求升级或修复时比较二进制与源码版本。在独立构建目录使用支持 Rust 2024 的工具链、g++ 和锁定依赖，运行 `cargo test --locked`、`cargo fmt --check`、`cargo clippy --locked --all-targets -- -D warnings`、`cargo build --release --locked`。先用新版本检查插件兼容与状态，再保留可回退版本并安装二进制。不要用升级代替重登。
