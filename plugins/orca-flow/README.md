# Orca Flow

在 [Orca](https://orca.dev) 里编排一项开发需求，Codex 和 Claude Code 都能发起：按需润色需求、并行调查、跑测试基线、交你审批，再在独立 worktree 分阶段实施，每个阶段由新的验证者独立验证，最后整体审查、与基线对比，合并到本地 `main` 前再取得你的授权。技能 `flow` 面向能可靠完成长任务的模型；只能用长任务表现不佳的弱模型时，用[弱模型版 `flow-lite`](#弱模型版-flow-lite)。两个技能都只能主动调用。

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

这个聊天只当接待员：它校验角色配置，建好状态目录并原样存下初稿，然后按配置里的 `orchestrator` 新开一个编排者聊天，并把自己的标签页改名为“接待员 · <运行短名> · 已交接”；编排者聊天开始时改名为“📮 答复 · <运行短名>”，各 worker 的标签页以角色开头（如“验证者 · <运行短名> · 阶段 2 第 1 次”）。运行短名是运行编号里日期时间后面的英文短名。之后的审批和授权只在编排者聊天里答复才生效；发在接待员聊天里的，接待员不会转交。Orca 没有关闭聊天的命令，接待员聊天要你自己关掉。初稿可以只有一句话，也可以是几段想法。不带参数调用只列出未完成的运行，不会接手任何一个。要接手，发送 `$orca-flow:flow 继续 <运行编号>`（Claude Code 里用 `/orca-flow:flow`）；只写“继续”时，只有一个未完成的运行才直接接手，有多个就列出来让你指定。接手时，那个运行的编排者聊天还开着就让你回到那里，否则新开一个编排者聊天从状态快照恢复。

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

## 弱模型版 flow-lite

`flow-lite` 面向只能使用长任务表现不佳的模型的情况，默认所有会话都用 Pi + `deepseek/deepseek-flash`。审批和合并的关口与 `flow` 相同，区别在会话组织：

- **短会话：** 你调用的那个聊天是根聊天，只做接待和中继，不做判断。流程的每一步由一个新派的编排 worker 完成：读状态文件，决定这一步做什么，派出工作、检查或测试 worker，记账后结束。每个会话只拿原稿、决定记录、本任务说明和相关证据。
- **小需求直通：** 新做一个自包含的产物或只改少数几个文件、不改现有接口、不引入新依赖时，第 2 步只调查一次仓库现状就起草决定记录，跳过核实、方案和比较，并建议快速通道；审批时答复“按常规流程调查”可改走完整调查。常规调查中，核实只对影响结论的错误要求重查。
- **决定由你定死：** 第 3 步除了方案，还要确认决定记录和验收条件清单；第 4 步再确认单元清单和先写好的验收测试，此后验收测试就是裁判，实施会话不能改。
- **小单元：** 实施拆成一个会话就能完成的单元，同一时间只有一个实施会话写代码；每个单元由新的验证会话独立验证。失败不就地修，由新会话带着失败记录重做；失败过或较难的单元在临时 worktree 里并行尝试，只取通过的那次。同一单元连续三次不通过就拆小，拆不动的交你决定。
- **审查分视角：** 五个审查会话各管一个视角（需求符合度、决定一致性、测试有效性、集成一致性、代码质量），审查意见先由新的核实会话确认属实才修。

### 安装与调用

Pi 不读 Codex 或 Claude Code 的插件缓存，通过本仓库的 Pi 包安装：

```sh
pi install git:github.com/coachpo/plugins
```

包里只有 `flow-lite` 这一个技能，更新用 `pi update --extensions`。在 Orca 里打开目标仓库的 Pi 聊天，发送：

```text
/skill:flow-lite <需求初稿>
```

根聊天会把自己改名为“📮 答复 · <运行短名>”，之后所有审批、确认和授权都在这个聊天里答复；编排 worker 标为“编排 #<序号> · <运行短名>”，其他会话以会话名开头（如“调查 · <运行短名> · q1”）。不带参数调用只列出未完成的运行，不会接手任何一个；要接手，发送 `/skill:flow-lite 继续 <运行编号>`。只写“继续”时，只有一个未完成的运行才直接接手，有多个就列出来让你指定。那个运行的根聊天还开着时，会让你回到那里，不会两个聊天同时推进。装了本插件的 Codex 和 Claude Code 也能分别用 `$orca-flow:flow-lite`、`/orca-flow:flow-lite` 调用，worker 照样按配置派给 Pi。

### 会话与模型

| 会话类别 | 配置键 | 默认 |
| --- | --- | --- |
| 编排会话（每一步一个） | `orchestrator` | Pi，`deepseek/deepseek-flash`，`high` |
| 工作会话：润色、调查、综合、方案、比较、起草、规划、编写测试 | `worker` | 同上，`high` |
| 实施会话 | `implementer` | 同上，`max` |
| 检查会话：核实、计划审查、验证、集成检查、审查、意见核实 | `checker` | 同上，`max` |
| 测试执行 | `testRunner` | 同上，`low` |

默认值在 [`skills/flow-lite/roles.jsonc`](skills/flow-lite/roles.jsonc)。要改，复制到 `~/.agents/flow-lite/roles.jsonc` 再修改，这个文件存在时整份取代默认值。有其他系列的模型可用时，把 `checker` 换成与 `implementer` 不同系列的模型。

### 状态与规则

流程状态写在主 checkout 的 `.agent-work/flow-lite-<运行编号>/`：原稿和润色稿、每个调查问题一份笔记、决定记录、验收条件清单、单元清单、验证台账和各会话报告，格式见 [`references/state.md`](skills/flow-lite/references/state.md)。编排会话的动作表、停止规则和受阻处理见 [`references/orchestrator.md`](skills/flow-lite/references/orchestrator.md)，各类会话的任务模板在 [`references/sessions/`](skills/flow-lite/references/sessions)。
