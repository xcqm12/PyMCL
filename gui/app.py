"""主界面：侧边栏导航 + 主页/下载/资源市场/账户/设置。"""
import os
import queue
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

from mclauncher import (APP_NAME, __version__, auth, config, installers, javafind,
                        launch, market, net, updater, versions)
from gui import theme_bg
from mclauncher.downloads import DownloadManager
from . import theme
from .theme import C, FONT, FONT_S, FONT_XS, FONT_B, FONT_LOG, flat_button, label, make_entry, make_text, panel

NAV_ITEMS = [
    ("home", "主页", "⌂"),
    ("downloads", "下载", "↓"),
    ("manage", "管理", "▤"),
    ("market", "资源市场", "◧"),
    ("accounts", "账户", "☰"),
    ("settings", "设置", "⚙"),
]


def fmt_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


class UpdateDialog(tk.Toplevel):
    """发现新版本时的提示窗：立即更新 / 查看日志 / 跳过此版本 / 稍后。"""

    def __init__(self, app, info: dict):
        super().__init__(app)
        self.app = app
        self.info = info
        self.title("发现新版本")
        self.configure(bg=C["panel"])
        self.transient(app)
        self.resizable(False, False)

        label(self, f"发现新版本 v{info['version']}", font=FONT_B).pack(pady=(16, 4))
        size = f" · {fmt_size(info['size'])}" if info.get("size") else ""
        meta = f"{info.get('date', '')}{size} · 来源 {info.get('source', '')}"
        label(self, f"当前 v{updater.current_version()}   →   v{info['version']}（{meta}）",
              color=C["dim"]).pack(padx=24)
        if info.get("notes"):
            label(self, info["notes"], color=C["dim"], wraplength=420,
                  justify="left").pack(padx=24, pady=(8, 0))

        btns = tk.Frame(self, bg=C["panel"])
        btns.pack(pady=14)
        import sys
        frozen = getattr(sys, "frozen", False)
        if frozen:
            self.btn_update = flat_button(btns, "立即更新", command=self.do_update,
                                          bg=C["accent"], padx=16)
            self.btn_update.pack(side="left")
        else:
            label(btns, "开发运行模式仅检测更新", color=C["dim"], font=FONT_XS).pack(
                side="left", padx=8)
        flat_button(btns, "查看更新日志", command=self.open_notes, padx=12).pack(
            side="left", padx=8)
        flat_button(btns, "跳过此版本", command=self.skip, padx=12).pack(side="left")
        flat_button(btns, "稍后", command=self.destroy, padx=12).pack(side="left", padx=(8, 0))
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.grab_set()

    def open_notes(self):
        import webbrowser
        url = self.info.get("notes_url") or "https://pymcl.org.cn/changelog/"
        webbrowser.open(url)

    def skip(self):
        config.set("update_skip_version", self.info["version"])
        self.app.log(f"已跳过版本 v{self.info['version']}，可在设置里重新检查", "dim")
        self.destroy()

    def do_update(self):
        if self.app.busy:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候。", parent=self)
            return
        size = self.info.get("size")
        tip = f"（{fmt_size(size)}）" if size else ""
        if not messagebox.askyesno(
                "应用更新",
                f"将下载 v{self.info['version']}{tip}，校验通过后自动替换并重启启动器。\n"
                "配置与游戏数据不受影响。继续？", parent=self):
            return

        def task():
            self.app.busy = True
            self.app.ui(lambda: self.btn_update.config(state="disabled"))
            dest = config.LAUNCHER_DIR / updater.UPDATE_TMP_NAME
            try:
                total = self.info.get("size") or 0
                got = [0]
                def prog(n):
                    got[0] += n
                    self.app.progress(got[0] / total if total else None)
                    text = f"下载更新：{fmt_size(got[0])}"
                    if total:
                        text += f" / {fmt_size(total)}"
                    self.app.set_status(text)
                self.app.set_status(f"开始下载 v{self.info['version']}…")
                updater.download(self.info, dest, progress=prog)
                self.app.progress(None)
                self.app.log(f"v{self.info['version']} 更新包校验通过，正在重启…", "ok")
                self.app.set_status("应用更新中…")
                updater.apply_update(dest)
                # 新进程已拉起，关掉旧界面（mainloop 结束后自然退出）
                self.app.ui(self.app.destroy)
            except Exception as e:
                try:
                    dest.unlink(missing_ok=True)  # 清掉校验失败/中断的残包，不留垃圾
                except OSError:
                    pass
                self.app.log(f"更新失败: {e}", "err")
                self.app.set_status(f"更新失败: {e}", True)
                self.app.ui(lambda: messagebox.showerror("更新失败", str(e)[:400], parent=self))
            finally:
                self.app.busy = False
                self.app.progress(None)
                self.app.ui(lambda: self.btn_update.config(state="normal"))
        self.app.run_bg(task, "应用更新")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PyMCL - Minecraft 启动器")
        w, h = int(config.get("window_width", 1020)), int(config.get("window_height", 660))
        self.geometry(f"{w}x{h}")
        self.minsize(880, 560)
        self.configure(bg=C["bg"])
        theme.style_ttk(self)
        self._set_logo()

        self.ui_queue = queue.Queue()
        self.after(80, self._poll)
        self.dl = DownloadManager()
        self.busy = False
        self.pages = {}

        # ---- 侧边栏 ----
        self.nav = tk.Frame(self, bg=C["panel"], width=172)
        self.nav.pack(side="left", fill="y")
        self.nav.pack_propagate(False)
        self._build_nav()
        self.content = tk.Frame(self, bg=C["bg"])
        self.content.pack(side="left", fill="both", expand=True)

        # ---- 底部状态栏 ----
        self.status = tk.Frame(self, bg=C["panel"], height=36)
        self.status.pack(side="bottom", fill="x")
        self._build_status()

        from gui.pages_home import HomePage
        from gui.pages_downloads import DownloadsPage
        from gui.pages_manage import ManagePage
        from gui.pages_market import MarketPage
        from gui.pages_accounts import AccountsPage
        from gui.pages_settings import SettingsPage
        for key, cls in [("home", HomePage), ("downloads", DownloadsPage),
                         ("manage", ManagePage),
                         ("market", MarketPage), ("accounts", AccountsPage),
                         ("settings", SettingsPage)]:
            page = cls(self.content, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = page
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        self.show("home")
        self.refresh_versions()
        self.log("欢迎使用 PyMCL！首次使用请先到「下载」安装游戏版本。", "info")
        self.apply_theme()
        self.after(1500, self._cleanup_update_leftovers)
        self.after(6000, self._auto_update_check)

    # ---------- 主题 ----------

    def apply_theme(self):
        """樱花主题开关/换图后统一刷新（含后台确保图片就绪）。"""
        if theme_bg.enabled():
            def task():
                ok = theme_bg.ensure_source(force=False, on_status=self.set_status)
                if not ok:
                    self.set_status("主题背景下载失败（检查网络），已保持默认外观", True)
                    return
                self.ui(lambda: (self.pages["home"].refresh_theme(),
                                 self.pages["market"].refresh_theme()))
                self.ui(lambda: self.set_status("樱花主题已应用"))
            self.run_bg(task, "应用主题")
        else:
            self.pages["home"].refresh_theme()
            self.pages["market"].refresh_theme()

    # ---------- 基础设施 ----------

    def _set_logo(self):
        import sys
        self._logo_img = None
        try:
            candidates = [config.LAUNCHER_DIR / "assets" / "logo.png"]
            if getattr(sys, "frozen", False):
                candidates.insert(0, Path(sys._MEIPASS) / "assets" / "logo.png")
            for p in candidates:
                if p.exists():
                    img = tk.PhotoImage(file=str(p))
                    self.iconphoto(True, img)
                    self._logo_img = img.subsample(3, 3)
                    break
        except Exception:
            pass

    def _build_nav(self):
        head = tk.Frame(self.nav, bg=C["panel"])
        head.pack(fill="x", padx=16, pady=(18, 14))
        if getattr(self, "_logo_img", None):
            tk.Label(head, image=self._logo_img, bg=C["panel"]).pack()
        label(head, "PyMCL", font=("Microsoft YaHei UI", 14, "bold")).pack(pady=(8, 0))
        label(head, "Minecraft 启动器", color=C["dim"], font=FONT_XS).pack()

        self._nav_btns = {}
        for key, text, icon in NAV_ITEMS:
            item = tk.Frame(self.nav, bg=C["panel"], cursor="hand2")
            item.pack(fill="x", padx=10, pady=2)
            stripe = tk.Frame(item, bg=C["panel"], width=3, height=30)
            stripe.pack(side="left", fill="y", padx=(2, 0))
            inner = tk.Frame(item, bg=C["panel"])
            inner.pack(side="left", fill="x", expand=True)
            lbl = tk.Label(inner, text=f"{icon}  {text}", bg=C["panel"], fg=C["dim"],
                           font=FONT, anchor="w", padx=12, pady=9)
            lbl.pack(fill="x")
            for w in (item, inner, lbl, stripe):
                w.bind("<Button-1>", lambda e, k=key: self.show(k))
            item.bind("<Enter>", lambda e, it=item, st=stripe, lb=lbl, k=key:
                      self._nav_hover(it, st, lb, k, True))
            item.bind("<Leave>", lambda e, it=item, st=stripe, lb=lbl, k=key:
                      self._nav_hover(it, st, lb, k, False))
            self._nav_btns[key] = (item, stripe, lbl)

        # 侧边栏底部：账号信息 + 版本
        bottom = tk.Frame(self.nav, bg=C["panel"])
        bottom.pack(side="bottom", fill="x", padx=12, pady=12)
        self.nav_account = tk.Frame(bottom, bg=C["panel2"])
        self.nav_account.pack(fill="x")
        self.nav_acc_text = tk.Label(self.nav_account, text="未登录", bg=C["panel2"],
                                     fg=C["dim"], font=FONT_XS, anchor="w", padx=10, pady=8)
        self.nav_acc_text.pack(fill="x")
        label(bottom, f"{APP_NAME} v{__version__}", color=C["dim"], font=FONT_XS).pack(pady=(10, 0))
        self.refresh_nav_account()

    def _nav_hover(self, item, stripe, lbl, key, entered):
        if self._current_page == key:
            return
        bg = C["hover"] if entered else C["panel"]
        item.config(bg=bg)
        lbl.config(bg=bg)

    def _build_status(self):
        self.status_dot = tk.Label(self.status, text="●", bg=C["panel"], fg=C["accent"],
                                   font=("Segoe UI Symbol", 9))
        self.status_dot.pack(side="left", padx=(14, 2))
        self.status_label = label(self.status, "就绪", bg=C["panel"], color=C["dim"])
        self.status_label.pack(side="left")
        self.prog = ttk.Progressbar(self.status, mode="determinate", length=260,
                                    style="Horizontal.TProgressbar")
        self.prog.pack(side="right", padx=12, pady=8)
        self.prog.pack_forget()

    def refresh_nav_account(self):
        acc = config.active_account()
        if acc:
            t = "微软正版" if acc.get("type") == "msa" else "离线"
            self.nav_acc_text.config(text=f"●  {acc.get('name', '?')}\n    {t}",
                                     fg=C["fg"])
        else:
            self.nav_acc_text.config(text="●  未登录\n    添加账号后可启动", fg=C["dim"])

    def show(self, key):
        self._current_page = key
        for k, (item, stripe, lbl) in self._nav_btns.items():
            cur = k == key
            bg = C["sel"] if cur else C["panel"]
            item.config(bg=bg)
            lbl.config(bg=bg, fg=C["fg"] if cur else C["dim"])
            stripe.config(bg=C["accent"] if cur else C["panel"])
        self.pages[key].tkraise()
        self.pages[key].on_show()

    def ui(self, fn):
        self.ui_queue.put(fn)

    def _poll(self):
        try:
            while True:
                fn = self.ui_queue.get_nowait()
                try:
                    fn()
                except Exception:
                    import traceback
                    traceback.print_exc()
        except queue.Empty:
            pass
        self.after(80, self._poll)

    def run_bg(self, fn, name="任务"):
        def wrapper():
            try:
                fn()
            except Exception as e:
                import traceback
                traceback.print_exc()
                msg = str(e)[:400]
                self.ui(lambda: messagebox.showerror("错误", f"{name}失败：\n{msg}"))
                self.set_status(f"{name}失败: {msg}", True)
                self.ui(lambda: self.progress(None))
        threading.Thread(target=wrapper, daemon=True).start()

    def set_status(self, text, error=False):
        def f():
            self.status_label.config(text=text[:120],
                                     fg=C["danger"] if error else C["fg"])
            self.status_dot.config(fg=C["danger"] if error else C["accent"])
            if error:
                self.prog.pack_forget()
        if threading.current_thread() is not threading.main_thread():
            self.ui(f)
        else:
            f()

    def progress(self, frac):
        def f():
            if frac is None:
                self.prog.pack_forget()
            else:
                self.prog.config(value=max(0, min(100, frac * 100)))
                if not self.prog.winfo_ismapped():
                    self.prog.pack(side="right", padx=12, pady=8)
        if threading.current_thread() is not threading.main_thread():
            self.ui(f)
        else:
            f()

    def job_reporter(self, prefix=""):
        """返回 (on_status, on_update) 用于 ensure_version 等的进度回调。"""
        def on_status(s):
            self.set_status(prefix + s)
            self.log(s, "dim")

        def on_update(job):
            total = job.total_bytes or 0
            frac = (job.done_bytes / total) if total else None
            if frac is None:
                text = f"{prefix}{job.done_files}/{len(job.tasks)} 个文件"
            else:
                text = (f"{prefix}{fmt_size(job.done_bytes)}/{fmt_size(total)} "
                        f"({job.done_files}/{len(job.tasks)} 文件)")
            self.set_status(text)
            self.progress(frac if total else None)
        return on_status, on_update

    def log(self, msg, level="info"):
        def f():
            page = self.pages.get("home")
            if not page:
                return
            t = page.log_text
            t.config(state="normal")
            t.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n", level)
            t.see("end")
            t.config(state="disabled")
        try:
            if threading.current_thread() is not threading.main_thread():
                self.ui(f)
            else:
                f()
        except Exception:
            pass

    # ---------- 公共数据 ----------

    def refresh_versions(self):
        page = self.pages.get("home")
        if page:
            page.reload()
        mg = self.pages.get("manage")
        if mg:
            mg.reload_versions()
        mk = self.pages.get("market")
        if mk:
            mk.reload_targets()
        self.refresh_nav_account()

    def focus_window(self):
        """把启动器窗口带回前台（登录完成、后台任务结束等场景）。"""
        def f():
            try:
                self.deiconify()
                self.lift()
                self.focus_force()
                self.attributes("-topmost", True)
                self.after(400, lambda: self.attributes("-topmost", False))
            except Exception:
                pass
        if threading.current_thread() is not threading.main_thread():
            self.ui(f)
        else:
            f()

    def base_mc_of(self, vid: str):
        try:
            chain = versions.load_chain(vid)
            return chain[-1].get("id")
        except Exception:
            return None

    def _declared_java_major(self, vid: str) -> int:
        """版本 JSON 声明的 Java 大版本（Forge/原版都会写 javaVersion）。"""
        try:
            merged = versions.merge_chain(versions.load_chain(vid))
            return int(((merged.get("javaVersion") or {}).get("majorVersion")) or 0)
        except Exception:
            return 0

    def detect_and_pick_java(self, mc_version: str | None = None) -> str | None:
        """按版本声明的 Java 版本自动选择；旧设置里的自定义 Java 仅在其
        大版本匹配声明时才生效（避免 Forge 1.20.1 跑在 Java 27 上崩溃这类问题）。"""
        custom = config.get("java_path")
        custom = custom if (custom and Path(custom).exists()) else None
        javas = javafind.detect_javas()
        if not javas:
            return custom
        need = javafind.required_major(mc_version) if mc_version else 0
        declared = self._declared_java_major(mc_version) if mc_version else 0
        if declared > need:
            need = declared
        if custom:
            try:
                cm = javafind.java_major(custom)
            except Exception:
                cm = 0
            if cm and cm >= need and (not declared or cm == declared):
                return custom  # 用户选择与版本声明一致，尊重之
        picked = javafind.pick_java_with_need(javas, need)
        if picked:
            self.log(f"自动选择 Java {picked['major']}（版本声明/最低要求 {need}）", "dim")
            return picked["path"]
        return custom

    def on_close(self):
        config.set_many({"window_width": self.winfo_width(),
                         "window_height": self.winfo_height()})
        self.destroy()

    # ---------- 应用更新 ----------

    def _cleanup_update_leftovers(self, tries_left: int = 3):
        """更新完成后自动"卸载"旧版：清掉 .bak 备份与下载残留（数据不受影响）。

        新进程刚拉起时旧进程可能尚未退出、.bak 仍被占用，所以带重试链；
        仍未删干净的留给下次启动再清。绝不影响启动流程。
        """
        try:
            removed = updater.cleanup_old_files()
        except Exception:
            return
        if removed:
            names = "、".join(f.name for f in removed)
            self.log(f"已自动清理旧版本残留：{names}", "dim")
            self.set_status("已自动清理旧版本残留")
        if tries_left > 1:
            self.after(2500, lambda: self._cleanup_update_leftovers(tries_left - 1))

    def _auto_update_check(self):
        if os.environ.get("PYMCL_NO_UPDATE_CHECK"):
            return
        if not config.get("auto_update_check", True):
            return
        self.check_updates(manual=False)

    def check_updates(self, manual: bool = False):
        """后台检测新版本；manual=True 时无论结果都给出提示。"""
        skip = config.get("update_skip_version") or None

        def task():
            try:
                m = updater.check(skip_version=skip)
            except Exception as e:
                if manual:
                    msg = str(e)[:300]
                    self.ui(lambda: messagebox.showerror("检查更新", f"检查失败：{msg}"))
                else:
                    self.log(f"检查更新失败（不影响使用）：{e}", "dim")
                return
            if m:
                self.ui(lambda: UpdateDialog(self, m))
            elif manual:
                self.ui(lambda: messagebox.showinfo(
                    "检查更新", f"已是最新版本 v{updater.current_version()}。"))
            else:
                self.log(f"当前版本已是最新（v{updater.current_version()}）", "dim")
        self.run_bg(task, "检查更新")
