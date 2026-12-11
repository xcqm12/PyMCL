"""应用自更新：检测新版本（官方分发站 manifest 优先，GitHub Releases 兜底）、
下载 SHA-256 校验、单文件 exe 改名热替换并重启。

单文件 exe 运行中被锁定无法直接覆盖，但允许改名——更新时把当前 exe 改成
.bak 备份、把下载好的新 exe 顶上原名再拉起，实现无感重启。
"""
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

from . import __version__, net

APP_REPO = "xcqm12/PyMCL"
SITE_MANIFEST = "https://pymcl.org.cn/update/latest.json"
GITHUB_LATEST = f"https://api.github.com/repos/{APP_REPO}/releases/latest"
# 更新包临时文件名（下载到启动器目录，校验通过后顶名替换）
UPDATE_TMP_NAME = "PyMCL-update.exe"


class UpdateError(Exception):
    pass


def current_version() -> str:
    return __version__


def parse_ver(v: str) -> tuple:
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("vV").split("."))
    except Exception:
        return (0,)


def is_newer(remote: str, local: str) -> bool:
    return parse_ver(remote) > parse_ver(local)


def fetch_manifest() -> dict:
    """获取最新版本信息：{version, url, size, sha256, date, notes, notes_url, source}。"""
    # 1) 官方分发站静态 manifest（国内直连最快）
    try:
        m = net.get_json(SITE_MANIFEST, timeout=10, mirror=False)
        if m.get("version") and m.get("url"):
            return {"version": str(m["version"]), "url": str(m["url"]),
                    "size": int(m["size"]) if m.get("size") else None,
                    "sha256": (m.get("sha256") or "").strip(),
                    "date": str(m.get("date", "")), "notes": str(m.get("notes", "")),
                    "notes_url": str(m.get("notes_url", "")),
                    "source": "pymcl.org.cn"}
    except Exception:
        pass
    # 2) GitHub Releases 兜底（国内网络可能失败）
    try:
        r = net.session.get(GITHUB_LATEST, timeout=15)
        if r.status_code != 200:
            raise UpdateError(f"GitHub API HTTP {r.status_code}")
        d = r.json()
        ver = str(d.get("tag_name", "")).lstrip("vV")
        asset = next((a for a in d.get("assets", [])
                      if str(a.get("name", "")).endswith(".exe")), None)
        if not ver or not asset:
            raise UpdateError("Release 里没有 exe 资产")
        digest = asset.get("digest") or d.get("digest") or ""
        sha256 = digest.split(":", 1)[1] if str(digest).startswith("sha256:") else ""
        return {"version": ver, "url": asset["browser_download_url"],
                "size": asset.get("size"), "sha256": sha256,
                "date": str(d.get("published_at", ""))[:10], "notes": "",
                "notes_url": d.get("html_url", ""), "source": "GitHub"}
    except UpdateError:
        raise
    except Exception as e:
        raise UpdateError(f"无法获取更新信息（分发站与 GitHub 均不可达）：{e}")


def check(skip_version: str | None = None) -> dict | None:
    """有新版本返回 manifest（跳过用户明确忽略的版本），否则 None。"""
    m = fetch_manifest()
    if is_newer(m["version"], current_version()):
        if skip_version and m["version"] == skip_version:
            return None
        return m
    return None


def download(m: dict, dest: Path, progress=None, cancelled=None) -> Path:
    """下载更新包并做大小 / SHA-256 校验。progress(chunk_bytes) 汇报增量。"""
    size = m.get("size")
    try:
        got = net.download_stream(m["url"], dest, size=size, progress=progress,
                                  cancelled=cancelled)
    except net.NetError as e:
        raise UpdateError(f"下载失败：{e}")
    if size and got != size:
        raise UpdateError(f"下载大小不符（{got}/{size}）")
    sha = (m.get("sha256") or "").lower()
    if sha:
        h = hashlib.sha256()
        with open(dest, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        real = h.hexdigest()
        if real != sha:
            raise UpdateError(f"SHA-256 校验失败（{real[:12]}… ≠ {sha[:12]}…），已放弃更新")
    return dest


def current_exe() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    raise UpdateError("开发运行模式（python main.py）不支持自动替换，请使用打包版 exe")


def apply_update(new_file: Path) -> Path:
    """改名热替换：旧 exe -> .bak，新 exe 顶上原名并拉起；返回备份路径。"""
    exe = current_exe()
    if not new_file.is_file():
        raise UpdateError(f"更新包不存在：{new_file}")
    bak = exe.with_name(exe.name + ".bak")
    try:
        if bak.exists():
            bak.unlink()
    except OSError:
        # 旧备份删不掉（被占用）就换成带时间戳的名字保留
        bak = exe.with_name(f"{exe.name}.bak-{int(time.time())}")
    os.rename(exe, bak)
    try:
        os.rename(new_file, exe)
    except OSError:
        os.rename(bak, exe)  # 回滚，保证原程序还在
        raise
    subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
    return bak


def cleanup_old_files(directory: Path | None = None) -> list[Path]:
    """更新完成后自动"卸载"旧版：清理 .bak 备份与下载残留，返回删掉的文件。

    只按精确文件名匹配删除，绝不递归、不触碰任何用户数据
    （launcher.json / accounts.json / cache / runtime / assets / 游戏目录）。
    被占用（旧进程尚未完全退出）的文件跳过，留给下次启动再清。
    开发运行模式（非 frozen）且未显式指定目录时不做任何清理。
    """
    exe_name = "PyMCL.exe"
    if directory is None:
        try:
            exe = current_exe()
        except UpdateError:
            return []
        directory = exe.parent
        exe_name = exe.name
    d = Path(directory)
    removed: list[Path] = []
    candidates = list(d.glob(f"{exe_name}.bak*")) + [d / UPDATE_TMP_NAME]
    for f in candidates:
        try:
            if f.is_file():
                f.unlink()
                removed.append(f)
        except OSError:
            pass  # 被占用等，下次启动再清
    return removed
