---
name: flow
description: 用户主动调用时，在 Orca 里按“润色、调查、审批、规划、分阶段实施与独立验证、整体审查、合并”的流程处理一项开发需求。接待的聊天按 roles.jsonc 新开编排者聊天，编排者派 worker，流程状态落盘到 .agent-work。
---

# 开发需求流程

只接受用户对本技能的主动调用。调用参数是需求初稿，可以只有一句话，也可以是几段初步想法；也可以为空或是“继续”。

**先确认在 Orca 里。** 每次被调用，在做任何其他事（包括读配置、找运行、建目录）之前，运行 `"${ORCA_CLI_COMMAND:-orca}" orchestration run-current --json`。这条命令只显示当前绑定的 Run，不改任何东西。输出 `"ok":true`（`runId` 为 null 也算）才继续。命令不存在、输出 `"ok":false`（在 Orca 之外是 `no_active_sender_terminal`，Orca 没在运行是 `runtime_unavailable`）或无法解析时，立即停下，告诉用户：本技能要在 Orca 的 Codex 聊天里调用，且 Orca 要在运行；附上错误码，不建目录、不派 worker、不做别的。

调用本技能即授权按本流程新开编排者聊天、派发 worker、写流程状态目录、在用户批准后建 worktree 和分支并在分支上提交。合并到本地 main 只凭用户对那一次合并的明确授权。任何步骤都不推送到远程。

## 接待与编排

调用参数的第一个词单独是 `编排`、第二个词是一个已存在的状态目录绝对路径（主 checkout 下的 `.agent-work/flow-<运行编号>/`，里面有 `progress.md`）时，你是**编排者**，按“编排者”一节做事。其他情况你是**接待员**。是哪个角色只看调用参数，不看本聊天用的模型或推理强度。

**接待员**只负责开出编排者聊天，不分析初稿、不调查、不派 worker、不改仓库：

1. 读角色配置并按“角色与模型”校验全部八项，有问题就停下报告。
2. 确定运行：
   - 参数是初稿：按“流程状态”建状态目录，把参数原文一字不改地写入 `request/original.md`，写初始 `progress.md`（`Goal` 指向原稿，`Now` 写“待编排者接手”，`Next` 写“编排者从第 1 步开始”）。
   - 参数为空或是“继续”：列出主 checkout 下 `.agent-work/flow-*/progress.md` 中未完成的运行。没有就请用户提供初稿后结束；不止一个就列出来请用户选，等答复；选定的那个就是本次的状态目录。
3. `progress.md` 记有编排者聊天的 Orca 会话 ID 时，先运行 `orca agent show <会话 ID> --json`：`places` 不为空，说明那个聊天还开着，告诉用户回到那里继续，不再开新的。
4. 用 `orchestrator` 配置开编排者聊天：

   ```text
   orca agent launch --agent <agent> --model <model> --effort <effort> --worktree path:<主 checkout 绝对路径> --focus --prompt '$orca-flow:flow 编排 <状态目录绝对路径>' --json
   ```

   `"ok":true` 时把回执里 `result.outcome.sessionId` 记进 `progress.md` 的 `Now`，告诉用户：编排者聊天已用哪个 agent、模型和强度开出，状态目录在哪里，之后的审批和授权都在那个聊天里答复，本聊天到此结束。失败时报告错误码；回执给出 `--retry-launch` 时只按它重试，不重新发起启动。

**编排者**是接待员按配置开出的聊天。你负责整个流程，掌握全部调查上下文，核实并综合调查结论，准备审批材料，规划阶段，编写阶段提示词，调度其他角色，维护验证台账。除快速通道外不亲自实施，也不自行判定验证是否通过。开始时按“恢复”读状态：`Now` 写着待编排者接手时从第 1 步开始，否则从记录的位置继续。原稿以 `request/original.md` 为准。不再开新的编排者聊天。

## 角色与模型

角色配置：`~/.agents/flow/roles.jsonc` 存在时用它（用户覆盖），否则用本技能目录下的 `roles.jsonc`（插件默认值）。用户覆盖文件整份取代默认值，不逐项合并；接待员开编排者前、编排者派发前都读它，开始运行时告诉用户用的是哪一份。两份都是去掉 `//` 注释后的 JSON，按角色取 `agent`、`model`、`effort`：

| 角色 | 配置键 |
| --- | --- |
| 编排者 | `orchestrator`（接待员用它开编排者聊天） |
| 润色者 | `polisher` |
| 调查员 | `researcher` |
| 测试执行 | `testRunner` |
| 实施者 | `implementer`；纯机械性阶段经阶段计划写明理由后改用 `implementerLight` |
| 验证者 | `verifier` |
| 审查者 | `reviewer` |

开始流程前校验配置：八个键都在，每项都有 `agent`、`model`、`effort`；`agent` 出现在 `orca agent installed` 的输出里；`agent` 为 `pi` 时，`model` 写作 `<provider>/<id>`，`effort` 必须是该模型支持的思考级别：在 `~/.pi/agent/models.json`（自定义提供方）和 `~/.pi/agent/models-store.json`（内置提供方目录）里找到该 provider 下 id 相同的模型条目，它的 `thinkingLevelMap` 中值为 null 或缺失的级别不可用；两个文件都找不到时，用 `pi --list-models <id>` 确认该 provider 下有这个模型，仍无法核实级别就停下报告。任何一项不满足就停下，告诉用户哪一项有问题，不自行换模型。

`effort` 是默认值。规划阶段时可按难度调整实施者的强度，并把理由写进阶段计划：`low` 方法明确、需要核对的假设很少；`medium` 多个有界步骤、验证常规；`high` 复杂的跨模块因果、相互竞争的假设或微妙的边界；`xhigh` 相互作用的约束、需要把多个相互依赖的发现连起来；`max` 多个相互依赖的困难判断。Pi 只能取它支持的级别。

## 流程状态

状态目录是主 checkout 下的 `.agent-work/flow-<运行编号>/`。主 checkout 是 `git rev-parse --path-format=absolute --git-common-dir` 所指目录的上一级；运行编号是 `YYYYMMDD-HHMM-<英文短名>`。项目 `AGENTS.md` 对交接目录或格式另有约定时，按项目的约定。建目录前在主 checkout 运行 `git check-ignore -q .agent-work/`：未被忽略时，把 `.agent-work/` 加进 `<git 公共目录>/info/exclude`，不改 `.gitignore`。这些文件不算修改仓库。开始运行时把状态目录的绝对路径告诉用户；worker 在别的 worktree 里，spec 里一律写绝对路径。

| 位置 | 内容 |
| --- | --- |
| `progress.md` | 唯一的当前快照，格式见下 |
| `request/` | `original.md` 原稿原文；`polished.md` 润色稿；`approval.md` 提交审批的材料和用户的每个决定（引用原话） |
| `research/` | 调查员报告；`findings.md` 你核实后的结论、证据和方案取舍 |
| `plan/` | `plan.md` 阶段计划；`prompts/` 各阶段提示词和全部 worker spec |
| `reports/` | 实施报告（只是声明，不算证据）；`summary.md` 第 6 步汇总 |
| `evidence/` | `ledger.md` 验证台账；`baseline.md` 测试基线；验证者、审查者、测试执行的报告 |

`progress.md` 每次整份覆盖，不追加历史，在阶段交接、重要验证完成、阻塞变化和每次派发或收回 worker 时更新。字段依次为：

1. `Goal`：需求目标、已确认的范围和验收标准，指向 `request/` 里的原稿、润色稿和审批记录。
2. `Done`：已完成的事项和已成立的验收结论，每行一项，逐项引用支撑它的 `evidence/` 文件；最后一项引用最近一次验证。最近一次检查不替代此前支撑其他结论的证据。
3. `Now`：编排者聊天的 Orca 会话 ID（接待员写入，每次覆盖都保留）、当前步骤、基线提交、分支与 worktree 路径、在途 worker 的 Dispatch ID、未提交的改动、阻塞和待核实的状态。
4. `Next`：一个可执行的下一步，以及执行前须满足的条件；被阻塞时写明解除阻塞的最小动作。
5. `Decisions`：每行一项，只记录会影响后续判断的决定及其关键前提，用户的决定指向 `request/approval.md`。

`evidence/` 里每条验证记录写清实际命令、工作目录、退出码、支撑结论所需的输出，以及影响结果适用性的工作树、配置或外部状态。命令和输出里的密钥用占位符替换，省略无关的敏感数据；不保存全量日志，测试只留通过与失败计数、失败用例和第一行报错。

**恢复。** 上下文被压缩、会话中断或被 Orca 唤醒却不确定进度时，先读 `progress.md` 和它引用的证据，再核对当前各 worktree、`git status`、相关差异和在途 worker 的实际状态（`orca orchestration worker-show`）。以用户的指令和 `request/approval.md` 确定目标和授权，以仓库和环境确定实际状态；快照和历史命令都不构成新的授权。上次操作可能已生效但结果不明时，先用只读方式核实，不直接重放。快照过时就修正。找不到当前运行时，列出主 checkout 下 `.agent-work/flow-*/progress.md` 中未完成的运行。`.agent-work/` 里不属于本次运行的目录只报告，不修改或删除。

## 派发 worker

先加载 `orchestration` 技能，按其中协调者的做法派发、结束回合、处理唤醒、提问和失败。每个 worker 用一次：

```text
orca orchestration worker-start --environment local --spec-file <spec 文件> --worktree <worktree> --agent <agent> --model <model> --effort <effort> --task-title "flow <运行编号>: <角色> <阶段>" --json
```

- spec 文件写在 `plan/prompts/` 下，不写进仓库。核对回执里生效的模型和强度，与请求不符就告诉用户。
- 第 3 步批准之前 worktree 一律用 `current`，worker 只读；批准之后用实施 worktree 的 `path:<绝对路径>`。
- 每个 spec 末尾都附交付要求：把完整报告写入指定的绝对路径（实施者写 `reports/`，验证者、审查者、测试执行写 `evidence/`，并按上面的验证记录格式），写完再发 worker_done，并用 `--report-path` 指向它；除报告和本任务明确允许的文件外不写文件；不派子代理或其他 worker。
- 收到 worker_done 后，必须完整运行 `orca orchestration worker-read --dispatch <id> --source transcript`（不用 head、tail 截取），核对它实际运行的命令有没有越出授权；结论以报告文件全文为准。worker-read 会截断长消息，worker 的最终聊天回答也晚于 worker_done，都不能代替报告文件。报告不存在或为空时，按 worker 未完成处理。
- 同时在途的 worker 不超过 4 个。验证者和审查者每次都派新的 worker，不向旧 worker 发后续任务。
- 写进 spec 的路径和事实先核实：路径用 `ls` 确认，规则和约定从实际文件里读。拿不准的写成让 worker 自己检查的事项。
- 现在的权限下 worker 能直接写主 checkout 的 `.agent-work`。若以后 worker 改在 Codex 的 workspace-write 沙箱里运行、写不进别的 worktree，改让它写进自己 worktree 的 `.agent-work/`，再由你收进状态目录。

## 流程

1. **润色需求。** 初稿只有一句话时跳过此步。否则派润色者：只改善措辞、结构和可读性，保留原意、明确约束和已有授权；未提及的功能、约束或验收要求不要补入；仍有歧义的地方保留原样。润色稿写入 `request/polished.md`。润色稿只作辅助，后续各步始终同时带上原稿；两者不一致时以原稿为准。

2. **调查。** 把要核对的问题拆成互不依赖的方向，并行派调查员核对本地项目：现有实现、调用方和验证入口，只返回带出处（`路径:行号` 或网址）的事实，报告写入 `research/`。只有涉及外部 API、依赖版本或框架行为时才让调查员查网络资料，优先查与项目版本匹配的官方资料。另派测试执行，运行一次项目完整测试套件，按验证记录格式把命令、工作目录、退出码、通过与失败计数、失败用例和第一行报错写入 `evidence/`；它不修复任何东西。你据此写 `evidence/baseline.md`。调查员的结论在你核实前只算线索：亲自打开关键出处复核后再写进 `research/findings.md`。在 `findings.md` 里说明需求是否合理、有哪些可行方案、各方案的主要取舍、哪些问题必须由用户决定，把发现和建议与需求本身分开。若已能预判走快速通道，可以不跑完整测试套件基线。

3. **提交审批。** 把原稿和润色稿并列，连同调查结论、证据、测试基线、建议方案和待决问题一起交给用户，同时写入 `request/approval.md`。润色稿经用户随方案一起确认后，才算已确认的需求。改动预计只需几次工具调用时，注明建议走快速通道。然后结束回合等用户答复。在用户明确批准实施前，不修改代码和仓库状态；对未解决且会影响实施的问题，先等用户决定。把用户的决定原话记入 `request/approval.md`。

4. **规划阶段。** 获批后用 `orca worktree create --name <短名> --branch flow/<短名> --base-branch <基线提交所在分支> --parent-worktree current --json` 建独立 worktree 和新分支，把路径和基线提交记入 `progress.md`。把实施拆成一个或多个阶段，在 `plan/plan.md` 写明各自的范围、依赖、交付物、可观察的验收条件、指派的实施者和强度。验收条件包括至少一项真实运行验证：说明用什么工具（命令行、`curl`、Orca 内置浏览器 `orca tab` 等）、怎样操作、看到什么结果算通过。改动没有可运行的界面时，写明理由，改用测试和其他可观察的结果验收。为每个阶段写一份可独立执行的提示词，放在 `plan/prompts/`，内容包括原稿、已确认的需求、已批准的决定及理由（包括未选方案被否决的原因）、相关证据、约束、worktree 路径、验收命令和真实运行验证方法。

5. **分阶段实施。** 阶段按依赖顺序在同一个 worktree 里依次进行。实施者按阶段提示词实施并自测，在分支上为该阶段单独提交，报告写入 `reports/<阶段>-impl-<n>.md`：实际改动、验证命令与结果、真实运行验证的证据、未验证项或具体阻塞。实施报告只是声明，不算通过。

   每个阶段结束后派新的验证者独立验证。先把该阶段的 diff（`git diff <阶段起点>..<阶段提交>`）存成 `plan/prompts/` 下的文件，spec 里只给验收条件、约束和这个 diff 文件，并写明不读状态目录里的其他文件。验证者在 worktree 里重跑验收命令、执行真实运行验证、不改源码，给出“通过”或“不通过”及证据，报告写入 `evidence/<阶段>-verify-<n>.md`。你把结论记入 `evidence/ledger.md`：阶段、第几次验证、Dispatch ID、结论、失败特征、证据路径。不通过时把具体失败交回该阶段的实施者修复（`orca orchestration send --to dispatch:<实施者 Dispatch ID>`，附失败证据和新的报告路径 `reports/<阶段>-impl-<n+1>.md`），再派新的验证者复验。

   停止规则：
   - 失败特征是失败的检查加第一行报错，去掉临时路径、时间戳、进程号等易变值。
   - 每次失败原因不同时，继续修复。
   - 同一失败特征在连续两次验证中重复出现，说明某个条件持续得不到满足，停止该阶段。

   受阻处理：
   - 停止的阶段标记为受阻，依赖它的阶段同样受阻。
   - 若发现需要改变已批准的范围或关键决定，受影响的部分同样标记为受阻，记录问题和证据，不自行决定。
   - 先完成所有不依赖受阻部分的阶段。受阻部分未通过验证的改动在分支上用 `git revert` 回退，不进入候选合并。
   - 受阻事项和需要用户决定的问题，在第 6 步汇总时统一汇报。

6. **整体审查与测试。** 派审查者做整体代码审查，只给它原稿、已确认的需求、已批准的决定和完整 diff 文件，报告写入 `evidence/review-<n>.md`。派新的验证者对照已确认的需求，在真实界面上做一次整体运行验证。派测试执行在 worktree 里运行完整测试套件，由你与基线对比：新增的失败算作阻塞，基线中已有的失败单独列出。处理审查、运行验证和测试发现的问题，并由新的验证者复验受影响的行为。修复若超出已批准的范围，按受阻处理。审查与修复同样适用第 5 步的停止规则。最后在 `reports/summary.md` 汇总并交给用户：各阶段产物、验证台账、审查结论、测试结果、各受阻事项（含失败记录、各次尝试的改动和证据）、需要用户决定的问题，以及未验证的事项。

7. **合并。** 审查和测试通过后，把候选改动及其验证结果交给用户确认；存在受阻事项时，明确说明这是部分交付以及缺了什么。只有取得用户对这次具体合并的明确授权，才在主 checkout 把分支合并到本地 main，并用 `git merge-base --is-ancestor <分支提交> main` 确认本地 main 已包含预期改动；主 checkout 有会被合并改动覆盖的未提交改动或发生冲突时，停下报告，不清理、不覆盖。不推送到远程。尚无合并授权时，交付状态写为待合并。

   **合并后清理。** 确认本地 main 已包含预期改动后，列出可清理的内容并请用户选择：实施 worktree 及其分支、状态目录。只清理用户明确同意的项，并把用户原话记入 `request/approval.md`。worktree 和分支用 `orca worktree rm --worktree path:<worktree 绝对路径> --delete-branch` 删除，不加 `--force`；回执没有确认分支已删除时，用 `git branch -d flow/<短名>` 补删，不用 `-D`。worktree 里有未提交的改动、或 Git 拒绝删除分支时，停下报告，不强制清理。状态目录最后删：删之前把 `reports/summary.md` 的要点交给用户，确认交接不依赖将被删除的证据路径；若有值得写进项目正式文档的长期结论，列给用户决定，不自行写入。保留状态目录时，把清理结果记入 `progress.md`。未合并、部分交付或存在受阻事项时，不提议清理。

**快速通道。** 须经用户在第 3 步批准。第 4 到第 6 步合并为一步：你直接在独立 worktree 的新分支上实施，不拆阶段、不另写提示词，只运行覆盖受影响行为的针对性检查，结果按验证记录格式写入 `evidence/`；改动有可运行界面时，加做一项真实运行验证。完成后派验证者核对 diff 和检查结果，适用第 5 步的停止规则。第 3 步的审批和第 7 步的合并授权照常保留，流程状态照常落盘。
