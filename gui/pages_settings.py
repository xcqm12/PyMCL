"""设置页：游戏目录、Java、内存、下载、镜像等。"""
import os
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from mclauncher import config, javafind, __version__ as PYMCL_VERSION
from gui import theme_bg
from .theme import (C, FONT, FONT_S, flat_button, ghost_button, label, make_entry, panel,
                    ScrollableFrame)


class SettingsPage(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=C["bg"])
        self.app = app
        self._javas = []

        self.scroll = ScrollableFrame(self, C["bg"])
        self.scroll.pack(fill="both", expand=True)

        p = panel(self.scroll.inner)
        p.pack(fill="x", padx=16, pady=16)
        inner = tk.Frame(p, bg=C["panel"])
        inner.pack(fill="x", padx=14, pady=12)
        inner.columnconfigure(1, weight=1)

        r = 0
        def add_title(text):
            nonlocal r
            label(inner, text, font=FONT_S, color=C["accent"]).grid(
                row=r, column=0, columnspan=3, sticky="w", pady=(10, 2))
            r += 1

        def add_row(name, widget, note=""):
            nonlocal r
            label(inner, name, color=C["dim"]).grid(row=r, column=0, sticky="ne", padx=(0, 10),
                                                    pady=4)
            widget.grid(row=r, column=1, columnspan=2, sticky="w", pady=4)
            r += 1

        # 游戏目录
        add_title("游戏")
        dirrow = tk.Frame(inner, bg=C["panel"])
        self.dir_var = tk.StringVar(value=config.get("mc_root"))
        make_entry(dirrow, textvariable=self.dir_var, width=52).pack(side="left")
        flat_button(dirrow, "浏览", command=self._browse_dir, padx=8, pady=2).pack(side="left", padx=6)
        flat_button(dirrow, "打开", command=self._open_dir, padx=8, pady=2).pack(side="left")
        add_row("游戏根目录", dirrow, )

        self.iso_all_var = tk.BooleanVar(value=bool(config.get("isolate_all", False)))
        ttk.Checkbutton(inner, text="新安装的版本默认启用版本隔离（每个版本独立存档/模组/配置）",
                        variable=self.iso_all_var).grid(row=r, column=1, columnspan=2,
                                                        sticky="w", pady=4)
        r += 1
        label(inner, "说明：单版本的隔离开关在「主页」版本选择旁；整合包始终使用独立目录。",
              color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1

        # Java
        add_title("Java")
        jrow = tk.Frame(inner, bg=C["panel"])
        self.java_var = tk.StringVar()
        self.java_combo = ttk.Combobox(jrow, textvariable=self.java_var, width=48,
                                       state="readonly", font=FONT_S)
        self.java_combo.pack(side="left")
        flat_button(jrow, "刷新检测", command=self._detect_java, padx=8, pady=2).pack(side="left", padx=6)
        flat_button(jrow, "浏览…", command=self._browse_java, padx=8, pady=2).pack(side="left")
        add_row("Java 路径", jrow)
        jrow2 = tk.Frame(inner, bg=C["panel"])
        flat_button(jrow2, "自动下载 Java 8", command=lambda: self._dl_java(8), padx=10, pady=2).pack(side="left")
        flat_button(jrow2, "自动下载 Java 17", command=lambda: self._dl_java(17), padx=10, pady=2).pack(side="left", padx=8)
        flat_button(jrow2, "自动下载 Java 21", command=lambda: self._dl_java(21), padx=10, pady=2).pack(side="left")
        add_row("未安装 Java？", jrow2)

        # 内存
        add_title("性能")
        mrow = tk.Frame(inner, bg=C["panel"])
        self.xms_var = tk.IntVar(value=int(config.get("jvm_xms_mb", 512)))
        self.xmx_var = tk.IntVar(value=int(config.get("jvm_xmx_mb", 2048)))
        label(mrow, "最小内存", bg=C["panel"], color=C["dim"]).pack(side="left")
        ttk.Spinbox(mrow, from_=128, to=32768, increment=128, textvariable=self.xms_var,
                    width=8).pack(side="left", padx=(4, 14))
        label(mrow, "最大内存 (MB)", bg=C["panel"], color=C["dim"]).pack(side="left")
        ttk.Spinbox(mrow, from_=512, to=32768, increment=256, textvariable=self.xmx_var,
                    width=8).pack(side="left", padx=4)
        add_row("内存分配", mrow)

        self.jvm_var = tk.StringVar(value=config.get("extra_jvm_args", ""))
        add_row("额外 JVM 参数", make_entry(inner, textvariable=self.jvm_var, width=46))

        # 网络
        add_title("下载")
        self.mirror_var = tk.BooleanVar(value=bool(config.get("use_mirror", True)))
        ttk.Checkbutton(inner, text="使用国内镜像 (BMCLAPI) 加速下载", variable=self.mirror_var,
                        style="TCheckbutton").grid(row=r, column=1, columnspan=2, sticky="w", pady=4)
        r += 1
        self.threads_var = tk.IntVar(value=int(config.get("download_threads", 16)))
        trow = tk.Frame(inner, bg=C["panel"])
        ttk.Spinbox(trow, from_=1, to=64, textvariable=self.threads_var, width=6).pack(side="left")
        label(trow, "（同时下载的文件数）", bg=C["panel"], color=C["dim"]).pack(side="left", padx=6)
        add_row("下载线程数", trow)

        # 正版登录
        add_title("正版登录")
        self.cid_var = tk.StringVar(value=config.get("msa_client_id", ""))
        self.secret_var = tk.StringVar(value=config.get("msa_client_secret", ""))
        if config.get("show_backup_auth"):
            add_row("Azure Client ID", make_entry(inner, textvariable=self.cid_var, width=46))
            add_row("Azure 密钥(可选)", make_entry(inner, textvariable=self.secret_var, width=46,
                                                  show="•"))
            label(inner, "默认使用 Prism Launcher 的公共 Client ID（第三方应用，用户可直接授权）。"
                         "如遇到限流或想独立管理，可在 Azure 门户注册「公共客户端」应用"
                         "（启用设备代码流、添加 XboxLive.signin 委托权限）后填入自己的 Client ID；"
                         "若应用的重定向 URI 在「Web」平台（机密客户端），需同时填入密钥。",
                  color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
                row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        else:
            label(inner, "备用授权（自建 Azure 应用）设置已隐藏——正式版默认不显示，"
                         "需要时到「账户」页右下角点「显示备用登录选项」开启。",
                  color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
                row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1

        # 主题
        add_title("主题")
        self.anime_var = tk.BooleanVar(value=bool(config.get("anime_bg")))
        ttk.Checkbutton(inner, text="樱花二次元随机背景（主页横幅与市场底图）",
                        variable=self.anime_var,
                        command=self._theme_toggled).grid(row=r, column=1, columnspan=2,
                                                          sticky="w", pady=4)
        r += 1
        self.bg_url_var = tk.StringVar(value=config.get("bg_url", theme_bg.DEFAULT_URL))
        trow = tk.Frame(inner, bg=C["panel"])
        make_entry(trow, textvariable=self.bg_url_var, width=46).pack(side="left")
        ghost_button(trow, "换一张", command=self._new_bg, padx=10, pady=2).pack(side="left", padx=6)
        add_row("背景图地址", trow)

        # AI 助手
        add_title("AI 助手")
        self.assistant_var = tk.BooleanVar(value=bool(config.get("assistant_enabled", False)))
        ttk.Checkbutton(inner, text="随游戏启动 AI 助手机器人（同服陪玩，穿哥特皮肤）",
                        variable=self.assistant_var).grid(row=r, column=1, columnspan=2,
                                                          sticky="w", pady=4)
        r += 1
        self.as_name_var = tk.StringVar(value=config.get("assistant_name", "AuroraAI"))
        add_row("助手游戏 ID", make_entry(inner, textvariable=self.as_name_var, width=20))
        label(inner, "ID 同时是本地皮肤文件名（CustomSkinLoader 的 LocalSkin/<ID>.png），"
                     "启动游戏时会自动部署。",
              color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1
        self.as_server_var = tk.StringVar(value=config.get("assistant_server", ""))
        add_row("服务器地址", make_entry(inner, textvariable=self.as_server_var, width=30))
        label(inner, "助手加入的服务器，格式 IP:端口（省略端口用 25565）。"
                     "需要离线验证服务器（online-mode=false）；正版验证服务器机器人无法加入。",
              color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1
        prow = tk.Frame(inner, bg=C["panel"])
        self.as_provider_var = tk.StringVar(value="智谱 GLM" if str(
            config.get("assistant_provider", "deepseek")).lower().startswith(
            ("glm", "zhipu", "bigmodel")) else "DeepSeek")
        ttk.Combobox(prow, textvariable=self.as_provider_var, state="readonly",
                     values=["DeepSeek", "智谱 GLM"], width=12,
                     font=FONT_S).pack(side="left")
        label(prow, "（陪聊用；未填 Key 时只执行指令不聊天）", bg=C["panel"],
              color=C["dim"]).pack(side="left", padx=6)
        add_row("AI 提供商", prow)
        self.as_ds_var = tk.StringVar(value=config.get("assistant_api_key_deepseek", ""))
        add_row("DeepSeek Key", make_entry(inner, textvariable=self.as_ds_var, width=46, show="•"))
        self.as_glm_var = tk.StringVar(value=config.get("assistant_api_key_glm", ""))
        add_row("智谱 GLM Key", make_entry(inner, textvariable=self.as_glm_var, width=46, show="•"))
        self.as_model_var = tk.StringVar(value=config.get("assistant_model", ""))
        add_row("模型（可空）", make_entry(inner, textvariable=self.as_model_var, width=30))
        label(inner, "留空使用默认：DeepSeek 用 deepseek-chat，智谱用 glm-4-flash。",
              color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1
        self.as_persona_var = tk.StringVar(value=config.get("assistant_persona", ""))
        add_row("人设提示词", make_entry(inner, textvariable=self.as_persona_var, width=46))
        self.as_mods_var = tk.StringVar(value=config.get("assistant_mods_dir", ""))
        add_row("模组目录(可选)", make_entry(inner, textvariable=self.as_mods_var, width=46))
        label(inner, "助手会牢记原版与模组配方（聊天问「怎么做钻石剑」「XX能做什么」）；"
                     "留空只扫描当前游戏目录与启动器根目录的 mods，"
                     "玩 PCL 整合包时可把其 mods 目录填到这里。"
                     "首次启动需已安装 Node.js（18+），依赖自动安装。",
              color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1

        # 应用更新
        add_title("应用更新")
        self.auto_update_var = tk.BooleanVar(value=bool(config.get("auto_update_check", True)))
        ttk.Checkbutton(inner, text="启动时自动检测新版本（发现后询问，不会静默安装）",
                        variable=self.auto_update_var).grid(
            row=r, column=1, columnspan=2, sticky="w", pady=4)
        r += 1
        urow = tk.Frame(inner, bg=C["panel"])
        self.update_status = label(urow, f"当前版本 v{PYMCL_VERSION}",
                                   bg=C["panel"], color=C["dim"])
        self.update_status.pack(side="left")
        flat_button(urow, "检查更新", command=self._check_update, padx=10, pady=2).pack(
            side="left", padx=8)
        flat_button(urow, "重新启用已跳过版本", command=self._clear_skip, padx=10, pady=2).pack(
            side="left")
        add_row("更新状态", urow)
        label(inner, "更新包来自官方分发站 pymcl.org.cn（失败时回退 GitHub Releases），"
                     "下载后校验 SHA-256；确认后自动替换 exe 并重启，launcher.json 与游戏数据不动。"
                     "开发运行模式（python main.py）只检测不替换。",
              color=C["dim"], bg=C["panel"], wraplength=560, justify="left").grid(
            row=r, column=1, columnspan=2, sticky="w", pady=(0, 6))
        r += 1

        # 保存
        btns = tk.Frame(inner, bg=C["panel"])
        btns.grid(row=r, column=0, columnspan=3, sticky="w", pady=(14, 0))
        flat_button(btns, "保存设置", command=self.save, bg=C["accent"], padx=16).pack(side="left")
        flat_button(btns, "打开安装器缓存目录", command=self._open_cache, padx=10).pack(side="left", padx=8)
        r += 1
        label(inner, f"PyMCL v{PYMCL_VERSION} - 用 Python 编写的 Minecraft 启动器（仅用于学习交流；"
                     "正版登录与游戏文件下载分别使用 Microsoft 官方接口与 Mojang/BMCLAPI 公共资源）",
              color=C["dim"], bg=C["panel"], wraplength=640, justify="left").grid(
            row=r, column=0, columnspan=3, sticky="w", pady=(12, 0))

        self._detect_java()

    def on_show(self):
        self.auto_update_var.set(bool(config.get("auto_update_check", True)))
        self.dir_var.set(config.get("mc_root"))
        self.anime_var.set(bool(config.get("anime_bg")))
        self.assistant_var.set(bool(config.get("assistant_enabled", False)))
        self.as_name_var.set(config.get("assistant_name", "AuroraAI"))
        self.as_server_var.set(config.get("assistant_server", ""))
        self.as_provider_var.set(
            "智谱 GLM" if str(config.get("assistant_provider", "deepseek")).lower().startswith(
                ("glm", "zhipu", "bigmodel")) else "DeepSeek")
        self.as_ds_var.set(config.get("assistant_api_key_deepseek", ""))
        self.as_glm_var.set(config.get("assistant_api_key_glm", ""))
        self.as_model_var.set(config.get("assistant_model", ""))
        self.as_persona_var.set(config.get("assistant_persona", ""))
        self.as_mods_var.set(config.get("assistant_mods_dir", ""))

    def _browse_dir(self):
        d = filedialog.askdirectory(title="选择游戏根目录")
        if d:
            self.dir_var.set(os.path.normpath(d))

    def _open_dir(self):
        p = self.dir_var.get()
        if p:
            os.startfile(p)

    def _detect_java(self):
        def task():
            javas = javafind.detect_javas()
            self.app.ui(lambda: self._fill_java(javas))
        self.app.run_bg(task, "检测 Java")

    def _fill_java(self, javas):
        self._javas = javas
        vals = [f"Java {j['major']} ({j['version']}) - {j['path']}" for j in javas]
        self.java_combo.config(values=vals)
        custom = config.get("java_path")
        cur = next((v for v in vals if v.endswith(custom)), None) if custom else None
        self.java_var.set(cur or (vals[0] if vals else ""))

    def _browse_java(self):
        f = filedialog.askopenfilename(title="选择 java.exe",
                                       filetypes=[("java.exe", "*.exe"), ("所有文件", "*.*")])
        if f:
            self.java_var.set(f"自定义 - {f}")

    def _picked_java_path(self):
        raw = self.java_var.get()
        if not raw:
            return ""
        if raw.startswith("自定义 - "):
            return raw[len("自定义 - "):]
        if " - " in raw:
            return raw.split(" - ", 1)[1]
        return ""

    def _dl_java(self, major):
        if self.app.busy:
            messagebox.showwarning("提示", "已有任务在进行中。")
            return

        def task():
            self.app.busy = True
            try:
                on_status, on_update = self.app.job_reporter(f"Java{major}: ")
                def prog(n):
                    self.app.progress(None)  # 字节进度大小未知，仅状态
                path = javafind.download_jre(major, on_status)
                self.app.log(f"Java {major} 安装完成：{path}", "ok")
                config.set("java_path", "")
                self.app.ui(self._detect_java)
                self.app.set_status(f"Java {major} 安装完成")
            finally:
                self.app.busy = False
                self.app.progress(None)
        self.app.run_bg(task, f"下载 Java {major}")

    def _open_cache(self):
        d = config.LAUNCHER_DIR / "cache"
        d.mkdir(parents=True, exist_ok=True)
        os.startfile(d)

    def _check_update(self):
        from mclauncher import updater
        self.update_status.config(text=f"当前版本 v{PYMCL_VERSION} · 检查中…", fg=C["dim"])

        def task():
            try:
                m = updater.fetch_manifest()
            except Exception as e:
                self.app.ui(lambda: self.update_status.config(
                    text=f"当前版本 v{PYMCL_VERSION} · 检查失败", fg=C["danger"]))
                self.app.ui(lambda: messagebox.showerror(
                    "检查更新", f"检查失败：{str(e)[:300]}", parent=self.app))
                return
            newest = updater.is_newer(m["version"], PYMCL_VERSION)

            def done():
                if newest:
                    self.update_status.config(
                        text=f"当前 v{PYMCL_VERSION} · 发现新版本 v{m['version']}", fg=C["accent"])
                else:
                    self.update_status.config(
                        text=f"当前 v{PYMCL_VERSION} · 已是最新", fg=C["dim"])
                # 复用主窗口的更新对话框（内部带上替换/跳过逻辑）
                self.app.check_updates(manual=True)
            self.app.ui(done)
        self.app.run_bg(task, "检查更新")

    def _clear_skip(self):
        config.set("update_skip_version", "")
        self.app.log("已清除跳过的版本，下次启动会重新提示更新", "ok")
        self.update_status.config(text=f"当前版本 v{PYMCL_VERSION}", fg=C["dim"])

    def _theme_toggled(self):
        config.set("anime_bg", bool(self.anime_var.get()))
        self.app.apply_theme()

    def _new_bg(self):
        config.set("bg_url", self.bg_url_var.get().strip())
        def task():
            ok = theme_bg.ensure_source(force=True, on_status=self.app.set_status)
            if not ok:
                self.app.set_status("背景图下载失败，请检查地址或网络", True)
                return
            self.app.ui(self.app.apply_theme)
            self.app.set_status("已更换主题背景")
        self.app.run_bg(task, "更换背景")

    def save(self):
        updates = {
            "mc_root": self.dir_var.get().strip(),
            "java_path": self._picked_java_path(),
            "jvm_xms_mb": max(128, int(self.xms_var.get())),
            "jvm_xmx_mb": max(512, int(self.xmx_var.get())),
            "extra_jvm_args": self.jvm_var.get().strip(),
            "use_mirror": bool(self.mirror_var.get()),
            "download_threads": max(1, int(self.threads_var.get())),
            "msa_client_id": self.cid_var.get().strip(),
            "msa_client_secret": self.secret_var.get().strip(),
            "bg_url": self.bg_url_var.get().strip(),
            "isolate_all": bool(self.iso_all_var.get()),
            "assistant_enabled": bool(self.assistant_var.get()),
            "assistant_name": self.as_name_var.get().strip() or "AuroraAI",
            "assistant_server": self.as_server_var.get().strip(),
            "assistant_provider": ("glm" if self.as_provider_var.get().startswith("智谱")
                                   else "deepseek"),
            "assistant_api_key_deepseek": self.as_ds_var.get().strip(),
            "assistant_api_key_glm": self.as_glm_var.get().strip(),
            "assistant_model": self.as_model_var.get().strip(),
            "assistant_persona": self.as_persona_var.get().strip(),
            "assistant_mods_dir": self.as_mods_var.get().strip(),
            "auto_update_check": bool(self.auto_update_var.get()),
        }
        if not updates["java_path"]:
            updates["java_path"] = ""
        config.set_many(updates)
        self.app.log("设置已保存", "ok")
        self.app.set_status("设置已保存")
