"""在 Ubuntu WSL 调用已登录的 bambuprint。status、check 只读，只有 send 会下发。"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

CLI = Path.home() / ".local/bin/bambuprint"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "bambuprint/config.json"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def query(*args):
    p = subprocess.run([CLI, *args, "--json"], capture_output=True, text=True, timeout=100)
    if p.returncode:
        if "not signed in" in p.stderr:
            raise ValueError("会话失效，请用 bambuprint login 登录")
        raise ValueError(f"{args[0]} 未取得有效状态，先检查网络、会话和设备")
    return json.loads(p.stdout)


def live():
    serial = json.loads(CONFIG.read_text()).get("default_printer")
    require(serial, "请先设置默认打印机")
    devices = query("printers")["devices"]
    device = next((d for d in devices if d["dev_id"] == serial), None)
    require(device and device.get("dev_product_name") in ("Bambu Lab P2S", "P2S"),
            "默认设备没有匹配到 P2S，请核对绑定列表")
    require(device.get("dev_online", device.get("online")) is True, "P2S 未确认在线")
    r = query("status", serial)
    slots = {}
    for unit in r.get("ams", {}).get("ams", []):
        u = int(unit["id"])
        for t in unit.get("tray", []):
            slot = u if u >= 128 else 4 * u + int(t["id"])
            if t.get("tray_type"):
                slots[slot] = {k: t.get(k) for k in
                               ("tray_type", "tray_info_idx", "tray_color", "remain")}
    public = {k: r[k] for k in ("gcode_state", "subtask_name", "layer_num", "total_layer_num",
              "mc_percent", "mc_remaining_time", "nozzle_diameter", "nozzle_type",
              "nozzle_temper", "bed_temper", "print_error") if k in r}
    public["ams"] = slots
    public["tray_now"] = r.get("ams", {}).get("tray_now")
    return serial, public


def inspect_slice(path, expected_bed=None):
    with ZipFile(path) as z:
        g = "Metadata/plate_1.gcode"
        require([n for n in z.namelist() if n.endswith(".gcode")] == [g], "需要单盘、已切片的 3MF")
        plate, = ET.fromstring(z.read("Metadata/slice_info.config")).findall("plate")
        meta = {m.get("key"): m.get("value") for m in plate.findall("metadata")}
        require(meta.get("index") == "1" and meta.get("outside") == "false", "盘号或越界状态异常")
        f, = plate.findall("filament")
        cfg = json.loads(z.read("Metadata/project_settings.config"))
        bed = json.loads(z.read("Metadata/plate_1.json"))["bed_type"]
        # 与 fork 的 threemf::PLATES 保持相同命名。
        codes = {"Textured PEI Plate": "textured_plate", "Cool Plate": "cool_plate",
                 "Engineering Plate": "eng_plate", "High Temp Plate": "hot_plate",
                 "Supertack Plate": "supertack_plate"}
        require(bed and codes.get(cfg["curr_bed_type"]) == bed, "盘与工程的热床类型不同或不受支持")
        require(expected_bed is None or expected_bed == cfg["curr_bed_type"], "与指定热床类型不符")
        require(cfg["printer_model"] == "Bambu Lab P2S", "项目机型不符")
        require(f.get("id") == "1" and f.get("tray_info_idx"), "需要单一可识别的耗材")
        info = dict(filament_ids=f.get("tray_info_idx"), filament_colour=f.get("color"),
                    filament_type=f.get("type"), nozzle_volume_type=f.get("volume_type"))
        for key, val in info.items():
            require(val and cfg[key] == [val], f"切片与工程不一致，检查 {key}")
        require(float(f.get("nozzle_diameter")) == float(cfg["nozzle_diameter"][0]), "喷嘴直径不一致")
        digest = hashlib.md5()
        header = {}
        with z.open(g) as lines:
            for line in lines:
                digest.update(line)
                if line.startswith(b"; CONFIG_BLOCK_END"):
                    break
                if line.startswith(b"; ") and b" = " in line:
                    k, v = line[2:].decode("utf-8", "replace").rstrip("\r\n").split(" = ", 1)
                    header[k] = v.strip('"')
            for block in iter(lambda: lines.read(1024 * 1024), b""):
                digest.update(block)
        require(digest.hexdigest() == z.read(g + ".md5").decode().strip().lower(), "G-code 校验和不匹配")
        info.update(printer_model=cfg["printer_model"], nozzle_diameter=cfg["nozzle_diameter"][0],
                    curr_bed_type=cfg["curr_bed_type"])
        for key, val in info.items():
            require(header.get(key) == val, f"G-code 与工程不一致，检查 {key}")
        return dict(**info, bed=bed, grams=meta.get("weight"), support=meta.get("support_used"))


def match(job, state, slot):
    require(float(job["nozzle_diameter"]) == float(state["nozzle_diameter"]), "实际喷嘴直径不符")
    head = state.get("nozzle_type", "")
    flow = {"HH": "High Flow", "HS": "Standard"}.get(head[:2])
    require(flow and flow == job["nozzle_volume_type"], "喷嘴流量类型未识别或不匹配")
    rgb = job["filament_colour"].lstrip("#").upper()
    require(re.fullmatch("[0-9A-F]{6}", rgb), "需要明确的 RGB 颜色")
    candidates = [n for n, t in state["ams"].items()
                  if (slot is None or slot == n)
                  and t["tray_info_idx"] == job["filament_ids"]
                  and t["tray_type"] == job["filament_type"]
                  and (t["tray_color"] or "").upper() in (rgb, rgb + "FF")]
    require(candidates, "料槽的耗材编号、种类或颜色不符。核对料槽和原始切片")
    require(len(candidates) == 1, f"有多个匹配料槽 {candidates}，请指定 --slot")
    return candidates[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("status", help="读取默认 P2S 与 AMS")
    for name in ("check", "send"):
        q = sub.add_parser(name, help="预检并试运行" if name == "check" else "预检后实际发送一次")
        q.add_argument("file", type=Path)
        q.add_argument("--bed", required=True, help="本次核对的热床名称，如 Textured PEI Plate")
        q.add_argument("--slot", type=int, help="bambuprint 从 0 开始的槽号")
        q.add_argument("--name", help="任务名")
    args = p.parse_args()
    if args.action != "status":
        path = args.file.resolve(strict=True)
        job = inspect_slice(path, args.bed)
        print(json.dumps(job, ensure_ascii=False), flush=True)
    serial, state = live()
    print(json.dumps(state, ensure_ascii=False), flush=True)
    if args.action == "status":
        return
    n = match(job, state, args.slot)
    print(f"AMS slot {n} 匹配", flush=True)
    require(state.get("gcode_state") in ("IDLE", "FINISH"), "设备忙或状态不明，未提交")
    require(state.get("print_error") in (None, 0, "0"), "设备报告错误，未提交")
    cmd = [CLI, "print", str(path), "--printer", serial, "--ams", str(n)]
    if args.name:
        cmd.extend(["--name", args.name])
    if args.action == "check":
        cmd.append("--dry-run")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        if args.action == "send":
            raise ValueError("提交结果未确认。先查 status 和任务记录，禁止自动重发")
        raise ValueError("试运行失败，未发送。检查设备状态与 CLI")
    if args.action == "check":
        require(f"ams_mapping:  [{n}]" in result.stdout and "Dry run: nothing was sent." in result.stdout,
                "未确认试运行映射，请查 CLI 输出格式和状态")
        print(f"试运行通过，映射 [{n}]，没有发送")
    else:
        print("bambuprint 提交成功。用 status 核实任务和层号")


if __name__ == "__main__":
    os.environ.pop("BAMBUPRINT_DEBUG", None)
    try:
        main()
    except subprocess.TimeoutExpired:
        raise SystemExit("设备查询超时，未确认当前状态") from None
    except (ValueError, TypeError, KeyError, OSError, ET.ParseError, BadZipFile) as e:
        raise SystemExit(str(e)) from None
