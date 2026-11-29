"""游戏目录内容管理：模组、光影、材质包、存档、截图、蓝图、版本信息。

所有函数都以「游戏目录」为入口（由 GUI 侧按所选版本经 config.game_dir_for 得到，
含版本隔离的独立目录）。列表项统一返回 dict，供 Treeview 直接渲染。
"""
import gzip
import json
import re
import shutil
import struct
import time
import zipfile
from pathlib import Path

from . import config, versions

MOD_EXTS = (".jar", ".litemod", ".zip")
DISABLED_SUFFIX = ".disabled"
SCREENSHOT_EXTS = (".png", ".jpg", ".jpeg")
# 蓝图目录候选：Create(1.18+ blueprints / 旧版 schematics)、Litematica、原版结构方块
BLUEPRINT_DIRS = ("blueprints", "schematics", "litematics", "structures")


def game_dir_for(version_id: str | None) -> Path:
    return config.game_dir_for(version_id or "")


# ---------------- 通用 ----------------

def file_size(p: Path) -> int:
    try:
        if p.is_dir():
            total = 0
            for f in p.rglob("*"):
                if f.is_file():
                    total += f.stat().st_size
            return total
        return p.stat().st_size
    except OSError:
        return 0


def fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


def delete_path(p: Path) -> bool:
    if p.is_dir():
        shutil.rmtree(p, ignore_errors=True)
    else:
        p.unlink(missing_ok=True)
    return not p.exists()


def import_files(dst_dir: Path, paths: list[str]) -> list[str]:
    """把外部文件复制进目录；重名时自动追加 (n)。返回落盘后的文件名列表。"""
    dst_dir.mkdir(parents=True, exist_ok=True)
    out = []
    for raw in paths:
        src = Path(raw)
        if not src.is_file():
            continue
        name = src.name
        target = dst_dir / name
        stem, suffix = Path(name).stem, Path(name).suffix
        n = 2
        while target.exists():
            target = dst_dir / f"{stem} ({n}){suffix}"
            n += 1
        shutil.copy2(src, target)
        out.append(target.name)
    return out


def _list_entries(d: Path, exts: tuple | None = None, with_dirs: bool = False) -> list[dict]:
    out = []
    if not d.exists():
        return out
    for f in sorted(d.iterdir(), key=lambda x: x.name.lower()):
        if f.is_dir():
            if not with_dirs:
                continue
            out.append({"name": f.name, "path": str(f), "dir": True,
                        "size": file_size(f), "mtime": f.stat().st_mtime})
            continue
        if exts and not f.name.lower().endswith(exts):
            continue
        out.append({"name": f.name, "path": str(f), "dir": False,
                    "size": f.stat().st_size, "mtime": f.stat().st_mtime})
    return out


# ---------------- 模组 ----------------

def _mods_dir(game_dir: Path) -> Path:
    return game_dir / "mods"


def _toml_field(text: str, keys: tuple) -> str:
    """从 mods.toml 文本粗提取字段值（避免依赖 tomllib 兼容旧 Python）。"""
    for line in text.splitlines():
        for k in keys:
            m = re.match(rf'\s*{k}\s*=\s*["\'](.+?)["\']', line)
            if m:
                return m.group(1)
    return ""


def jar_meta(path: Path) -> dict:
    """读取模组 jar 内的元数据（Fabric/NeoForge/Forge/旧版 Forge）。"""
    out = {"id": "", "name": "", "version": "", "loader": ""}
    if not path.is_file():
        return out
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "fabric.mod.json" in names:
                data = json.loads(z.read("fabric.mod.json").decode("utf-8", "ignore"))
                mid = data.get("id", "")
                out.update({"id": mid, "name": data.get("name") or mid,
                            "version": str(data.get("version", "")),
                            "loader": "Fabric" if "quilt.mod.json" not in names else "Quilt"})
            elif "META-INF/neoforge.mods.toml" in names:
                text = z.read("META-INF/neoforge.mods.toml").decode("utf-8", "ignore")
                out.update({"id": _toml_field(text, ("modId",)),
                            "name": _toml_field(text, ("displayName", "modId")),
                            "version": _toml_field(text, ("version",)),
                            "loader": "NeoForge"})
            elif "META-INF/mods.toml" in names:
                text = z.read("META-INF/mods.toml").decode("utf-8", "ignore")
                out.update({"id": _toml_field(text, ("modId",)),
                            "name": _toml_field(text, ("displayName", "modId")),
                            "version": _toml_field(text, ("version",)),
                            "loader": "Forge"})
            elif "mcmod.info" in names:
                data = json.loads(z.read("mcmod.info").decode("utf-8", "ignore"))
                first = (data.get("modList") if isinstance(data, dict) else data) or [{}]
                m = first[0] if isinstance(first[0], dict) else {}
                out.update({"id": m.get("modid", ""), "name": m.get("name") or m.get("modid", ""),
                            "version": m.get("version", ""), "loader": "Forge"})
    except Exception:
        pass
    return out


def list_mods(game_dir: Path) -> list[dict]:
    """列出 mods/ 下所有模组文件（含已禁用的 *.disabled）。"""
    out = []
    for e in _list_entries(_mods_dir(game_dir)):  # 不过滤扩展名，disabled 在此还原
        name = e["name"]
        enabled = not name.lower().endswith(DISABLED_SUFFIX)
        base = name[: -len(DISABLED_SUFFIX)] if not enabled else name
        if not base.lower().endswith(MOD_EXTS):
            continue  # 非 mod 文件（如 README.txt、.disabled.disabled 脏文件）跳过
        meta = jar_meta(Path(e["path"])) if base.lower().endswith(".jar") else {}
        title = meta.get("name") or Path(base).stem
        loader = meta.get("loader") or ("LiteLoader" if base.lower().endswith(".litemod") else "")
        e.update({"enabled": enabled, "title": title, "modid": meta.get("id", ""),
                  "version": meta.get("version", ""), "loader": loader,
                  "mtime": e["mtime"]})
        out.append(e)
    out.sort(key=lambda x: (not x["enabled"], x["name"].lower()))
    return out


def set_mod_enabled(game_dir: Path, file_name: str, enabled: bool) -> str:
    """重命名 .jar <-> .jar.disabled 切换启用状态。返回改名后的文件名。"""
    p = _mods_dir(game_dir) / file_name
    if enabled:
        target = p.with_name(p.name[: -len(DISABLED_SUFFIX)])
    else:
        target = p.with_name(p.name + DISABLED_SUFFIX)
    if target.exists():
        raise FileExistsError(f"目标文件已存在：{target.name}")
    p.rename(target)
    return target.name


# ---------------- 光影 / 材质包 ----------------

def list_shaderpacks(game_dir: Path) -> list[dict]:
    """光影包：zip 文件或解压后的目录。"""
    return _list_entries(game_dir / "shaderpacks", exts=(".zip",), with_dirs=True)


def _pack_description(path: Path, is_dir: bool) -> str:
    mcmeta = path / "pack.mcmeta" if is_dir else None
    if not is_dir:
        try:
            with zipfile.ZipFile(path) as z:
                if "pack.mcmeta" in z.namelist():
                    data = json.loads(z.read("pack.mcmeta").decode("utf-8", "ignore"))
                    desc = data.get("pack", {}).get("description", "")
                    return str(desc) if not isinstance(desc, dict) else str(desc.get("text", ""))
        except Exception:
            return ""
        return ""
    try:
        if mcmeta and mcmeta.exists():
            data = json.loads(mcmeta.read_text("utf-8", "ignore"))
            desc = data.get("pack", {}).get("description", "")
            return str(desc) if not isinstance(desc, dict) else str(desc.get("text", ""))
    except Exception:
        pass
    return ""


def list_resourcepacks(game_dir: Path) -> list[dict]:
    """材质包：zip 文件或目录；附带 pack.mcmeta 描述。"""
    entries = _list_entries(game_dir / "resourcepacks", exts=(".zip",), with_dirs=True)
    for e in entries:
        e["desc"] = _pack_description(Path(e["path"]), e["dir"])
    return entries


def _options_path(game_dir: Path) -> Path:
    return game_dir / "options.txt"


def resourcepack_enabled(game_dir: Path, name: str) -> bool:
    """按 options.txt 的 resourcePacks 列表判断是否启用。"""
    p = _options_path(game_dir)
    if not p.exists():
        return False
    try:
        for line in p.read_text("utf-8", "ignore").splitlines():
            if line.startswith("resourcePacks:"):
                return f"file/{name}" in line
    except OSError:
        pass
    return False


def set_resourcepack_enabled(game_dir: Path, name: str, enabled: bool):
    """改写 options.txt 的 resourcePacks 行（首次写入时保留其余行）。"""
    p = _options_path(game_dir)
    lines = []
    if p.exists():
        lines = p.read_text("utf-8", "ignore").splitlines()
    cur, idx = None, -1
    for i, line in enumerate(lines):
        if line.startswith("resourcePacks:"):
            cur, idx = line[len("resourcePacks:"):], i
            break
    try:
        items = json.loads(cur) if cur else []
        if not isinstance(items, list):
            items = ["vanilla"]
    except Exception:
        items = ["vanilla"]
    if "vanilla" not in items:
        items.insert(0, "vanilla")
    key = f"file/{name}"
    if enabled and key not in items:
        items.append(key)
    elif not enabled and key in items:
        items = [i for i in items if i != key]
    new_line = "resourcePacks:" + json.dumps(items, separators=(",", ":"))
    if idx >= 0:
        lines[idx] = new_line
    else:
        lines.append(new_line)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", "utf-8")


# ---------------- 存档 ----------------

def _nbt_read(data: bytes) -> dict:
    """极简 NBT 解析（gzip），返回根 compound 的内容（未压缩时原样尝试）。"""
    try:
        data = gzip.decompress(data)
    except Exception:
        pass
    pos = 0

    def _name():
        nonlocal pos
        n = struct.unpack_from(">H", data, pos)[0]
        pos += 2
        s = data[pos:pos + n].decode("utf-8", "ignore")
        pos += n
        return s

    def _payload(t):
        nonlocal pos
        sizes = {1: 1, 2: 2, 3: 4, 4: 8, 5: 4, 6: 8}
        if t in sizes:
            fmt = {1: "b", 2: "h", 3: "i", 4: "q", 5: "f", 6: "d"}[t]
            v = struct.unpack_from(">" + fmt, data, pos)[0]
            pos += sizes[t]
            return v
        if t == 7:
            n = struct.unpack_from(">i", data, pos)[0]
            pos += 4
            v = data[pos:pos + n]
            pos += n
            return v
        if t == 8:
            n = struct.unpack_from(">H", data, pos)[0]
            pos += 2
            v = data[pos:pos + n].decode("utf-8", "ignore")
            pos += n
            return v
        if t == 9:
            t2 = data[pos]
            pos += 1
            n = struct.unpack_from(">i", data, pos)[0]
            pos += 4
            return [_payload(t2) for _ in range(min(n, 1 << 20))]
        if t == 10:
            out = {}
            while True:
                t2 = data[pos]
                pos += 1
                if t2 == 0:
                    break
                name = _name()  # 先读名字，再读值（Python 赋值先求值 RHS）
                out[name] = _payload(t2)
            return out
        if t == 11:
            n = struct.unpack_from(">i", data, pos)[0]
            pos += 4
            v = list(struct.unpack_from(f">{n}i", data, pos))
            pos += 4 * n
            return v
        if t == 12:
            n = struct.unpack_from(">i", data, pos)[0]
            pos += 4
            v = list(struct.unpack_from(f">{n}q", data, pos))
            pos += 8 * n
            return v
        raise ValueError(f"bad nbt tag {t}")

    t = data[0]
    pos = 1
    _name()  # 根名
    return _payload(t)


GAME_MODES = {0: "生存", 1: "创造", 2: "冒险", 3: "旁观"}


def list_saves(game_dir: Path) -> list[dict]:
    """存档列表：名字（level.dat 里的 LevelName 优先）、上次游玩时间、模式、大小。"""
    out = []
    saves = game_dir / "saves"
    if not saves.exists():
        return out
    for d in sorted(saves.iterdir(), key=lambda x: x.name.lower()):
        if not d.is_dir():
            continue
        level = d / "level.dat"
        if not level.exists():
            level = d / "level.dat_old"
        info = {"name": d.name, "path": str(d), "last_played": 0, "mode": "",
                "version": "", "size": file_size(d), "mtime": d.stat().st_mtime}
        if level.exists():
            try:
                root = _nbt_read(level.read_bytes())
                data = root.get("Data") or root
                info["name"] = str(data.get("LevelName") or d.name)
                info["last_played"] = int(data.get("LastPlayed") or 0)
                info["mode"] = GAME_MODES.get(int(data.get("GameType") or 0), "")
                info["version"] = str((data.get("version") or {}).get("Name", "") if
                                      isinstance(data.get("version"), dict) else "")
                if data.get("hardcore"):
                    info["mode"] = "极限"
            except Exception:
                pass
        out.append(info)
    out.sort(key=lambda x: -x["last_played"])
    return out


def backup_save(world_dir: Path, dst_dir: Path) -> Path:
    """把存档目录打成 zip（放 backups/ 或用户指定目录），返回 zip 路径。"""
    dst_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    target = dst_dir / f"{world_dir.name}_{stamp}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(world_dir.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(world_dir.parent))
    return target


# ---------------- 截图 ----------------

def list_screenshots(game_dir: Path) -> list[dict]:
    out = _list_entries(game_dir / "screenshots", exts=SCREENSHOT_EXTS)
    out.sort(key=lambda x: -x["mtime"])
    return out


# ---------------- 蓝图 ----------------

def list_blueprints(game_dir: Path) -> list[dict]:
    """汇总各蓝图目录（Create/Litematica/结构方块），标注来源目录。"""
    out = []
    for sub in BLUEPRINT_DIRS:
        d = game_dir / sub
        exts = (".nbt",) if sub == "structures" else (".zip", ".schem", ".litematic",
                                                      ".blueprint", ".schematic")
        for e in _list_entries(d, exts=exts, with_dirs=False):
            e["source"] = sub
            out.append(e)
    return out


# ---------------- 版本 / 加载器 ----------------

_LOADER_HINTS = (
    ("net.neoforged", "NeoForge"), ("neoforge", "NeoForge"),
    ("net.minecraftforge", "Forge"), ("forge", "Forge"),
    ("net.fabricmc:fabric-loader", "Fabric"), ("legacyfabric", "LegacyFabric"),
    ("org.quiltmc:quilt-loader", "Quilt"), ("quilt-loader", "Quilt"),
    ("optifine:OptiFine", "OptiFine"), ("OptiFine", "OptiFine"),
    ("liteloader", "LiteLoader"), ("cleanroom", "Cleanroom"),
    ("labymod", "LabyMod"), ("wthit", ""), ("fabric-carpet", ""),
)


def detect_loaders(vid: str) -> list[str]:
    """扫描版本继承链里全部库坐标，识别加载器（原版返回空）。"""
    marks = set()
    try:
        chain = versions.load_chain(vid)
    except Exception:
        return []
    for vj in chain:
        vid_low = (vj.get("id") or "").lower()
        for needle, label in _LOADER_HINTS:
            if not label:
                continue
            if needle.lower() in vid_low:
                marks.add(label)
        for lib in vj.get("libraries", []):
            name = (lib.get("name") or "").lower()
            for needle, label in _LOADER_HINTS:
                if label and needle.lower() in name:
                    marks.add(label)
    return sorted(marks)


def version_details() -> list[dict]:
    """已安装版本详情：id、类型、加载器、隔离状态、版本目录大小、上次修改时间。"""
    out = []
    for v in versions.installed_versions():
        vid = v["id"]
        d = versions.version_dir(vid)
        loaders = detect_loaders(vid)
        out.append({
            "id": vid,
            "type": v.get("type", ""),
            "inherits": v.get("inheritsFrom") or "",
            "loaders": " / ".join(loaders) if loaders else "原版",
            "isolated": v.get("custom_dir") or config.is_isolated(vid),
            "size": file_size(d),
            "mtime": d.stat().st_mtime,
        })
    # 加载器版本（有 inheritsFrom）排在前面，原版在后；各自按 id 升序
    out.sort(key=lambda x: (x["inherits"] == "", x["id"].lower()))
    return out


def delete_version(vid: str) -> None:
    """删除版本目录（隔离版本会连同其游戏目录一起删除，由 GUI 侧二次确认）。"""
    d = versions.version_dir(vid)
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    dirs = dict(config.get("game_dirs", {}))
    if vid in dirs and not (mc_root_dir() / "versions" / vid).exists():
        dirs.pop(vid, None)
        config.set("game_dirs", dirs)


def mc_root_dir() -> Path:
    return config.mc_root()
