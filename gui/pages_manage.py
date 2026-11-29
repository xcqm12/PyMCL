"""管理页：版本 / 模组 / 光影 / 材质包 / 存档 / 截图 / 蓝图 统一管理。

顶栏选择版本后，各标签页自动切换到该版本对应的游戏目录（含版本隔离目录）。
"""
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path

from mclauncher import config, gamefiles, market, versions
from .theme import (C, FONT_S, FONT_XS, flat_button, ghost_button,
                    danger_button, label, panel)


def _fmt_time(ts: float) -> str:
    if not ts:
        return "-"
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))


class ManagePage(tk.Frame):
    # (tab key, 标题, 列定义[(col, 标题, 宽)], 按钮定义[(文本, 方法名, danger?)])
    TABS = [
        ("versions", "版本",
         (("id", "版本", 190), ("loaders", "加载器", 120), ("type", "类型", 90),
          ("size", "大小", 80), ("mtime", "修改时间", 130), ("isolated", "游戏目录", 70)),
         [("launch", "启动游戏", False), ("open_dir", "打开游戏目录", False),
          ("ver_open_folder", "打开版本文件夹", False), ("ver_toggle_iso", "切换版本隔离", False),
          ("ver_delete", "删除版本", True)]),
        ("mods", "模组",
         (("title", "模组", 200), ("version", "版本", 100), ("loader", "加载器", 90),
          ("file", "文件名", 220), ("size", "大小", 80), ("state", "状态", 60)),
         [("mod_toggle", "启用 / 禁用", False), ("mod_import", "导入模组", False),
          ("mod_delete", "删除", True), ("open_dir", "打开目录", False)]),
        ("shaders", "光影",
         (("name", "光影包", 320), ("size", "大小", 100), ("mtime", "修改时间", 150)),
         [("pack_import", "导入光影", False), ("pack_delete", "删除", True),
          ("open_dir", "打开目录", False)]),
        ("resourcepacks", "材质包",
         (("name", "材质包", 220), ("desc", "描述", 220), ("state", "状态", 60),
          ("size", "大小", 90), ("mtime", "修改时间", 130)),
         [("pack_import", "导入材质包", False), ("pack_toggle", "启用 / 禁用", False),
          ("pack_delete", "删除", True), ("open_dir", "打开目录", False)]),
        ("saves", "存档",
         (("name", "存档", 210), ("mode", "模式", 70), ("version", "游戏版本", 90),
          ("last", "上次游玩", 140), ("size", "大小", 90), ("mtime", "修改时间", 130)),
         [("save_backup", "备份 (.zip)", False), ("save_import", "导入世界", False),
          ("save_open", "打开存档文件夹", False), ("save_delete", "删除", True),
          ("open_dir", "打开存档目录", False)]),
        ("screenshots", "截图",
         (("name", "截图", 320), ("mtime", "拍摄时间", 150), ("size", "大小", 90)),
         [("shot_view", "查看", False), ("shot_delete", "删除", True),
          ("open_dir", "打开目录", False)]),
        ("blueprints", "蓝图",
         (("name", "蓝图文件", 280), ("source", "所在目录", 120),
          ("size", "大小", 90), ("mtime", "修改时间", 140)),
         [("pack_import", "导入蓝图", False), ("pack_delete", "删除", True),
          ("open_dir", "打开目录", False)]),
    ]

    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self._dirty = set()          # 需要重新加载的 tab key
        self._data = {}              # tab key -> list[dict]
        self._loading = False

        # ---- 顶栏：版本选择 ----
        top = panel(self)
        top.pack(fill="x", padx=16, pady=(16, 8))
        label(top, "游戏目录版本:", font=FONT_S).pack(side="left", padx=(14, 6), pady=12)
        self.ver_var = tk.StringVar()
        self.ver_combo = ttk.Combobox(top, textvariable=self.ver_var, state="readonly",
                                      font=FONT_S, width=32)
        self.ver_combo.pack(side="left")
        self.ver_combo.bind("<<ComboboxSelected>>", lambda e: self.on_version_change())
        self.dir_label = label(top, "", color=C["dim"], font=FONT_XS)
        self.dir_label.pack(side="left", padx=12)
        ghost_button(top, "刷新", command=self.reload_all, padx=10, pady=3).pack(
            side="right", padx=12)

        # ---- 标签页 ----
        body = panel(self)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.notebook = ttk.Notebook(body)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self.trees = {}
        self._tab_keys = []
        for key, title, cols, buttons in self.TABS:
            frame = tk.Frame(self.notebook, bg=C["panel"])
            self.notebook.add(frame, text=f" {title} ")
            self._tab_keys.append(key)
            self._build_tab(frame, key, cols, buttons)
        self.notebook.bind("<<NotebookTabChanged>>", lambda e: self._on_tab_change())

    # ---------- 结构 ----------

    def _build_tab(self, frame, key, cols, buttons):
        self.trees[key] = None
        bar = tk.Frame(frame, bg=C["panel"])
        bar.pack(fill="x", padx=10, pady=(8, 2))
        self._make_buttons(bar, key, buttons)
        tree_frame = tk.Frame(frame, bg=C["panel"])
        tree_frame.pack(fill="both", expand=True, padx=10, pady=(2, 10))
        cols_names = tuple(c[0] for c in cols)
        tree = ttk.Treeview(tree_frame, columns=cols_names, show="headings")
        for col, text, width in cols:
            tree.heading(col, text=text)
            tree.column(col, width=width, anchor="w")
        tree.tag_configure("odd", background="#21252c")
        tree.tag_configure("disabled", foreground=C["dim"])
        tree.tag_configure("danger", foreground=C["danger"])
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        self.trees[key] = tree
        tree.bind("<Double-1>", lambda e, k=key: self._on_double(k))

    def _make_buttons(self, bar, key, buttons):
        for spec in buttons:
            if len(spec) == 3:
                method, text, danger = spec
            else:
                method, text = spec[:2]
                danger = False
            cmd = lambda m=method: self._dispatch(m)
            b = danger_button(bar, text, cmd, padx=10, pady=4) if danger else \
                flat_button(bar, text, cmd, padx=10, pady=4)
            b.pack(side="left", padx=(0, 8))

    # ---------- 数据 ----------

    def on_show(self):
        self.reload_versions()
        self._load(self._current_tab())

    def _current_tab(self) -> str:
        idx = self.notebook.index(self.notebook.select())
        return self._tab_keys[idx]

    def _on_tab_change(self):
        self._load(self._current_tab())

    def on_version_change(self):
        # 切换版本后所有内容 tab 都需要重载
        for k in self._tab_keys:
            if k != "versions":
                self._dirty.add(k)
        self._update_dir_label()
        self._load(self._current_tab())

    def _update_dir_label(self):
        vid = self.selected_version()
        try:
            d = gamefiles.game_dir_for(vid)
            iso = "（版本隔离）" if (vid and config.is_isolated(vid)) else ""
            self.dir_label.config(text=f"{d}{iso}")
        except Exception:
            self.dir_label.config(text="")

    def selected_version(self):
        raw = self.ver_var.get()
        return raw[2:] if raw.startswith("◆ ") else raw or None

    def reload_versions(self):
        vs = versions.installed_versions()
        prev = self.selected_version()
        display = [f"{'◆ ' if config.is_isolated(v['id']) else ''}{v['id']}" for v in vs]
        self.ver_combo.config(values=display)
        if display:
            keep = next((d for d in display if d.lstrip("◆ ") == (prev or "")), None)
            if keep and keep in display:
                self.ver_var.set(keep)
            elif not self.ver_var.get() or self.ver_var.get() not in display:
                self.ver_var.set(display[0])
        for k in self._tab_keys:
            self._dirty.add(k)
        self._update_dir_label()

    def reload_all(self):
        self.reload_versions()
        for k in self._tab_keys:
            self._dirty.add(k)
        self._load(self._current_tab())

    def _load(self, key):
        """在后台线程加载当前 tab 数据，回 UI 线程填充。"""
        if key == "versions":
            loader = gamefiles.version_details
        else:
            vid = self.selected_version()
            if not vid:
                self._fill(key, [])
                return
            gdir = gamefiles.game_dir_for(vid)
            fn = {"mods": gamefiles.list_mods, "shaders": gamefiles.list_shaderpacks,
                  "resourcepacks": gamefiles.list_resourcepacks,
                  "saves": gamefiles.list_saves,
                  "screenshots": gamefiles.list_screenshots,
                  "blueprints": gamefiles.list_blueprints}.get(key)
            if fn is None:
                return

            def loader():
                data = fn(gdir)
                if key == "resourcepacks":
                    for e in data:  # 附带 options.txt 里的启用状态
                        e["enabled"] = gamefiles.resourcepack_enabled(gdir, e["name"])
                return data

        if getattr(self, "_loading", False):
            self._pending = key
            return
        self._loading = True
        self._dirty.discard(key)

        def task():
            try:
                data = loader()
            except Exception as e:
                data = []
                self.app.set_status(f"读取失败: {e}", True)
            tab = key
            self._loading = False
            pending = getattr(self, "_pending", None)
            self._pending = None
            self.app.ui(lambda: self._fill(tab, data))
            if pending and pending != tab:
                self.app.ui(lambda: self._load(pending))
        self.app.run_bg(task, f"加载{key}列表")

    def _fill(self, key, data: list):
        self._data[key] = data
        tree = self.trees.get(key)
        if not tree:
            return
        tree.delete(*tree.get_children())
        for i, item in enumerate(data):
            tags = []
            if i % 2:
                tags.append("odd")
            if key == "mods" and not item.get("enabled", True):
                tags.append("disabled")
            if key == "versions" and item.get("inherits"):
                tags.append("disabled")  # 加载器次级版本弱化显示
            values = self._row(key, item)
            tree.insert("", "end", iid=str(i), values=values, tags=tags)
        self.app.set_status(f"共 {len(data)} 项")

    def _row(self, key, it: dict) -> tuple:
        if key == "versions":
            iso = "隔离" if it.get("isolated") else "共用"
            return (it["id"], it["loaders"], it.get("type", ""),
                    gamefiles.fmt_size(it["size"]), _fmt_time(it["mtime"]), iso)
        if key == "mods":
            return (it.get("title", ""), it.get("version", ""), it.get("loader", ""),
                    it["name"], gamefiles.fmt_size(it["size"]),
                    "已启用" if it.get("enabled") else "已禁用")
        if key == "shaders":
            return (it["name"], gamefiles.fmt_size(it["size"]), _fmt_time(it["mtime"]))
        if key == "resourcepacks":
            desc = (it.get("desc") or "").replace("\n", " ")[:60]
            return (it["name"], desc, "已启用" if it.get("enabled") else "未启用",
                    gamefiles.fmt_size(it["size"]), _fmt_time(it["mtime"]))
        if key == "saves":
            return (it["name"], it.get("mode", ""), it.get("version", ""),
                    _fmt_time((it.get("last_played") or 0) / 1000.0),
                    gamefiles.fmt_size(it["size"]), _fmt_time(it["mtime"]))
        if key == "screenshots":
            return (it["name"], _fmt_time(it["mtime"]), gamefiles.fmt_size(it["size"]))
        if key == "blueprints":
            return (it["name"], it.get("source", ""), gamefiles.fmt_size(it["size"]),
                    _fmt_time(it["mtime"]))
        return tuple(it.values())

    # ---------- 工具 ----------

    def _sel(self, key) -> dict | None:
        tree = self.trees.get(key)
        if not tree:
            return None
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("提示", "请先在列表中选择一项。")
            return None
        data = self._data.get(key) or []
        idx = int(sel[0])
        if 0 <= idx < len(data):
            return data[idx]
        return None

    def _need_version(self) -> str | None:
        vid = self.selected_version()
        if not vid:
            messagebox.showinfo("提示", "请先在「下载」页安装游戏版本。")
            return None
        return vid

    def _game_dir(self, vid=None) -> Path:
        return gamefiles.game_dir_for(vid if vid is not None else self.selected_version())

    def _refresh(self, key=None):
        self._update_dir_label()
        self._dirty.add(key or self._current_tab())
        self._load(key or self._current_tab())

    def _dispatch(self, method: str):
        try:
            getattr(self, method)()
        except Exception as e:
            messagebox.showerror("操作失败", str(e)[:400])

    def _on_double(self, key):
        action = {"mods": "mod_toggle", "resourcepacks": "pack_toggle",
                  "screenshots": "shot_view", "saves": "save_open",
                  "shaders": None, "blueprints": None, "versions": None}.get(key)
        if action:
            self._dispatch(action)

    # ---------- 版本 ----------

    def launch(self):
        vid = self._need_version()
        if not vid:
            return
        home = self.app.pages.get("home")
        if home:
            home.launch_version(vid)

    def open_dir(self):
        vid = self._need_version()
        if not vid:
            return
        sub = {"mods": "mods", "shaders": "shaderpacks", "resourcepacks": "resourcepacks",
               "saves": "saves", "screenshots": "screenshots"}.get(self._current_tab())
        d = self._game_dir(vid)
        if sub:
            d = d / sub
        d.mkdir(parents=True, exist_ok=True)
        os.startfile(d)

    def ver_open_folder(self):
        item = self._sel("versions")
        if item:
            os.startfile(versions.version_dir(item["id"]))

    def ver_toggle_iso(self):
        item = self._sel("versions")
        if not item:
            return
        vid = item["id"]
        target = config.is_isolated(vid)
        if target and vid in config.get("game_dirs", {}):
            messagebox.showinfo("提示", "该版本使用整合包的独立目录，不建议关闭隔离。")
            return
        if not target:
            if not messagebox.askyesno(
                    "启用版本隔离",
                    f"将为 {vid} 启用独立游戏目录（存档/模组/设置与其他版本互不影响），\n"
                    "根目录里的存档/配置/模组会复制一份过去。继续？"):
                return
        config.set_isolated(vid, not target)
        self.app.log(f"{'已启用' if not target else '已关闭'}版本隔离：{vid}", "ok")
        self._refresh("versions")
        self.reload_versions()

    def ver_delete(self):
        item = self._sel("versions")
        if not item:
            return
        vid = item["id"]
        extra = ""
        if config.is_isolated(vid):
            extra = ("\n\n注意：该版本启用了独立游戏目录，删除会一并删除其中的"
                     "存档、模组、截图等所有文件！")
        if item.get("inherits"):
            extra += f"\n（这是 {item['inherits']} 的加载器版本）"
        if not messagebox.askyesno("删除版本", f"确定删除版本 {vid} 及其全部文件？{extra}",
                                   icon="warning"):
            return
        def task():
            gamefiles.delete_version(vid)
            self.app.ui(lambda: (self.app.log(f"已删除版本 {vid}", "ok"),
                                 self.reload_all(),
                                 self.app.refresh_versions()))
        self.app.run_bg(task, f"删除版本 {vid}")

    # ---------- 模组 ----------

    def mod_toggle(self):
        item = self._sel("mods")
        if not item:
            return
        vid = self._need_version()
        if not vid:
            return
        enable = not item.get("enabled", True)
        gamefiles.set_mod_enabled(self._game_dir(), item["name"], enable)
        self.app.log(f"模组{'已启用' if enable else '已禁用'}：{item['name']}", "ok")
        self._refresh("mods")

    def mod_import(self):
        vid = self._need_version()
        if not vid:
            return
        paths = filedialog.askopenfilenames(
            parent=self.app, title="选择模组文件 (.jar)",
            filetypes=[("模组", "*.jar *.litemod"), ("所有文件", "*.*")])
        if not paths:
            return
        imported = gamefiles.import_files(self._game_dir() / "mods", list(paths))
        self.app.log(f"已导入 {len(imported)} 个模组", "ok")
        self._refresh("mods")

    def mod_delete(self):
        item = self._sel("mods")
        if not item:
            return
        if not messagebox.askyesno("删除模组", f"确定删除 {item['name']}？"):
            return
        gamefiles.delete_path(Path(item["path"]))
        self.app.log(f"已删除模组 {item['name']}", "ok")
        self._refresh("mods")

    # ---------- 光影 / 材质包 / 蓝图（导入/删除共用） ----------

    def pack_import(self):
        key = self._current_tab()
        vid = self._need_version()
        if not vid:
            return
        if key == "shaders":
            ft = [("光影包", "*.zip"), ("所有文件", "*.*")]
            sub = "shaderpacks"
        elif key == "resourcepacks":
            ft = [("材质包", "*.zip"), ("所有文件", "*.*")]
            sub = "resourcepacks"
        else:  # blueprints
            ft = [("蓝图", "*.zip *.schem *.schematic *.litematic *.blueprint *.nbt"),
                  ("所有文件", "*.*")]
            sub = "blueprints"
        paths = filedialog.askopenfilenames(parent=self.app, title="选择要导入的文件", filetypes=ft)
        if not paths:
            return
        dst = self._game_dir() / sub
        imported = gamefiles.import_files(dst, list(paths))
        self.app.log(f"已导入 {len(imported)} 个文件到 {dst.name}/", "ok")
        self._refresh(key)

    def pack_toggle(self):
        key = self._current_tab()
        item = self._sel(key)
        if not item or key != "resourcepacks":
            return
        vid = self._need_version()
        if not vid:
            return
        enable = not item.get("enabled", False)
        gamefiles.set_resourcepack_enabled(self._game_dir(), item["name"], enable)
        self.app.log(f"材质包 {'已启用' if enable else '已停用'}：{item['name']}", "ok")
        self._refresh(key)

    def pack_delete(self):
        key = self._current_tab()
        item = self._sel(key)
        if not item or key not in ("shaders", "resourcepacks", "blueprints"):
            return
        if not messagebox.askyesno("删除", f"确定删除 {item['name']}？"):
            return
        if key == "resourcepacks" and item.get("enabled"):
            try:  # 从 options.txt 里同步移除
                gamefiles.set_resourcepack_enabled(self._game_dir(), item["name"], False)
            except Exception:
                pass
        gamefiles.delete_path(Path(item["path"]))
        self.app.log(f"已删除 {item['name']}", "ok")
        self._refresh(key)

    # ---------- 存档 ----------

    def save_backup(self):
        item = self._sel("saves")
        if not item:
            return
        src, backups = Path(item["path"]), self._game_dir() / "backups"
        def task():
            dst = gamefiles.backup_save(src, backups)
            self.app.ui(lambda: (self.app.log(f"存档已备份：{dst.name}", "ok"),
                                 self.app.set_status(f"存档已备份到 {dst}")))
        self.app.run_bg(task, "备份存档")

    def save_import(self):
        vid = self._need_version()
        if not vid:
            return
        paths = filedialog.askopenfilenames(
            parent=self.app, title="选择世界文件",
            filetypes=[("世界", "*.zip *.mcworld"), ("所有文件", "*.*")])
        if not paths:
            return
        def task():
            saves = self._game_dir() / "saves"
            for p in paths:
                dest = market.import_world(p, saves)
                self.app.ui(lambda d=dest: self.app.log(f"世界导入完成：{d.name}", "ok"))
            self.app.ui(lambda: self._refresh("saves"))
        self.app.run_bg(task, "导入世界")

    def save_open(self):
        item = self._sel("saves")
        if item:
            os.startfile(Path(item["path"]))

    def save_delete(self):
        item = self._sel("saves")
        if not item:
            return
        if not messagebox.askyesno("删除存档",
                                   f"确定删除存档「{item['name']}」？\n该操作不可恢复！",
                                   icon="warning"):
            return
        gamefiles.delete_path(Path(item["path"]))
        self.app.log(f"已删除存档 {item['name']}", "ok")
        self._refresh("saves")

    # ---------- 截图 ----------

    def shot_view(self):
        item = self._sel("screenshots")
        if item:
            os.startfile(Path(item["path"]))

    def shot_delete(self):
        item = self._sel("screenshots")
        if not item:
            return
        if not messagebox.askyesno("删除截图", f"确定删除 {item['name']}？"):
            return
        gamefiles.delete_path(Path(item["path"]))
        self.app.log(f"已删除截图 {item['name']}", "ok")
        self._refresh("screenshots")
