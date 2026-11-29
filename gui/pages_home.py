"""主页：樱花主题横幅（可选）、英雄区（版本+启动）、快捷操作、运行日志。"""
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox

from mclauncher import auth, config, launch, versions, assistant
from gui import theme_bg
from .theme import (C, FONT, FONT_S, FONT_XS, FONT_B, FONT_XB,
                    flat_button, primary_button, ghost_button, label, make_text, card)


class HomePage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self._banner_item = None
        self._banner_acc = None
        self._banner_last_w = None

        # ---- 樱花主题横幅 ----
        hero = card(self)
        hero.pack(fill="x", padx=16, pady=(16, 8))
        self.banner = tk.Canvas(hero, height=190, highlightthickness=0, bd=0,
                                bg=C["panel2"])
        self.banner.pack(fill="x")
        self.banner.create_text(17, 29, text="PyMCL", anchor="nw",
                                font=("Microsoft YaHei UI", 16, "bold"), fill="#000000")
        self.banner.create_text(16, 28, text="PyMCL", anchor="nw",
                                font=("Microsoft YaHei UI", 16, "bold"), fill="#ffffff")
        self._banner_acc = self.banner.create_text(
            18, 172, text="", anchor="sw", font=FONT_S, fill="#000000")
        self.banner_acc2 = self.banner.create_text(
            17, 171, text="", anchor="sw", font=FONT_S, fill="#dfe6ee")
        self.banner.bind("<Configure>", self._on_banner_resize)
        self._banner_tip = self.banner.create_text(
            0, 0, text="", anchor="nw", font=FONT_XS, fill="")

        # ---- 内容行 ----
        content = tk.Frame(hero, bg=C["panel"])
        content.pack(fill="x")
        left = tk.Frame(content, bg=C["panel"])
        left.pack(side="left", fill="x", expand=True, padx=18, pady=12)

        label(left, "开始游戏", font=FONT_B).pack(anchor="w")
        self.acc_chip = tk.Label(left, text="未登录", bg=C["panel2"], fg=C["dim"],
                                 font=FONT_XS, padx=8, pady=3)
        self.acc_chip.pack(anchor="w", pady=(8, 0))

        verrow = tk.Frame(left, bg=C["panel"])
        verrow.pack(fill="x", pady=(12, 0))
        label(verrow, "版本", color=C["dim"]).pack(side="left")
        self.ver_var = tk.StringVar()
        self.ver_combo = ttk.Combobox(verrow, textvariable=self.ver_var, state="readonly",
                                      font=FONT_S, width=30)
        self.ver_combo.pack(side="left", padx=8)
        self.ver_combo.bind("<<ComboboxSelected>>", lambda e: self._update_dir())
        self.iso_btn = ghost_button(verrow, "启用版本隔离", command=self.toggle_isolation,
                                    padx=8, pady=2)
        self.iso_btn.pack(side="left")
        self.as_btn = ghost_button(verrow, "助手: 关", command=self.toggle_assistant,
                                   padx=8, pady=2)
        self.as_btn.pack(side="left", padx=(8, 0))
        ghost_button(verrow, "刷新", command=self.app.refresh_versions, padx=8, pady=2).pack(
            side="left")

        self.dir_label = label(left, "", color=C["dim"], font=FONT_XS)
        self.dir_label.pack(anchor="w", pady=(8, 0))

        right = tk.Frame(content, bg=C["panel"])
        right.pack(side="right", padx=18, pady=12)
        self.launch_btn = primary_button(right, "▶  启 动 游 戏", command=self.do_launch,
                                         font=("Microsoft YaHei UI", 14, "bold"),
                                         padx=34, pady=12)
        self.launch_btn.pack()
        label(right, "启动前会自动校验并补全游戏文件", color=C["dim"],
              font=FONT_XS).pack(pady=(8, 0))

        # ---- 快捷操作 ----
        quick = tk.Frame(self, bg=C["bg"])
        quick.pack(fill="x", padx=16, pady=(0, 8))
        for text, cmd in (("打开游戏目录", self._open_dir),
                          ("打开存档", lambda: self._open_sub("saves")),
                          ("打开截图", lambda: self._open_sub("screenshots")),
                          ("打开资源包", lambda: self._open_sub("resourcepacks"))):
            ghost_button(quick, text, cmd, padx=12).pack(side="left", padx=(0, 8))

        # ---- 日志 ----
        cpanel = card(self)
        cpanel.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        bar = tk.Frame(cpanel, bg=C["panel"])
        bar.pack(fill="x", padx=10, pady=(8, 0))
        label(bar, "运行日志", font=FONT_B).pack(side="left")
        ghost_button(bar, "清空", command=self._clear_log, padx=8, pady=2).pack(side="right")
        self.log_text = make_text(cpanel, wrap="word", state="disabled")
        self.log_text.pack(fill="both", expand=True, padx=10, pady=8)
        for tag, color in [("info", C["fg"]), ("dim", C["dim"]), ("ok", C["accent"]),
                           ("warn", C["warn"]), ("err", C["danger"])]:
            self.log_text.tag_configure(tag, foreground=color)

    # ---------- 数据 ----------

    def on_show(self):
        self.reload()
        self.refresh_theme()

    def _on_banner_resize(self, event):
        w = event.width
        if self._banner_last_w is None or abs(w - self._banner_last_w) > 40:
            self._banner_last_w = w
            self.refresh_theme()

    def refresh_theme(self):
        """应用/清除樱花主题横幅（由 App.apply_theme 调用）。"""
        banner = self.banner
        if self._banner_item:
            banner.delete(self._banner_item)
            self._banner_item = None
        w = max(banner.winfo_width(), 600)
        h = max(banner.winfo_height(), 190)
        if not theme_bg.enabled():
            banner.itemconfig(self._banner_tip, text="", fill="")
            return
        ph = theme_bg.photo_for((w, h))
        if not ph:
            banner.itemconfig(self._banner_tip,
                              text="樱花主题背景下载中… 稍后自动显示", fill="#8b93a3")
            banner.coords(self._banner_tip, 16, 80)
            return
        banner.itemconfig(self._banner_tip, text="", fill="")
        banner.coords(self._banner_tip, 0, 0)
        self._banner_item = banner.create_image(0, 0, anchor="nw", image=ph)
        banner.tag_lower(self._banner_item)
        self._update_banner_texts()

    def _update_banner_texts(self):
        account = config.active_account()
        if account:
            t = "微软正版" if account.get("type") == "msa" else "离线"
            txt = f"{account.get('name', '?')}（{t}）"
        else:
            txt = "未登录 - 到「账户」页添加后即可启动"
        self.banner.itemconfig(self._banner_acc, text=txt)
        self.banner.itemconfig(self.banner_acc2, text=txt)

    def reload(self):
        vs = versions.installed_versions()
        prev = self.selected_version()
        display = [f"{'◆ ' if config.is_isolated(v['id']) else ''}{v['id']}" for v in vs]
        self._versions = vs
        self.ver_combo.config(values=display)
        if display:
            keep = next((d for d in display if d.lstrip("◆ ") == (prev or "")), None)
            if keep and keep in display:
                self.ver_var.set(keep)
            elif not self.ver_var.get() or self.ver_var.get() not in display:
                self.ver_var.set(display[0])
        account = config.active_account()
        if account:
            t = "微软正版" if account.get("type") == "msa" else "离线"
            self.acc_chip.config(text=f"{account.get('name')}（{t}）", fg=C["fg"])
        else:
            self.acc_chip.config(text="未登录 - 请到「账户」添加", fg=C["dim"])
        self.as_btn.config(text=f"助手: {'开' if config.get('assistant_enabled', False) else '关'}")
        self._update_banner_texts()
        self._update_dir()

    def _update_dir(self):
        vid = self.selected_version()
        if not vid:
            self.iso_btn.config(text="启用版本隔离", state="disabled")
            self.dir_label.config(text="")
            return
        self.iso_btn.config(state="normal")
        if config.is_isolated(vid):
            self.iso_btn.config(text="关闭版本隔离")
        else:
            self.iso_btn.config(text="启用版本隔离")
        try:
            d = config.game_dir_for(vid)
            mark = "（版本隔离）" if config.is_isolated(vid) else ""
            self.dir_label.config(text=f"游戏目录{mark}：{d}")
        except Exception:
            self.dir_label.config(text="")

    def toggle_isolation(self):
        vid = self.selected_version()
        if not vid:
            return
        target = config.is_isolated(vid)
        # 整合包目录（注册在 game_dirs 的独立目录）不建议关闭
        if target and vid in config.get("game_dirs", {}):
            messagebox.showinfo("提示", "该版本使用整合包的独立目录，不建议关闭隔离。")
            return
        if not target:
            if not messagebox.askyesno(
                    "启用版本隔离",
                    f"将为 {vid} 启用独立游戏目录：\n"
                    f"{config.mc_root() / 'versions' / vid}\n\n"
                    "根目录里的存档/配置/模组会复制一份过去（原文件保留）。\n"
                    "之后该版本的存档、模组、设置均与其他版本互不影响。继续？"):
                return
        config.set_isolated(vid, not target)
        self.app.log(f"{'已启用' if not target else '已关闭'}版本隔离：{vid}", "ok")
        self.reload()

    def toggle_assistant(self):
        val = not bool(config.get("assistant_enabled", False))
        config.set("assistant_enabled", val)
        if val and not (config.get("assistant_server") or "").strip():
            self.app.log("AI 助手已开启，但还没填服务器地址（设置页 → AI 助手）", "warn")
        else:
            self.app.log(f"AI 助手{'已开启，下次启动游戏时随游戏上线' if val else '已关闭'}", "ok")
        self.reload()

    def selected_version(self):
        raw = self.ver_var.get()
        return raw[2:] if raw.startswith("◆ ") else raw or None

    def launch_version(self, vid: str):
        """供管理页「启动游戏」调用：选中版本并走完整启动流程。"""
        display = f"{'◆ ' if config.is_isolated(vid) else ''}{vid}"
        values = list(self.ver_combo.cget("values") or [])
        if display not in values:
            values.append(display)
        self.ver_combo.config(values=values)
        self.ver_var.set(display)
        self._update_dir()
        self.do_launch()

    def _open_dir(self):
        vid = self.selected_version()
        try:
            d = config.game_dir_for(vid or "1.20.1")
        except Exception:
            d = config.mc_root()
        os.startfile(d)

    def _open_sub(self, sub):
        vid = self.selected_version()
        d = config.game_dir_for(vid or "1.20.1") / sub
        d.mkdir(parents=True, exist_ok=True)
        os.startfile(d)

    def _clear_log(self):
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.config(state="disabled")

    # ---------- 启动 ----------

    def do_launch(self):
        if self.app.busy:
            messagebox.showwarning("提示", "已有任务在进行中，请稍候。")
            return
        vid = self.selected_version()
        if not vid:
            messagebox.showwarning("提示", "请先在「下载」页安装游戏版本。")
            return
        account = config.active_account()
        if not account:
            messagebox.showwarning("提示", "请先到「账户」页添加账号。")
            return

        def task():
            self.app.busy = True
            self.app.ui(lambda: self.launch_btn.config(state="disabled"))
            try:
                base = self.app.base_mc_of(vid) or vid
                java = self.app.detect_and_pick_java(base)
                if not java:
                    raise RuntimeError(
                        "未找到 Java，请到「设置」选择 Java 或使用自动下载。")
                self.app.log(f"使用 Java: {java}", "dim")
                info = auth.ensure_auth_info(account)
                self.app.set_status("登录完成，准备游戏文件…")
                on_status, on_update = self.app.job_reporter("启动: ")
                proc, game_dir, argv = launch.launch(
                    vid, info, self.app.dl, java,
                    on_status=on_status, on_update=on_update)
                self.app.log(f"游戏已启动 (PID {proc.pid})，游戏目录 {game_dir}", "ok")
                self.app.set_status("游戏运行中")
                self.app.progress(None)
                if config.get("assistant_enabled", False):
                    if not (config.get("assistant_server") or "").strip():
                        self.app.log("AI 助手已启用但未填服务器地址（设置页 → AI 助手），本次跳过",
                                     "warn")
                    else:
                        assistant.start_with_game(game_dir, info.name, proc,
                                                  on_log=self.app.log)
                        self.app.log("AI 助手正在随游戏启动，稍后自动加入服务器…", "ok")
            except Exception as e:
                self.app.log(f"启动失败: {e}", "err")
                self.app.set_status(f"启动失败: {e}", True)
                self.app.ui(lambda: messagebox.showerror("启动失败", str(e)[:500]))
            finally:
                self.app.busy = False
                self.app.ui(lambda: self.launch_btn.config(state="normal"))

        self.app.run_bg(task, "启动")
