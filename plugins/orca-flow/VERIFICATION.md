# 验证记录

历史结果只适用于注明的版本和场景。

## 打包与宿主发现

- 0.0.1：Codex CLI 0.172.0 在空白的临时 `CODEX_HOME` 下添加本地市场后，`codex plugin list` 列出 `orca-flow@coachpo`；`codex plugin add orca-flow@coachpo` 安装到 `plugins/cache/coachpo/orca-flow/0.0.1/`，缓存包含 `plugin.json`、`README.md`、`LICENSE` 和 `skills/flow/` 下的 `SKILL.md`、`roles.jsonc`、`agents/openai.yaml`。`plugin.json` 与 `.agents/plugins/marketplace.json` 可解析。

- 0.0.1 从 GitHub `main` 安装后，在 Orca 的 Codex 聊天里发送不带初稿的 `$orca-flow:flow`：会话记录显示注入的技能是 `orca-flow:flow`，路径指向插件缓存里的 `skills/flow/SKILL.md`；编排者检查主 checkout 的 `.agent-work/` 后回复没有可恢复的运行并请求初稿，`.agent-work/` 里其他任务的目录未被改动。

## 端到端试跑

以下试跑用的是登记为插件之前、放在 `~/.agents/skills/flow` 的版本（调用名 `$flow`，状态目录在 `.git/flow/`），目标仓库是一个本地项目，编排者为 Orca 1.4.284 中的 Codex `gpt-6.2-sol`（high），worker 按默认 `roles.jsonc` 派发。

- **快速通道（只改文档的需求）：** 完整走到第 7 步。润色和调查由 Pi worker 完成；审批前仓库未改动；获批后编排者在独立 worktree 的 `flow/<短名>` 分支上提交一次；新派的 Codex 验证者只拿到候选 diff 和验收条件，结论“通过”；取得合并授权后快进合并到本地 `main`，未推送。
- **完整流程（新增只读 CLI 命令的需求）：** 走到第 6 步。补跑了完整测试基线；拆为两个阶段，各由实施者提交、新验证者验证通过；`xhigh` 审查者发现阻塞问题后交回实施者修复；与基线逐项对比回归。用户中途撤回快速通道、拒绝新增依赖，编排者都按规则停下并记录原话。此后编排者和一名验证者的回合被 Codex 的安全分类器中止（需求涉及锁与 WAL 文件处理），流程未能继续，停止规则的触发、受阻回退、第 6 步汇总和第 7 步合并没有走到。

## 未验证

- 当前版本的状态目录布局（`.agent-work/flow-<运行编号>/`、`progress.md`、`evidence/`）和 `~/.agents/flow/roles.jsonc` 用户覆盖，尚未端到端试跑。
