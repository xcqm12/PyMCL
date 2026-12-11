# PyMCL — Python 编写的 Minecraft 启动器

[![Build & Release](https://github.com/xcqm12/PyMCL/actions/workflows/build.yml/badge.svg)](https://github.com/xcqm12/PyMCL/actions/workflows/build.yml)

一个类似 PCL 的 Minecraft Java 版启动器，用 Python + Tkinter 编写，单文件 exe，便携免安装。

![logo](assets/logo.png)

## 下载

- **正式版**：到 [Releases](https://github.com/xcqm12/PyMCL/releases) 下载 `PyMCL.exe`
- **开发版**：[Actions](https://github.com/xcqm12/PyMCL/actions) 每次推送自动构建，Artifact 里可取最新构建

发布流程：推送 `v*` 标签（如 `v1.0.0`）→ GitHub Actions 在 Windows 环境自动安装依赖、
生成 Logo、打包 exe、发布带 Release Notes 的正式版。

## 功能

- **游戏版本下载**：Mojang 官方全部版本（正式版 / 快照 / Beta / Alpha），BMCLAPI 国内镜像加速
- **加载器安装**（9 种）：
  - Forge / NeoForge（官方 headless 安装器自动运行）
  - Fabric / Quilt / LegacyFabric（官方 meta API）
  - OptiFine（官方无头安装器 `optifine.Installer QUIET`，APPDATA 重定向到自定义目录）
  - LiteLoader（versions.json 自动解析）
  - Cleanroom（GitHub Release 安装器）
  - LabyMod（拉起官方安装器）
- **自动更新**：启动 6 秒后后台检测新版本（设置页可关），发现后弹窗列出大小/来源/更新摘要，
  支持「立即更新 / 查看日志 / 跳过此版本 / 稍后」。更新包来自官方分发站
  `pymcl.org.cn/update/latest.json`（失败自动回退 GitHub Releases），下载后做大小与
  **SHA-256 双重校验**；确认后把旧 exe 改名为 `.bak`、新 exe 顶上原名并自动重启，
  `launcher.json` 与游戏数据完全不受影响。开发运行模式（`python main.py`）只检测不替换
- **管理页**：按所选版本（含版本隔离目录）统一管理游戏内容，7 个标签页——
  **版本**（列表/启动/隔离开关/删除，自动识别 Forge、Fabric、NeoForge 等加载器）、
  **模组**（读取 jar 元数据显示名称/版本/加载器，一键禁用 `.disabled` / 启用 / 删除 / 导入）、
  **光影**与**材质包**（导入 zip、删除；材质包启用状态同步 options.txt）、
  **存档**（level.dat 解析出名称/模式/上次游玩时间，一键备份 zip、删除、导入世界）、
  **截图**（按时间排序、双击查看）、**蓝图**（Create blueprints / schematics / Litematica / 结构方块）
- **资源市场**（Modrinth API）：模组 / 光影 / 材质包 / 整合包搜索，卡片式列表带图标，双栏布局
  （左侧项目卡片、右侧完整文件列表），支持 **MC 版本筛选** 与 **加载器筛选**
  （Fabric/Forge/NeoForge/Quilt），双击文件即安装
- **整合包导出**：把已安装版本导出为 **Modrinth .mrpack**（自动按 SHA1 反查 Modrinth 下载地址，
  无法识别的文件放入 overrides）/ **CurseForge .zip** / **纯备份 .zip**；可设置名称、作者、
  版本号、简介与包含内容（mods/config/resourcepacks/shaderpacks/options.txt）
- **整合包**：Modrinth `.mrpack` 一键安装（含 overrides、依赖加载器、独立游戏目录）；CurseForge `.zip` 导入（通过 cfwidget API 解析文件）
- **世界导入**：`.zip` / `.mcworld` 文件或 URL，自动识别 level.dat 根目录
- **正版登录**：Microsoft OAuth 设备代码流 → Xbox Live → XSTS → Minecraft 授权链，令牌自动刷新；
  **授权代码自动复制到剪贴板**，在浏览器完成登录后启动器自动回到前台；
  备用方案：**自建 Azure 应用授权登录**（授权码流 + 本地回环回调，公共 Client ID 被限流时使用，
  窗口内含注册步骤指引）
- **离线账号**：标准离线 UUID（MD5 "OfflinePlayer:name" v3）
- **Java 管理**：自动扫描注册表与常见目录，按 MC 版本自动选择 Java 8/17/21，可一键从 Adoptium 下载 JRE
- **启动**：完整版本继承链合并、规则（os/arch/features）判定、natives 解压、资源索引与虚拟资源（1.6~1.7）、多线程下载 + SHA1 校验、整合包独立目录、游戏日志落盘
- **AI 助手**：随游戏启动一个 mineflayer 机器人（默认 `AuroraAI`）加入同一服务器陪玩——
  聊天（DeepSeek / 智谱 GLM）、跟随玩家、报坐标/时间/天气/背包、传送、
  **配方知识库**（原版 + 模组 jar 配方，中文问「怎么做钻石剑」「钻石能做什么」）、
  **自动收集制作**（「帮我做钻石剑」：箱子取料/挖矿收集/自动合成/成品扔给玩家）；
  128×128 双层皮肤与 CustomSkinLoader 通用版 jar 随启动器分发并自动部署到游戏目录，
  玩家客户端经 `LocalSkin/<助手ID>.png` 渲染其皮肤。需 Node.js 18+ 与离线验证服务器
  （online-mode=false）；原版（无加载器）客户端无法渲染机器人皮肤

## 使用

```
PyMCL.exe            # 直接运行，所有数据保存在 exe 同目录
```

- 首次使用：**账户** 页添加账号 → **下载** 页安装版本 → **主页** 点「启动游戏」
- 配置文件：`launcher.json`（游戏目录、内存、Java、下载线程、镜像开关等）
- 离线需要的 Java：MC 1.20.5+ 需 Java 21，1.18+ 需 Java 17，1.17 需 Java 16，更早版本 Java 8（设置页可自动下载）

## 开发运行

```bash
pip install requests pillow
python main.py
```

## 打包

```bash
build.bat        # 生成 Logo/图标 + PyInstaller 单文件打包 → dist/PyMCL.exe
```

## 测试

```bash
python tools/smoke_test.py [--full]   # 核心逻辑联网冒烟测试（清单/各加载器列表/下载校验/OptiFine 无头安装等）
python tools/gui_smoke.py             # GUI 冒烟测试
```

## 更新日志

### v1.6.2
- 更新完成后自动"卸载"旧版：新版本启动时自动清理 `PyMCL.exe.bak` 旧版备份与
  `PyMCL-update.exe` 下载残留（含历史遗留），仅按精确文件名匹配删除、绝不递归，
  launcher.json / accounts.json / cache / 游戏目录等用户数据不受影响；
  旧版备份被占用时自动重试，删不掉的留到下次启动再清
- 更新下载 / 校验失败后即时清掉残包，不再留垃圾文件

### v1.6.1
- **下载页改版**：加载器安装整合进 Minecraft 版本安装流程——在版本列表选中 MC 版本后，
  同区块直接选择加载器（仅原版 / Forge / NeoForge / Fabric / Quilt / LegacyFabric /
  OptiFine / LiteLoader / Cleanroom / LabyMod）及其版本，点「安装所选」一步完成；
  移除原先独立的「安装加载器」面板，加载器版本列表随所选 MC 版本自动刷新
  （该版本无可用构建时给出明确提示）

### v1.6.0
- 新增**应用自动检测与更新**：启动后后台静默检测（设置页「应用更新」可关闭），
  有新版本时弹窗显示版本号 / 大小 / 来源（官方分发站或 GitHub）/ 一句话摘要，
  可选「立即更新」「查看更新日志」「跳过此版本」「稍后」
- 更新源双通道：优先读官方分发站 `https://pymcl.org.cn/update/latest.json`，
  不可达时自动回退 GitHub Releases API；两条通道都取 `size` 与 `sha256`
- 下载完成先校验大小再校验 **SHA-256**，任一不符立即放弃并保留原程序；
  校验通过后以「旧 exe 改名 `.bak` → 新 exe 顶上原名 → 拉起新进程」方式热替换重启，
  配置与游戏数据不受影响（Windows 下运行中的 exe 可改名，故无需额外更新器）
- 设置页新增「应用更新」区块：自动检测开关、当前版本 / 检查结果、手动「检查更新」、
  「重新启用已跳过版本」
- 新增站点侧发布脚本 `tools/publish_release.py`：把 exe 登记进分发站并生成
  `update/latest.json`（含 size / sha256 / 日期 / 摘要），供客户端自动检测读取

### v1.5.0
- 新增 **管理页**（侧边栏「管理」）：顶栏选择版本即切换到对应游戏目录（含版本隔离），
  7 个标签页——
  - **版本**：列出全部已安装版本，自动识别加载器（Forge/NeoForge/Fabric/Quilt/
    LegacyFabric/OptiFine/LiteLoader/Cleanroom/LabyMod），显示大小/修改时间/隔离状态；
    可直接启动、开关版本隔离、打开版本文件夹、删除版本（隔离版本二次强提醒）
  - **模组**：解析 jar 内元数据（fabric.mod.json / mods.toml / mcmod.info）显示
    模组名、版本、加载器；一键禁用（改名 `.disabled`）/ 启用 / 删除 / 导入本地 jar
  - **光影 / 材质包**：列表 + 导入 zip + 删除；材质包启用/停用直接同步 options.txt
    的 resourcePacks 列表，描述从 pack.mcmeta 读取
  - **存档**：解析 level.dat（内置 NBT 读取）显示真实存档名、游戏模式、上次游玩时间、
    版本；一键备份为 zip（存到 backups/）、删除、打开存档文件夹、导入世界
  - **截图**：按拍摄时间倒序，双击用系统查看器打开，可删除
  - **蓝图**：汇总 Create（blueprints/schematics）、Litematica（litematics）、
    结构方块（structures）目录，可导入/删除
- 正版登录体验优化：设备代码**自动复制到剪贴板**；在浏览器完成（或取消）登录后，
  启动器窗口自动回到前台并弹出结果提示

### v1.4.0
- AI 助手新增**自动收集与制作**：聊天「帮我做钻石剑」——自动展开配方树（含木板/
  木棍等中间材料）、清点库存、到附近箱子取缺料、能挖的材料自己开采
  （mineflayer-collectblock 寻路挖矿），材料齐了自动放/找工作台逐层合成，
  成品走到玩家身边扔出；缺料或需要熔炼（铁锭等）会明确告知
- 依赖新增 mineflayer-collectblock（npm 自装清单同步更新）

### v1.3.0
- AI 助手新增**配方知识库**：登录后自动加载原版全部合成配方（minecraft-data，
  1.20.1 约 2400 条），并扫描游戏目录/启动器根目录/设置页可选目录下的模组 jar
  （解析 data/*/recipe(s)/*.json，支持有序/无序/熔炉/高炉/烟熏/营火/切石机），
  「牢记」配方表
- 聊天框新指令：「怎么做钻石剑」「钻石剑的配方」「钻石能做什么」
  「magic_wand 怎么做」等（中文词典 + 英文模糊检索）；配了 API Key 时由大模型
  结合配方数据口语化回答，未配置则直接输出配方摆法
- 设置页 AI 助手区块新增「模组目录(可选)」；新增 tools/test_recipes.js 配方库
  单元测试

### v1.2.0
- 新增 **AI 助手**：设置页新增「AI 助手」区块（启用开关、游戏 ID、服务器地址、
  AI 提供商 DeepSeek/智谱 GLM 与 API Key、模型、人设提示词），
  主页版本选择旁有「助手: 开/关」快捷开关
- 点「启动游戏」时助手随游戏启动：mineflayer 机器人以配置的 ID 加入同一服务器，
  支持 @它聊天（LLM）、跟随（跟我来/停下）、报坐标/时间/天气/查背包、传送尝试、
  断线自动重连；游戏退出后自动停止
- 随包分发 128×128 双层哥特皮肤与 CustomSkinLoader Universal jar，
  启动时自动部署到游戏目录 mods/ 与 CustomSkinLoader/LocalSkin/<助手ID>.png，
  玩家进服即可看到助手穿着皮肤
- 首次运行自动 `npm install` 安装 mineflayer 依赖（「使用国内镜像」开关同时作用于
  npm registry）；依赖 Node.js 18+

### v1.1.5
- 设置页支持鼠标滚轮上下滚动（小窗口不再裁切内容；悬停输入类控件时不误滚）

### v1.1.4
- 新增版本隔离：主页版本选择旁一键开关，为单个版本启用独立游戏目录
  （存档/模组/配置自动复制迁移）；设置页可设「新版本默认隔离」；
  版本列表与市场目标下拉用 ◆ 标记隔离版本

### v1.1.3
- 修复 Forge/NeoForge 启动崩溃（两处）：类路径改用补丁 client jar（原版 jar 进模块层与 FML 冲突）；
  inheritsFrom 合并修正为父+子拼接（此前缺 --accessToken/--version）
- 已实测 Forge 1.20.1-47.4.28 完整启动

### v1.1.2
- 修复 Forge/NeoForge 安装器联网失败：BMCLAPI 镜像预取依赖、launcher_profiles 桩文件、
  安装器自动选 Java

### v1.0.9
- 修复：XSTS 授权只接受受众为 `rp://api.minecraftservices.com/` 的令牌——此前回退到
  `http://xboxlive.com` 受众的令牌会导致 Minecraft 授权报 `Invalid app registration`
- 修复：`login_with_xbox` 失败时给出可读原因；XSTS 失败时抛出真实错误码而非被回退掩盖

### v1.0.8
- 新增樱花二次元主题：dmoe.cc 随机壁纸作主页横幅与市场底图（压暗合成保证可读），
  设置页可开关 / 换一张 / 自定义地址

### v1.0.5 ~ v1.0.7
- 数据包（Datapack）下载：自动列出存档选择目标世界，安装到 `saves/<世界>/datapacks/`
- 恢复资源市场左右双栏布局；正式打包版默认隐藏备用授权（账户页右下角可开关）
- 登录：本地回环授权码流支持 **PKCE (S256)**，兼容 SPA/Web/公共客户端三种平台配置
- 登录：XSTS 请求改用 `SandboxId: RETAIL`（与 HMCL/minecraft-launcher-lib/官方一致）
- 错误提示中文化：XErr 2148916242 / 2148916233 / 2148916238 等给出具体排查步骤

### v1.1.0 ~ v1.1.1
- 对照 PCL CE / HMCL 源码对齐 Xbox 认证：XSTS 支持 PCL 式无 SandboxId 写法回退，
  XBL 支持无 RelyingParty 回退（受众始终为 rp://api.minecraftservices.com/）
- 自建 Azure 应用被 Minecraft 服务拒绝（Invalid app registration：应用需通过 Mojang
  企业审核）时，自动改用公共 Client ID 重走登录

### v1.0.0 ~ v1.0.4
- 首个正式版：原版 + 9 种加载器安装、微软正版登录、Modrinth 市场（图标/文件列表/
  标签/排序筛选）、整合包导入导出、世界导入、Java 管理、GitHub Actions 自动发布

## 常见登录错误与解决（开发过程实录）

| 错误 | 原因 | 解决 |
|---|---|---|
| `AADSTS900144: request body must contain 'client_id'` | MSA 端点只接受**表单编码**请求体，用 JSON 发送会被当作空请求体 | 改为 `application/x-www-form-urlencoded` |
| `invalid_client`（随手填的 Client ID） | Azure 应用不存在 | 使用真实公共 Client ID 或自建应用 |
| `The application is a first party application, the user does not have consent...` | 借用 Azure CLI 等第一方应用的 Client ID，用户无法为 Xbox Live 授权 | 换第三方应用（如 Prism 的公共 ID）或自建 |
| `AADSTS70002: must be marked as 'mobile'`（设备代码流） | 应用未开启「允许公共客户端流」 | 应用注册 → 身份验证 → 允许公共客户端流 = 是 |
| `Proof Key for Code Exchange is required` | 应用要求 PKCE（SPA 平台或策略强制） | 授权 URL 带 `code_challenge`+`S256`，换令牌带 `code_verifier` |
| `AADSTS70002: must include a 'client_secret'` | 应用注册在「Web」平台（机密客户端） | 填入 Client Secret，或把重定向 URI 移到「移动和桌面应用」平台 |
| `AADSTS50011: redirect URI mismatch` | 回调地址未注册 | 注册 `http://localhost`（不带端口）到「移动和桌面应用」平台 |
| `XErr 2148916242` | Xbox Live 拒绝：账号地区不支持 / Xbox 档案问题。**挂 VPN 无效**（检查基于账号注册地区而非 IP） | account.microsoft.com 改地区 → xbox.com 登录创建档案；或用离线账号 |
| `Invalid app registration`（login_with_xbox） | ① XSTS 令牌受众不对（用了 `http://xboxlive.com` 等 RP 签出的令牌）；② 自建 Azure 应用未通过 Mojang 的应用注册审核（需企业 D-U-N-S 认证，个人无法申请） | ① XSTS 只用 `rp://api.minecraftservices.com/` 受众（HMCL/PCL 同款）；② 启动器自动回退到 Prism 公共 Client ID 重新登录 |
| OptiFine 安装后没有新版本目录 | OptiFine 无头安装器只认 `APPDATA` 定位游戏目录 | 子进程重定向 `APPDATA=<游戏根目录的上级>`，运行 `optifine.Installer QUIET` |

## 目录结构

```
mclauncher/        核心库
  config.py        配置与账号持久化（RLock 保护）
  net.py           HTTP + BMCLAPI 镜像映射 + 流式下载(sha1/重试)
  downloads.py     多线程下载管理器
  versions.py      版本清单/继承链合并/库与资源收集/校验
  installers.py    原版 + 9 种加载器安装
  market.py        Modrinth 搜索/整合包(mrpack+CurseForge)/世界导入
  auth.py          微软设备代码流登录 / 离线账号
  javafind.py      Java 检测/推荐/Adoptium 自动下载
  launch.py        启动参数拼装与进程启动
gui/               Tkinter 界面（深色扁平，5 页 + 对话框）
tools/             gen_logo.py / smoke_test.py / gui_smoke.py
```

## 声明

仅供学习交流。Minecraft 版权归 Mojang/Microsoft 所有；正版登录使用 Microsoft 官方 OAuth 接口，游戏文件下载自 Mojang 官方源与 BMCLAPI 公共镜像。
