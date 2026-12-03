# OnlineCOC · 线上跑团引擎

[English](README.md) · [引擎设计](docs/current/design/project-overview.md) · [开发与 AI 协作记录](PROCESS.md) · [更新日志](UPDATE-NOTES.md)

OnlineCOC 是一套用于多人线上跑团的引擎原型。房主电脑负责结算行动、保存房间进度，方便下次继续同一场冒险。玩家通过浏览器入座，只能看到角色有权知晓的信息。

<details>
<summary>设计理念与架构</summary>

OnlineCOC 想把线下跑团中共同想象、临场裁定的体验带到线上。电脑负责计算、跟踪线索和保存进度，减轻主持人（KP）的记录与管理负担。当玩家尝试预设之外的行动时，KP 可以借助 AI 在游戏中补充规则与内容，再决定如何裁定。

游戏前端与宿主后端分开开发，当前重点是基础后端。引擎提供 Lua 规则语言、执行环境和开发工具；联机、AI 和本地化由扩展模块支持。具体玩法、剧情、视听素材和交互由配置包定义。开发者可按自己的游戏需求编写配置包，在测试房间验证规则。面向初学者的可视化搭建工具仍是后续设想。[引擎架构](docs/current/engineering/first-test.md) · [配置包开发指南](rulepacks/README.md) · [Lua 编写指南](docs/current/engineering/lua-authoring.md)

</details>

**团队分工**　Zion 主要负责工程开发与迭代。yakiex 主要负责需求定义、反馈迭代与测试。

<a id="play-stumpsville"></a>

## 配置包体验示例 · 树桩镇

<details>
<summary>展开 Windows 下载、首次开局步骤与演示视频</summary>

以下以 **《树桩镇》配置包**为例。房主需要 Windows 10/11 x64。一台电脑、两个浏览器标签页即可分别体验主持和玩家视角。体验包内含离线安装所需的运行环境。[版本说明](https://github.com/sd5913/OnlineCOC/releases/tag/v0.1.0-preview.5)

**启动示例**

1. 下载 [Win64 体验包 ZIP](https://github.com/sd5913/OnlineCOC/releases/download/v0.1.0-preview.5/OnlineCOC-Win64-v0.1.0-preview.5.zip)。
2. 将整个 ZIP 解压至较短的可写路径，如 `D:\Games`。
3. 双击 `OnlineCOC-preview\Start.cmd`。离线环境就绪后会直接打开树桩镇房主面板。

<a id="from-source"></a>

已有完整源码时，可用以下两步启动：

1. 在联网环境中运行 [setup-game.cmd](engineering/setup-game.cmd)。
2. 看到 `GAME_RUNTIME_READY` 后，运行 [start-panel.cmd](rulepacks/stumpsville/start-panel.cmd)。

**在本机开房**

1. 在房主面板创建存档槽位。
2. 设置至少八位的初始密码。
3. 点击「启动房间」。

**在一台电脑上分别入座**

1. 用 `kp` 和槽位密码登录房间。
2. 在主持的「房间」页点击「一键开场」。
3. 在第二个浏览器标签页打开房间地址。
4. 用 `player1` 和槽位密码登录。
5. 在玩家页提交预设角色。
6. 在主持页的「裁决」中批准角色。
7. 在玩家页确认准备。

游玩期间保持房主面板和主持标签页打开。角色规则、战斗和地图操作见[《树桩镇》玩家指南](rulepacks/stumpsville/docs/current/player-guide.md)。[存档与恢复](rulepacks/stumpsville/docs/current/usage.md) · [来源与许可](rulepacks/stumpsville/docs/current/sources.md)

<a id="multiplayer"></a>
<a id="room-ai"></a>

**其他使用场景**

双击体验包中的 `Tools.cmd`，打开联机、AI 设置或引擎测试台。

- **同一局域网。** 朋友通过房主局域网面板显示的玩家访问地址入座。[局域网设置](rulepacks/stumpsville/docs/current/usage.md)
- **异地游玩。** 房主需要平台发布授权和可信 HTTPS。玩家使用加入网址和房间代号进房。[网页开房指南](rulepacks/stumpsville/docs/current/web.md)

**房间 AI**

Win64 新房间默认选用项目 AI 试用（`onlinecoc-trial`）。打开房间 AI 助手即可发送消息，无需试用码、DeepSeek 账号或密钥。新房间默认只允许外发公开资料，私密资料和主持人资料由 KP 授权。

项目试用最迟于**北京时间 2027 年 2 月 3 日 00:00** 关闭。若**项目共用的 30 元预算**先不足以支持下一次调用，试用将提前关闭。关闭后仍可继续跑团。

- **已有房间**可在 KP 的房间 AI 设置中选择 `onlinecoc-trial` 并保存。
- **检查可用性**可打开 `Tools.cmd` →「AI 设置」，查看服务器和额度状态。
- **使用个人账户**可在「AI 设置」保存自己的 Key，再在房间选择 `deepseek-main`，费用由个人账户承担。[创建 DeepSeek 密钥](https://platform.deepseek.com/api_keys) · [房间 AI 指南](rulepacks/stumpsville/docs/current/integrations.md)

**宣传片 · 33 秒**

跟随小鼠走进树桩镇，再回到跑团桌前，看主持人批准 AI 起草的临时规则、玩家按新阈值投骰。演示使用本地模拟模型。

https://github.com/user-attachments/assets/8a0552ea-d39d-47b5-bba1-de39b7c20190

**首次开局教学 · 1 分 13 秒**

从双击 `Start.cmd` 开始，跟随房主开房，切换主持和玩家视角，完成第一次线索探索。两片均配有中文旁白和中英同屏字幕。

https://github.com/user-attachments/assets/74836b64-f2d5-47cb-bb33-ebf2b371c3a8

</details>

<a id="engine-demo"></a>

[基础引擎 QuickStart](docs/current/engineering/desktop-tools.md) · [项目文档](docs/README.md) · [玩家反馈](feedback/README.md)
