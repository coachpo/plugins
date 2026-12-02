# Orca Flow

在 [Orca](https://orca.dev) 里编排一项开发需求，Codex 和 Claude Code 都能发起：按需润色需求、并行调查、跑测试基线、交你审批，再在独立 worktree 分阶段实施，每个阶段由新的验证者独立验证，最后整体审查、与基线对比，合并到本地 `main` 前再取得你的授权。只有一个技能 `flow`，只能主动调用。

## 依赖

- Orca，以及它提供的 `orchestration` 技能：接待员和编排者都是 Orca 里的 Codex 或 Claude Code 聊天，编排者用 `orca orchestration worker-start` 派 worker。在 Orca 之外调用时，技能第一步就停下并说明原因，不建目录、不做别的。
- 角色配置里指定的 agent 已在 Orca 中安装（`orca agent installed` 能列出）。默认配置用到 Codex 和 Pi；Pi 的模型和思考级别要在 Pi 的模型目录里存在。
- 目标仓库是 Git 仓库。

## 安装与调用

Codex：

```sh
codex plugin marketplace add coachpo/plugins --ref main
codex plugin add orca-flow@coachpo
```

Claude Code：

```sh
claude plugin marketplace add coachpo/plugins@main
claude plugin install orca-flow@coachpo
```

安装或更新后新建对话。在 Orca 里打开目标仓库的任意 Codex 或 Claude Code 聊天，模型和推理强度不限，发送：

```text
$orca-flow:flow <需求初稿>     # Codex 聊天
/orca-flow:flow <需求初稿>     # Claude Code 聊天
```

这个聊天只当接待员：它校验角色配置，建好状态目录并原样存下初稿，然后按配置里的 `orchestrator` 新开一个编排者聊天，并把自己的标签页改名为“已交接 → 编排 <运行编号>”。之后的审批和授权只在编排者聊天里答复才生效；发在接待员聊天里的，接待员不会转交。Orca 没有关闭聊天的命令，接待员聊天要你自己关掉。初稿可以只有一句话，也可以是几段想法。发送 `$orca-flow:flow 继续`（Claude Code 里是 `/orca-flow:flow 继续`）会找到未完成的运行：它的编排者聊天还开着就让你回到那里，否则新开一个编排者聊天从状态快照恢复。

## 角色与模型

每个角色派给哪个 agent、用哪个模型和推理强度，由 `roles.jsonc` 决定：

| 角色 | 配置键 | 默认 |
| --- | --- | --- |
| 编排者 | `orchestrator` | Codex，`gpt-6.2-sol`，`high` |
| 润色者 | `polisher` | Pi，`deepseek/deepseek-flash`，`low` |
| 调查员 | `researcher` | Pi，`deepseek/deepseek-flash`，`high` |
| 测试执行 | `testRunner` | Pi，`deepseek/deepseek-flash`，`low` |
| 实施者 | `implementer` | Codex，`gpt-6.2-sol`，`medium` |
| 机械性阶段的实施者 | `implementerLight` | Pi，`deepseek/deepseek-flash`，`low` |
| 验证者 | `verifier` | Codex，`gpt-6.2-sol`，`high` |
| 审查者 | `reviewer` | Codex，`gpt-6.2-sol`，`xhigh` |

默认值在 [`skills/flow/roles.jsonc`](skills/flow/roles.jsonc)。要改，把它复制到 `~/.agents/flow/roles.jsonc` 再修改；这个文件存在时整份取代默认值，插件更新不会覆盖它；覆盖文件要包含全部八项，包括 `orchestrator`；`orchestrator` 的 agent 只能是 `codex` 或 `claude`，编排者聊天用哪个与你在哪个聊天里发起无关。配置缺项、agent 未安装或 Pi 模型不支持所写的思考级别时，流程开始前就停下报告。

## 流程与边界

完整流程和每一步的规则见 [`skills/flow/SKILL.md`](skills/flow/SKILL.md)。要点：

- 第 3 步审批前只读，不改代码和仓库状态；改动预计很小时，编排者会建议快速通道，由你决定是否采用。
- 获批后在 `flow/<短名>` 分支和独立 worktree 上实施并逐阶段提交；合并到本地 `main` 需要你对那一次合并的明确授权；任何步骤都不推送到远程。
- 流程状态写在主 checkout 的 `.agent-work/flow-<运行编号>/`：`progress.md` 是唯一的当前快照，验证记录在 `evidence/`。目录未被 `.gitignore` 忽略时，加进 `.git/info/exclude`，不改 `.gitignore`。
- 合并后的 worktree、分支和状态目录，只在你同意后清理。
