# 项目 AI 试用服务

Win64 preview.5 使用公开的客户端标识直接请求试用，源码版及旧体验包仍可使用已签发的试用码。房间继续执行既有的资料外发授权和 KP 审批。房主接入步骤见[房间 AI 模块](../ai/README.md#项目-ai-试用)。

## 全项目试用期限

2026-12-03 至 2027-02-03 00:00（UTC+8）。截止时间由服务器时钟和固定日期决定，覆盖公开入口和已有试用码。所有入口共用原有账本和累计 30 元预算。到期或项目余额不足下一次预留时，服务器停止放行新的模型调用，状态接口继续返回可用性。公开客户端共用一个项目身份，最多四个在途请求；个人试用码仍限制一个在途请求。

## 费用如何计算

| 项目 | 策略 |
| --- | --- |
| 项目预算 | 整个服务累计 30 元人民币，所有试用码共享。数据库跨重启保留。 |
| 单码限额 | 签发时指定累计人民币额度和有效天数，每码同时处理一个调用。 |
| 调用前 | SQLite 在同一写事务中检查两层剩余额度，并预留 2.162688 元，覆盖模型完整输入窗口与最多 8192 个输出 token。任一剩余额度低于预留额时，额度状态为不可用。 |
| 成功后 | 按上游报告的输入、缓存命中和输出 token 结算并释放差额。账本使用整数微元，按次向上取整。 |
| 失败或重试 | 明确的上游拒绝释放预留。已发出且无法确认结果的请求按预留上限记账。相同试用码、请求 ID 和内容在成功后的 10 分钟内可重放原结果，之后拒绝重复调用。 |
| 计费范围 | 只统计经试用服务发出的调用。房主自配 Key 的调用由该 Key 的账户承担。 |

当前使用 `deepseek-flash`。每百万 token 按缓存未命中输入 2 元、命中输入 0.04 元、输出 8 元计算。账本用于限额，供应商折扣可能使实际扣款更低。服务维护者应在模型或费率变化前复核预留和结算常量。[DeepSeek 官方价格](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)

## 签发、查询和撤销

在服务器本机使用管理员权限运行。发码文件以权限 `0600` 新建，路径须尚未存在。通过私密渠道交付后移除临时文件。账本持久保存试用码的 SHA-256 指纹、状态、有效期、上限与逐次调用记录。每次有效的模型调用可能包括房间授权外发的内容，成功回包在服务端短暂缓存供重试使用。

```sh
cd /opt/onlinecoc-ai-trial
sudo ./venv/bin/python -B admin.py issue --yuan 5 --days 7 --out /run/onlinecoc-invitation
sudo ./venv/bin/python -B admin.py report
sudo ./venv/bin/python -B admin.py revoke "$CODE_FINGERPRINT"
```

撤销时将 `CODE_FINGERPRINT` 设为报告中的试用码指纹。

`report` 按试用码指纹与结算状态汇总请求数、微元与 token。整个服务的用量等于各行 `micro_cny` 之和，包含在途预留和结果不确定的预留。

## 服务部署

1. 将本目录的 Python 文件安装至 `/opt/onlinecoc-ai-trial`，在该目录创建 `venv` 并安装 `requirements.txt`。
2. 用服务器的 `systemd-creds encrypt --with-key=host --name=deepseek` 将安全输入流加密到 `/etc/credstore.encrypted/onlinecoc-trial.deepseek`。通过服务单元的 `LoadCredentialEncrypted` 加载。主机管理员拥有解密权限。
3. 安装本目录的 [systemd 单元](onlinecoc-ai-trial.service)，运行 `systemctl daemon-reload` 和 `systemctl enable --now onlinecoc-ai-trial`。服务限一个 worker，仅监听本机回环 8443。
4. 在使用当前版本网页模块的目录服务上设置 `ONLINECOC_TRIAL_PROXY=1`，让 HTTPS 443 转发下表三条路由。房主须信任项目 CA，或通过受信任的公开证书访问。
5. 保留并限制访问 `/var/lib/onlinecoc-ai-trial/trial.sqlite3`。迁移时停服并复制最新完整账本；新建数据库会重置累计预算。停用时先停止试用服务，再移除网页目录的转发开关。

| 公网接口 | 房主可见结果 |
| --- | --- |
| `GET /ai-trial/v1/status` | 服务已加载凭据，且在活动期限内并有足够项目预算预留时返回 `{"available":true}`。 |
| `POST /ai-trial/v1/quota` | Bearer 试用码当前能否预留下一笔调用，只返回 `available`。两个检查均无上游推理费用。 |
| `POST /ai-trial/v1/chat/completions` | 携带 Bearer 试用码及 UUID 格式的 `Idempotency-Key`。仅允许固定模型和非流式请求。 |

## 验证记录 · 2026-12-03

- 八个试用码争用项目最后一个预留名额，仅一个成功。服务重启后仍保留未确认调用的额度。
- 同一码的并发重复请求仅调用上游一次。结果重放、超时重试和单码耗尽均通过隔离测试。
- 在树桩镇隔离房间使用模拟上游，第一次请求进入 KP 审核，下一次因额度不足失败。PL 随后完成检定并保存笔记。
- 服务商与管理器 56 项回归通过，包括 Windows DPAPI 加密保存、独立凭据、状态权限与保留自配服务商。独立房主配置目录使用只含公开地址和 CA 的连接包，通过公网证书和状态验证。
- 部署后从房主电脑经公网 HTTPS 验证了有效码和无效码的状态，向真实 DeepSeek 发出一次请求并重放。账本记录一笔，输入 7、输出 2 token，计 30 微元。

运行 `python -m unittest discover -s engineering/ai-trial -p test_trial.py` 复测账本与 HTTP 边界。使用工程开发环境运行 `python engineering/ai-trial/test_room_play.py` 复测房间流程。
