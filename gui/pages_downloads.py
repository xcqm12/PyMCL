"""下载页：选择 Minecraft 版本后，在同一流程里选择加载器（或仅原版）一键安装。"""
import json
import tkinter as tk
from tkinter import ttk, messagebox

from mclauncher import config, installers, versions
from .theme import C, FONT, FONT_S, FONT_XS, flat_button, label, panel

CATEGORY = {"正式版": ("release",), "快照": ("snapshot",),
            "Beta / Alpha": ("old_beta", "old_alpha")}

# (显示名, kind)；kind=None 表示不装加载器
LOADER_OPTIONS = [
    ("仅原版", None),
    ("Forge", "forge"),
    ("NeoForge", "neoforge"),
    ("Fabric", "fabric"),
    ("Quilt", "quilt"),
    ("LegacyFabric", "legacyfabric"),
    ("OptiFine", "optifine"),
    ("LiteLoader", "liteloader"),
    ("Cleanroom", "cleanroom"),
    ("LabyMod", "labymod"),
]


class PickDialog(tk.Toplevel):
    """通用列表选择对话框。entries: [(显示文本, 值)]（市场页数据包导入等复用）"""
    def __init__(self, app, title, entries, on_ok, ok_text="安装"):
        super().__init__(app)
        self.app = app
        self.title(title)
        self.configure(bg=C["bg"])
        self.transient(app)
        self.geometry("560x480")
        self.on_ok = on_ok
        self.entries = entries

        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=12, pady=10)
        label(top, f"共 {len(entries)} 项，选择后点击「{ok_text}」", bg=C["bg"],
              color=C["dim"]).pack(side="left")
        from .theme import make_entry
        self.search = make_entry(top, width=20)
        self.search.pack(side="right")
        self.search.bind("<KeyRelease>", lambda e: self._fill())

        cols = ("item",)
        tree = ttk.Treeview(self, columns=cols, show="headings")
        tree.heading("item", text=title)
        tree.column("item", width=520)
        tree.pack(fill="both", expand=True, padx=12)
        tree.bind("<Double-1>", lambda e: self._ok())

        btns = tk.Frame(self, bg=C["bg"])
        btns.pack(fill="x", padx=12, pady=10)
        flat_button(btns, ok_text, command=self._ok, bg=C["accent"]).pack(side="right")
        flat_button(btns, "取消", command=self.destroy).pack(side="right", padx=8)
        self._fill()

    def _fill(self):
        q = self.search.get().lower()
        self.tree.delete(*self.tree.get_children())
        for disp, val in self.entries:
            if q and q not in disp.lower():
                continue
            self.tree.insert("", "end", values=(disp,), tags=(val,))

    def _ok(self):
        sel = self.tree.selection()
        if not sel:
            return
        val = self.tree.item(sel[0], "tags")[0]
        disp = self.tree.item(sel[0], "values")[0]
        self.destroy()
        self.on_ok(val, disp)


class DownloadsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self._manifest_cache = None
        self._lver_vals = []      # [(显示文本, 安装参数)]，OptiFine 用 JSON
        self._lver_fetch_seq = 0  # 取列表的代次，防止旧结果覆盖新选择

        p = panel(self)
        p.pack(fill="both", expand=True, padx=16, pady=(16, 16))
        head = tk.Frame(p, bg=C["panel"])
        head.pack(fill="x", padx=14, pady=(12, 4))
        label(head, "安装 Minecraft", font=FONT_S).pack(side="left")
        self.cat_var = tk.StringVar(value="正式版")
        cb = ttk.Combobox(head, textvariable=self.cat_var, state="readonly",
                          values=list(CATEGORY.keys()), width=14, font=FONT_S)
        cb.pack(side="left", padx=10)
        cb.bind("<<ComboboxSelected>>", lambda e: self.load_manifest(force=True))
        flat_button(head, "刷新列表", command=lambda: self.load_manifest(force=True),
                    padx=10, pady=3).pack(side="left")
        self.install_btn = flat_button(head, "安装所选", command=self.install_selected,
                                       bg=C["accent"], padx=12, pady=3)
        self.install_btn.pack(side="right")

        # ---- 安装选项：加载器在同一流程里选择 ----
        opt = tk.Frame(p, bg=C["panel"])
        opt.pack(fill="x", padx=14, pady=(0, 4))
        label(opt, "加载器:", color=C["dim"]).pack(side="left")
        self.loader_var = tk.StringVar(value=LOADER_OPTIONS[0][0])
        self.loader_combo = ttk.Combobox(opt, textvariable=self.loader_var, state="readonly",
                                         values=[n for n, _ in LOADER_OPTIONS],
                                         width=13, font=FONT_S)
        self.loader_combo.pack(side="left", padx=(6, 14))
        self.loader_combo.bind("<<ComboboxSelected>>", lambda e: self.on_loader_change())
        label(opt, "加载器版本:", color=C["dim"]).pack(side="left")
        self.lver_var = tk.StringVar()
        self.lver_combo = ttk.Combobox(opt, textvariable=self.lver_var, state="readonly",
                                       width=26, font=FONT_S)
        self.lver_combo.pack(side="left", padx=6)
        self.lver_hint = label(opt, "选好 MC 版本与加载器后点「安装所选」", color=C["dim"],
                               font=FONT_XS)
        self.lver_hint.pack(side="left", padx=10)

        cols = ("id", "type", "time")
        self.tree = ttk.Treeview(p, columns=cols, show="headings", height=11)
        for col, text, w in (("id", "版本", 240), ("type", "类型", 140), ("time", "发布时间", 170)):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor="w")
        self.tree.tag_configure("odd", background="#21252c")
        self.tree.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        self.tree.bind("<Double-1>", lambda e: self.install_selected())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_loader_change())

    def on_show(self):
        self.load_manifest()

    # ---------- 数据 ----------

    def load_manifest(self, force=False):
        if self._manifest_cache is not None and not force:
            return

        def task():
            try:
                m = versions.manifest(force=force)
                self._manifest_cache = m.get("versions", [])
                self.app.ui(self._fill_tree)
            except Exception as e:
                self.app.set_status(f"获取版本列表失败: {e}", True)
        self.app.run_bg(task, "获取版本列表")

    def _fill_tree(self):
        types = CATEGORY.get(self.cat_var.get(), ("release",))
        self.tree.delete(*self.tree.get_children())
        odd = False
        for v in self._manifest_cache or []:
            if v.get("type") in types:
                self.tree.insert("", "end", tags=("odd",) if odd else (),
                                 values=(v.get("id"), v.get("type", ""),
                                         (v.get("releaseTime") or "")[:10]))
                odd = not odd

    # ---------- 加载器版本 ----------

    def _picked_loader(self) -> str | None:
        name = self.loader_var.get()
        return next((k for n, k in LOADER_OPTIONS if n == name), None)

    def _picked_mc(self) -> str | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return self.tree.item(sel[0], "values")[0]

    def on_loader_change(self):
        """MC 版本或加载器变化后，重新拉取加载器版本列表。"""
        kind = self._picked_loader()
        mc = self._picked_mc()
        self._lver_fetch_seq += 1
        seq = self._lver_fetch_seq
        if kind is None:
            self._lver_vals = []
            self.lver_combo.config(values=(), state="disabled")
            self.lver_var.set("")
            self.lver_hint.config(text="选择列表里的 MC 版本后点「安装所选」安装原版")
            return
        if kind == "labymod":
            self._lver_vals = []
            self.lver_combo.config(values=(), state="disabled")
            self.lver_var.set("")
            self.lver_hint.config(text="LabyMod 无需选版本，点「安装所选」打开官方安装器")
            return
        if not mc:
            self.lver_combo.config(values=(), state="disabled")
            self.lver_var.set("")
            self.lver_hint.config(text="请先在下方列表选择 MC 版本")
            return
        self.lver_hint.config(text="正在获取加载器版本列表…")

        def task():
            entries = []
            err = ""
            try:
                if kind == "forge":
                    entries = [(v, v) for v in installers.list_forge(mc)]
                elif kind == "neoforge":
                    entries = [(v, v) for v in installers.list_neoforge(mc)]
                elif kind in ("fabric", "quilt", "legacyfabric"):
                    entries = [(v, v) for v in installers.list_fabric_like(kind, mc)]
                elif kind == "optifine":
                    entries = [(f"{e['type']} {e['patch']}", json.dumps(e))
                               for e in installers.list_optifine(mc)]
                elif kind == "liteloader":
                    entries = [(v, v) for v in installers.list_liteloader()]
                elif kind == "cleanroom":
                    entries = [(f"{e['tag']}（1.12.2）", e["url"])
                               for e in installers.list_cleanroom()]
            except Exception as e:
                err = str(e)
            if seq != self._lver_fetch_seq:
                return  # 用户已换选择，丢弃过期结果

            def fill():
                if seq != self._lver_fetch_seq:
                    return
                if err:
                    self._lver_vals = []
                    self.lver_combo.config(values=(), state="disabled")
                    self.lver_var.set("")
                    self.lver_hint.config(text=f"获取列表失败：{err[:60]}（MC 版本可能不支持）")
                    return
                self._lver_vals = entries
                if entries:
                    self.lver_combo.config(values=[d for d, _ in entries], state="readonly")
                    self.lver_var.set(entries[0][0])
                    self.lver_hint.config(text=f"共 {len(entries)} 个可用版本")
                else:
                    self.lver_combo.config(values=(), state="disabled")
                    self.lver_var.set("")
                    self.lver_hint.config(text=f"{mc} 没有可用的 {kind} 版本")
            self.app.ui(fill)
        self.app.run_bg(task, "获取加载器列表")

    # ---------- 安装 ----------

    def install_selected(self):
        if self.app.busy:
            messagebox.showwarning("提示", "已有任务在进行中。")
            return
        vid = self._picked_mc()
        if not vid:
            messagebox.showinfo("提示", "请先在列表中选择一个 Minecraft 版本。")
            return
        kind = self._picked_loader()
        if kind is None:
            if versions.load_json(vid) and not messagebox.askyesno(
                    "提示", f"{vid} 似乎已安装，重新校验并补全文件？"):
                return

            def task():
                self.app.busy = True
                try:
                    on_status, on_update = self.app.job_reporter(f"安装 {vid}: ")
                    installers.install_vanilla(vid, self.app.dl, on_status, on_update)
                    self.app.log(f"{vid} 安装完成", "ok")
                    self.app.set_status(f"{vid} 安装完成")
                    self.app.ui(self.app.refresh_versions)
                finally:
                    self.app.busy = False
                    self.app.progress(None)
            self.app.run_bg(task, f"安装 {vid}")
            return

        # 加载器安装
        if kind == "labymod":
            val, disp = "官方安装器", "官方安装器"
        else:
            disp = self.lver_var.get()
            val = next((v for d, v in self._lver_vals if d == disp), None)
            if not val:
                messagebox.showinfo("提示", "请先等待加载器版本列表加载并选择一个版本。")
                return

        def task():
            self.app.busy = True
            try:
                java = self.app.detect_and_pick_java(None)
                on_status, on_update = self.app.job_reporter(f"安装 {kind}: ")
                if kind == "labymod":
                    if not java:
                        raise RuntimeError("需要 Java 才能运行 LabyMod 安装器，请先配置 Java。")
                    installers.install_labymod(java, on_status)
                    self.app.log("LabyMod 官方安装器已打开，请在窗口中完成安装（安装目录选择: "
                                 f"{config.mc_root()}）", "warn")
                    return
                if kind in ("fabric", "quilt", "legacyfabric"):
                    new_vid = installers.install_fabric_like(
                        kind, vid, val, manager=self.app.dl,
                        on_status=on_status, on_update=on_update)
                elif kind == "forge":
                    new_vid = installers.install_forge(vid, val, java, on_status)
                elif kind == "neoforge":
                    new_vid = installers.install_neoforge(vid, val, java, on_status)
                elif kind == "optifine":
                    e = json.loads(val)
                    new_vid = installers.install_optifine(vid, e["type"], e["patch"], java,
                                                          manager=self.app.dl,
                                                          on_status=on_status,
                                                          on_update=on_update)
                elif kind == "liteloader":
                    new_vid = installers.install_liteloader(vid, self.app.dl, on_status,
                                                            on_update)
                elif kind == "cleanroom":
                    from mclauncher.installers import run_installer
                    new_vid = run_installer(val, f"cleanroom-{val.split('/')[-1]}",
                                            java, on_status)
                else:
                    return
                self.app.log(f"{kind} 安装完成：{new_vid}", "ok")
                self.app.set_status(f"{kind} 安装完成：{new_vid}")
                self.app.ui(self.app.refresh_versions)
            finally:
                self.app.busy = False
                self.app.progress(None)
        self.app.run_bg(task, f"安装 {kind}")
