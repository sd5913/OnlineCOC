# 本人行动日志与 AI 补记验收

- 文档类型：当前
- 文档子类：工程
- 状态：有效
- 创建日期：2026-11-29
- 最后更新：2026-11-29
- 关联文档：[资料查询接口](../../../docs/current/engineering/ai-data-query.md#本人行动日志与-ai-补记)、[会话授权](../../../docs/current/engineering/ai-session-access.md#本人日志)、[文件摘要](files-manifest.json)

包仍是原始行动日志的唯一写入方。AI 读取包明确标记属于本人的私有事件，独立持久追加“AI 补记”，不跨进程改包存档、不改写历史，也不替代执行回执。包可在行动日志中合并显示两种来源。工程侧实现不涉及 backend 文件或 contracts 修改。

## 包侧接口

`POST /api/v1/ai/data/owner_log`：沿用当前登录认证、Origin及CSRF，body为 `{}` 或 `{limit:20,before:上一页nextBefore}`。默认20、最大50。服务器不接受owner参数；KP也只能读自己的补记。

响应为 `{schemaVersion:1,owner,source:"ai_note",items,nextBefore}`。每项包含 `id`/`entryId`、`text`、`createdAt`（Unix秒浮点）、`sequence`、`source:"ai_note"`、`sessionId`、`requestId`、`digest`。按sequence倒序，nextBefore为正整数或null；首屏省略before。已认证账号身份变化不能取得旧身份的补记。缺少新版模块时应显示能力不可用，不应把失败显示成空日志。

模型工具：

- `room_read_action_log({kind:"events",limit:5})`：默认读事件。只接受 `kind=event`、`visibility=private`、`data.ownerAccountId` 与会话owner相同的记录；旧数据缺owner不返回。按 `data.recordedAt`（Unix秒）排序，分页在发送时冻结集合内进行。每条读入记录后续仍复验所有者和内容摘要。
- `room_read_action_log({kind:"notes",limit:5})`：读本人AI补记。不能以补记代替实际行动结果。
- `room_append_action_log({text:"AI 提醒：下次先核对自己的行动记录。"})`：每个原请求最多追加一条，1–4000字符。响应 `status=appended`、`deduplicated`、`entry` 和 `evidence`。同正文重试返回原记录，不同正文为 `OWNER_LOG_CONFLICT`。房间最多10000条，达到上限明确失败，不覆盖旧记录。

严格PL模式中，读事件返回 `items[*].evidenceId`，追加返回 `evidence[*].evidenceId`。最终回答必须为 `{"kind":"known","evidence":[实际发出的ID],"next":"none"}`，不能再添加text字段。服务器转义原文、转写选中记录并区分“本人行动日志”和“AI 补记（不是执行回执）”。此通道不开放通用PL数据查询；原有个人知识服务与private外发授权继续有效。

## 验证结果

| 证据 | 结果 | 覆盖 |
| --- | --- | --- |
| [targeted.xml](targeted.xml) | 46通过，0失败，约20.6秒 | 最终源码的本人日志、知识模式和数据查询专项 |
| [regression.xml](regression.xml) | 832通过，0失败，528.9秒 | AI模块非UI回归；包含首次新增日志用例与一次Edge UUID验收 |

完整回归启动后补充了AI停用/取消写入检查、事件时间排序与两项故障/分页用例；最终46项专项覆盖这些末次差量，未重复执行全部832项。没有调用真实DeepSeek或其他外部模型服务；模型交互通过确定性桩与Mock HTTP验证。存在一条环境已有的Starlette/httpx弃用提示，不影响本次测试。

验证包括：两个玩家与KP互相隔离；伪造owner/非法分页被拒绝；无认证和缺CSRF拒绝；事件无需导入知识库即可经专用通道读取，但跨账号和旧缺owner事件不返回；原始事件再归属后停止输出；发送后新事件不污染冻结分页；会话删除/归属变化、策略、授权身份、private外发与AI停用时不追加；请求取消后不追加；同请求重复与四线程并发只入库一条；提交前故障不留下记录；落盘后回执丢失可重试恢复；重启保留原记录；通用仓库提交/事务拒绝删除旧补记；严格PL完成“读→追加→证据回答”；宿主角色数值不变。

AiClient已有 `crypto.getRandomValues` UUID实现，无直接 `crypto.randomUUID` 调用。本次没有修改客户端实现；真实Edge中将randomUUID设为undefined，1000个UUID满足v4格式且互异，AiClient.aiCommand发送成功。

最初专项出现测试夹具兼容问题：访问策略必填字段、原先限定为两个工具的断言。按新接口同步夹具后通过，没有删除授权负例。包侧实际WebRTC日志合并由协作会话单独联验；本报告不将尚未收到的包侧结果算作已通过。

## 重跑与限制

```powershell
engineering/.venv/Scripts/python.exe -X utf8 -B -m pytest engineering/ai/tests/test_owner_log.py engineering/ai/tests/test_known_runtime.py engineering/ai/tests/test_data_queries.py -q -p no:cacheprovider --junitxml=engineering/acceptance/ai-owner-log/targeted.xml
$files = rg --files engineering/ai/tests -g 'test_*.py' | Where-Object { $_ -notmatch '_ui\.py$|test_ui\.py$|test_chat_interaction\.py$' }
engineering/.venv/Scripts/python.exe -X utf8 -B -m pytest @files -q -p no:cacheprovider --junitxml=engineering/acceptance/ai-owner-log/regression.xml
```

测试使用匿名临时房间；UUID用例需系统Edge和Playwright。模型追加是持久副作用，之后模型超时或回答失败不会撤回已记录的补记，可查本人日志并按原请求恢复。新人工消息属于新请求；它不会被全局按文本去重。AI补记为模型文字，明确标识来源，不保证叙述真实，不能作为执行依据。旧包未提供ownerAccountId时必须升级适配器才能读原始事件。
