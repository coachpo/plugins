# Repo Craft

七项可分别使用的技能，面向 Codex 与 Claude Code；两个宿主读取同一份 `skills/` 目录。插件附带只读会话脚本、文档片段模板和一个只读调研子代理，不注册服务、钩子或凭据。

## 安装与调用

Codex：

```sh
codex plugin marketplace add coachpo/plugins --ref main
codex plugin add repo-craft@coachpo
```

Claude Code：

```sh
claude plugin marketplace add coachpo/plugins@main
claude plugin install repo-craft@coachpo
```

安装或更新后，新建 Codex 对话或 Claude Code 会话以加载技能。Codex 使用 `$repo-craft:<技能名>`，Claude Code 使用 `/repo-craft:<技能名>`。

要安装本地源码，在**包含本插件源码的市场仓库根目录**用 `codex plugin marketplace add ./` 或 `claude plugin marketplace add ./` 替换对应的第一条命令，再执行第二条。市场已有同名来源时，先核对来源是否指向包含本插件的版本，勿把尚未发布的本地代码当作远程版本。

打包上，根目录的 `plugin.json` 采用 [Codex 支持的根清单与技能发现机制](https://developers.openai.com/plugins/build/plugins)，`.claude-plugin/plugin.json` 是 Claude Code 的清单；两份清单的名称、版本和描述保持一致。

## 调用示例

| 技能 | 可以这样请求 |
| --- | --- |
| `polish-prompt` | `$repo-craft:polish-prompt 把这段初稿改成可交接的任务：“只读排查重试为何失效。”` |
| `polish-prompt` | `$repo-craft:polish-prompt 润色初稿：把 client 和 worker 的 oldFetch 调用迁到 request。取消与超时行为不能变。worker 适配器名字等我定，其他部分先做。只做本地修改。` |
| `review-fix-goal` | `$repo-craft:review-fix-goal 审查并修复 feature/retry，按 docs/spec.md 验收，最多两轮。` |
| `investigate-repo` | `$repo-craft:investigate-repo 分别查明导入与导出走哪个入口，给出直接证据。` |
| `normalize-and-simplify` | `$repo-craft:normalize-and-simplify 只读评估整个仓库的归一化精简机会。哪些规则在多处维护，哪些差异必须保留？` |
| `normalize-and-simplify` | `/repo-craft:normalize-and-simplify 直接精简本地和 CI 的重复构建步骤，保留各自的检查和产物，修改后验证。` |
| `extract-project-memory` | `$repo-craft:extract-project-memory 盘点本项目的历史会话，包含归档和需求附件。分别报告项目文档和各级 AGENTS.md 候选，先不写入。` |
| `extract-project-memory` | `/repo-craft:extract-project-memory 从最近一个月的会话中找出升级和恢复经验，把已核实且仍适用的步骤补进运维文档。` |
| `maintain-docs-and-rules` | `$repo-craft:maintain-docs-and-rules 初始化固定文档结构和项目规则，只在验证要求不同的模块下写局部规则。` |
| `constraint-manager` | `$repo-craft:constraint-manager 盘点这个项目的约束候选，先不写入。` |

## 调用策略与边界

各技能的行为、边界和授权规则以各自的 `SKILL.md` 为准：[`polish-prompt`](skills/polish-prompt/SKILL.md)、[`review-fix-goal`](skills/review-fix-goal/SKILL.md)、[`investigate-repo`](skills/investigate-repo/SKILL.md)、[`normalize-and-simplify`](skills/normalize-and-simplify/SKILL.md)、[`extract-project-memory`](skills/extract-project-memory/SKILL.md)、[`maintain-docs-and-rules`](skills/maintain-docs-and-rules/SKILL.md)、[`constraint-manager`](skills/constraint-manager/SKILL.md)。技能不授予额外操作权限。本节只写技能正文之外的宿主差异和选用说明。

- **调用控制**：`polish-prompt` 和 `review-fix-goal` 在两个宿主都只接受主动调用。Codex 使用 `agents/openai.yaml` 的 `policy.allow_implicit_invocation: false`，Claude Code 使用 `SKILL.md` 的 `disable-model-invocation: true`；后者不替代前者。两个宿主的调用控制分别见 [Codex 技能配置](https://learn.chatgpt.com/docs/build-skills#optional-metadata)与 [Claude Code 技能配置](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill)。
- **选择技能**：已有初稿，或只需把对话中的决定整理成提示词，用 `polish-prompt`。它不查仓库，直接在技能名后写初稿即可，无需 `goal` 前缀。需要先只读核实仓库、固定审查基线和验证入口，再生成审查与修复任务，用 `review-fix-goal`。两者都不代为执行。
- **发送任务**：两个宿主都能生成可复制的任务正文。短任务直接发送即可；多阶段任务可在 Codex 选用 GPT-6.3 Astra，确认 [Persistent](https://learn.chatgpt.com/docs/long-running-work) 已开启，再把代码块内容作为普通消息发送。桌面端可选 ∞；[支持该模式的 Codex CLI](https://github.com/openai/codex/pull/67314) 可先单独输入 `/goal`。模式开启后无需另选推理强度。涉及仓库时使用对应的工作树。
- **独立审查**：执行 `review-fix-goal` 生成的任务时，首轮审查和每批修复后的复核都需要新建不继承主会话历史的只读子代理。主代理负责核实发现、修复和验证。无法独立审查时，主代理自审不能替代这一验收条件。
- **并行调查**：Claude Code 中文件搜索使用只有读取和搜索工具的插件子代理 `repo-craft:repo-researcher`；其他宿主使用默认 subagent，只读在那里只是提示词约束。
- **工程归一化精简**：只查入口和调用关系用 `investigate-repo`；要判断哪些职责可以合并，或直接消除重复并验证行为等价，用 `normalize-and-simplify`。只整理文档结构和项目规则用 `maintain-docs-and-rules`。
- **项目记忆**：`extract-project-memory` 默认同时筛选项目文档和各级 `AGENTS.md`，分别报告，只写获准的内容。已给出决定、只需归位时用 `maintain-docs-and-rules`。两端都能用 Python 3.9+ 标准库读取本地历史，Codex 压缩日志需要带 `compression.zstd` 的 Python 3.14+。Claude Code 本地记录包含仍留存的归档会话，但不能总是区分归档状态。宿主接口、分段与附件、不可见范围见[会话取材](skills/extract-project-memory/references/history.md)。
- **模板**：`maintain-docs-and-rules` 的模板见[根 AGENTS.md](skills/maintain-docs-and-rules/references/AGENTS.template.md)、[CONTRIBUTING.md](skills/maintain-docs-and-rules/references/CONTRIBUTING.template.md) 和[模板合并规则](skills/maintain-docs-and-rules/references/template-merge.md)。

[验证记录](VERIFICATION.md)给出验证方法、已验证的行为和未验证的范围。

## 许可证

Repo Craft 按 [MIT](LICENSE) 许可证发布。
