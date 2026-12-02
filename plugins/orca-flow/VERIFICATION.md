# 验证记录

历史结果只适用于注明的版本和场景。

## 打包与宿主发现

- 0.0.1：Codex CLI 0.172.0 在空白的临时 `CODEX_HOME` 下添加本地市场后，`codex plugin list` 列出 `orca-flow@coachpo`；`codex plugin add orca-flow@coachpo` 安装到 `plugins/cache/coachpo/orca-flow/0.0.1/`，缓存包含 `plugin.json`、`README.md`、`LICENSE` 和 `skills/flow/` 下的 `SKILL.md`、`roles.jsonc`、`agents/openai.yaml`。`plugin.json` 与 `.agents/plugins/marketplace.json` 可解析。

- 0.0.1 从 GitHub `main` 安装后，在 Orca 的 Codex 聊天里发送不带初稿的 `$orca-flow:flow`：会话记录显示注入的技能是 `orca-flow:flow`，路径指向插件缓存里的 `skills/flow/SKILL.md`；编排者检查主 checkout 的 `.agent-work/` 后回复没有可恢复的运行并请求初稿，`.agent-work/` 里其他任务的目录未被改动。

- 0.0.2 的“先确认在 Orca 里”检查：`orca orchestration run-current --json` 在 Orca 的 Codex 聊天里输出 `{"ok":true,"result":{"runId":null}}`，在 Orca 之外的 shell 里输出 `no_active_sender_terminal`。从 GitHub `main` 安装 0.0.2 后，在一个临时 Git 仓库用 `codex exec` 调用 `$orca-flow:flow <初稿>`，检查返回 `runtime_access_denied`（Codex 沙箱阻止连接 Orca），技能随即停下并说明要在 Orca 里调用，仓库里没有新增 `.agent-work` 或其他改动。在 Orca 的 Codex 聊天里不带初稿调用时，检查通过，之后才去找未完成的运行并请求初稿。

## 端到端试跑

以下试跑用的是登记为插件之前、放在 `~/.agents/skills/flow` 的版本（调用名 `$flow`，状态目录在 `.git/flow/`），目标仓库是一个本地项目，编排者为 Orca 1.4.284 中的 Codex `gpt-6.2-sol`（high），worker 按默认 `roles.jsonc` 派发。

- **快速通道（只改文档的需求）：** 完整走到第 7 步。润色和调查由 Pi worker 完成；审批前仓库未改动；获批后编排者在独立 worktree 的 `flow/<短名>` 分支上提交一次；新派的 Codex 验证者只拿到候选 diff 和验收条件，结论“通过”；取得合并授权后快进合并到本地 `main`，未推送。
- **完整流程（新增只读 CLI 命令的需求）：** 走到第 6 步。补跑了完整测试基线；拆为两个阶段，各由实施者提交、新验证者验证通过；`xhigh` 审查者发现阻塞问题后交回实施者修复；与基线逐项对比回归。用户中途撤回快速通道、拒绝新增依赖，编排者都按规则停下并记录原话。此后编排者和一名验证者的回合被 Codex 的安全分类器中止（需求涉及锁与 WAL 文件处理），流程未能继续，停止规则的触发、受阻回退、第 6 步汇总和第 7 步合并没有走到。

## 未验证

- 0.0.3 的接待员：在任意 Codex 聊天里调用后，能否按 `orchestrator` 配置开出编排者聊天、新聊天能否按 `编排 <状态目录>` 进入编排者角色并从第 1 步开始，以及“继续”时用 `orca agent show` 判断旧编排者聊天是否还开着，都尚未在 Orca 中端到端试跑。已核实的前提：`orca agent launch --model gpt-6.2-sol --effort high` 开出的 Codex 聊天在会话记录里是 high；launch 回执的 `sessionId` 可直接传给 `orca agent show`，聊天关闭后 `places` 为空。

- 当前版本的状态目录布局（`.agent-work/flow-<运行编号>/`、`progress.md`、`evidence/`）和 `~/.agents/flow/roles.jsonc` 用户覆盖，尚未端到端试跑。
