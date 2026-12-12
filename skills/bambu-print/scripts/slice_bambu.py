"""用 Bambu Studio 和 BBL 系统预设切单色单件。仅在新目录生成单盘文件。"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile


def read_profile(folder, name):
    """按父级、引用模板、当前预设的顺序读取，保留完整起止代码。"""
    data = json.loads((folder / (name + ".json")).read_text(encoding="utf-8-sig"))
    parent = data.pop("inherits", None)
    full = read_profile(folder, parent) if parent else {}
    for template in data.pop("include", []):
        full.update(read_profile(folder, template))
    full.update(data)
    return full


def main(args):
    exe = args.exe.resolve()
    source = args.model.resolve()
    if not exe.is_file() or not source.is_file() or source.suffix.lower() not in {".stl", ".3mf"}:
        raise ValueError("请指定 Bambu Studio 可执行文件和本地 STL 或纯几何 3MF")
    if source.suffix.lower() == ".3mf":
        with ZipFile(source) as package:
            if any(n.lower().endswith((".gcode", "project_settings.config", "model_settings.config"))
                   for n in package.namelist()):
                raise ValueError("检测到切片或工程设置，请保留原文件并按工程流程处理")
    color = args.color.upper()
    if not re.fullmatch("#[0-9A-F]{6}", color):
        raise ValueError("颜色用 #RRGGBB")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    target = out / (source.stem + ".gcode.3mf")
    names = {"machine": args.machine, "process": args.process, "filament": args.filament}
    for kind, name in names.items():
        profile = read_profile(args.bbl / kind, name)
        if profile.get("compatible_printers") and args.machine not in profile["compatible_printers"]:
            raise ValueError(f"{name} 与 {args.machine} 不匹配")
        if kind == "machine":
            profile["default_nozzle_volume_type"] = [args.volume]
        if kind == "filament":
            fid = profile["filament_id"]
            profile["filament_colour"] = [color]
        if kind == "process":
            profile["enable_support"] = "1" if args.support else "0"
        if kind == "machine" and not (profile.get("machine_start_gcode") and profile.get("machine_end_gcode")):
            raise ValueError("缺少完整起止模板，请使用匹配的系统配置目录")
        (out / f"{kind}.json").write_text(json.dumps(profile, ensure_ascii=False), encoding="utf-8")
    cmd = [str(exe), "--datadir", str(out / "data"), "--load-settings",
           f"{out / 'machine.json'};{out / 'process.json'}", "--load-filaments", str(out / "filament.json"),
           "--nozzle-volume-type", args.volume, "--filament-colour", color,
           "--curr-bed-type", args.bed, "--arrange", "1", "--orient", "0",
           "--slice", "0", "--export-3mf", target.name, "--outputdir", str(out), str(source)]
    with (out / "slice.log").open("wb") as log:
        run = subprocess.run(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT)
    result = out / "result.json"
    report = json.loads(result.read_text(encoding="utf-8-sig")) if result.exists() else {}
    if run.returncode or report.get("return_code") != 0 or not target.is_file():
        raise RuntimeError(f"切片失败 {run.returncode}，{report.get('error_string', '')}，请查 {out}")
    expected = dict(printer_settings_id=args.machine, print_settings_id=args.process,
                    filament_settings_id=args.filament, curr_bed_type=args.bed,
                    enable_support=str(int(args.support)), nozzle_volume_type=args.volume,
                    filament_ids=fid, filament_colour=color)
    with ZipFile(target) as archive:
        plates = [n for n in archive.namelist() if re.fullmatch(r"Metadata/plate_\d+\.gcode", n)]
        if len(plates) != 1:
            raise ValueError(f"预期单盘 G-code，实际为 {plates}")
        settings = {}
        layers = 0
        with_paths = set()
        model_feature = False
        with archive.open(plates[0]) as lines:
            for line in lines:
                if line.startswith(b"; ") and b" = " in line and not layers:
                    key, _, value = line[2:].decode("utf-8", "replace").rstrip().partition(" = ")
                    if key in expected:
                        settings[key] = value.strip('"')
                if line.startswith(b"; CHANGE_LAYER"):
                    layers += 1
                    model_feature = False
                elif line.startswith(b"; FEATURE:"):
                    model_feature = line.startswith((b"; FEATURE: Outer wall", b"; FEATURE: Inner wall",
                                                     b"; FEATURE: Top surface", b"; FEATURE: Bottom surface"))
                elif layers and model_feature and line.startswith((b"G1 ", b"G2 ", b"G3 ")):
                    if (b" X" in line or b" Y" in line) and re.search(rb" E[0.]*[1-9]", line):
                        with_paths.add(layers)
    if settings != expected:
        raise ValueError(f"切片参数与指定值不同，请查 G-code 配置段 {settings} / {expected}")
    if not layers or not with_paths:
        raise ValueError("未识别到层标记或模型挤出路径，请核对切片器版本及实际路径")
    plate, = report["sliced_plates"]
    print(json.dumps(dict(**names, filament_id=fid, color=color, volume=args.volume, bed=args.bed,
                          support=args.support, layer_height=report.get("layer_height"),
                          file=str(target), seconds=round(plate["total_predication"]),
                          grams=round(sum(f["total_used_g"] for f in plate["filaments"]), 2),
                          objects=plate.get("objects"), features=sorted(plate.get("feature_type_times", {})),
                          plate=plates[0], layers=layers, layers_with_wall_or_surface=len(with_paths),
                          warnings=[p["warning_message"] for p in report.get("sliced_plates", [])
                                    if p.get("warning_message")], directory=str(out)), ensure_ascii=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path, help="新建的临时目录，不能与前次切片混用")
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--bbl", type=Path, required=True, help="同一版本资源中的 profiles/BBL 目录")
    for key in ("machine", "process", "filament", "bed", "volume", "color"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--support", action="store_true")
    main(parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]))
