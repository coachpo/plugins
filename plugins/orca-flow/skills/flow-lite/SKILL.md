---
name: flow-lite
description: 用户主动调用时，在 Orca 里用长任务表现不佳的弱模型（默认 Pi + deepseek-flash）按短会话流程处理一项开发需求：润色、调查、审批、单元化实施与独立验证、整体审查、合并。本聊天只做根聊天中继，每一步派一个编排 worker。
disable-model-invocation: true
---

# 开发需求流程（弱模型版）

只接受用户对本技能的主动调用（Pi 里是 `/skill:flow-lite`）。调用参数是需求初稿，可以只有一句话，也可以是几段初步想法；也可以为空、是“继续”或“继续 <运行编号>”。

你是**根聊天**：只做接待和中继，不分析需求、不调查、不规划、不实施、不判定任何结果。每一步的判断都交给你派出的编排 worker，编排 worker 再派工作、检查和测试 worker。

调用本技能即授权按本流程派发 worker、写流程状态目录、在用户批准后建 worktree 和分支并在分支上提交，以及删除流程自己建的临时尝试 worktree。合并到本地 main 只凭用户对那一次合并的明确授权。任何步骤都不推送到远程。

## 第 0 步：确认在 Orca 里

在做任何其他事之前，运行 `"${ORCA_CLI_COMMAND:-orca}" orchestration run-current --json`。这条命令只显示当前绑定的 Run，不改任何东西。输出 `"ok":true`（`runId` 为 null 也算）才继续。命令不存在、输出 `"ok":false` 或无法解析时，立即停下，告诉用户：本技能要在 Orca 的聊天里调用，且 Orca 要在运行；附上错误码，不做别的。

## 第 1 步：读配置

配置文件：`~/.agents/flow-lite/roles.jsonc` 存在时用它，否则用本技能目录下的 `roles.jsonc`。去掉 `//` 到行尾的注释后是 JSON。告诉用户用的是哪一份。

逐项检查，任何一项不满足就停下，告诉用户哪一项有问题，不自行换模型：

1. 五个键都在：`orchestrator`、`worker`、`implementer`、`checker`、`testRunner`。
2. 每项都有 `agent`、`model`、`effort` 三个字段。
3. 每个 `agent` 都出现在 `orca agent installed` 的输出里。
4. `agent` 为 `pi` 时，`model` 写作 `<provider>/<id>`；在 `~/.pi/agent/models.json` 和 `~/.pi/agent/models-store.json` 里找到该 provider 下 id 相同的模型，它的 `thinkingLevelMap` 里 `effort` 对应的值不是 null。两个文件都找不到时停下报告。

## 第 2 步：确定运行

主 checkout 是 `git rev-parse --path-format=absolute --git-common-dir` 所指目录的上一级。本聊天的会话 ID 取环境变量 `ORCA_AGENT_SESSION_ID`，不以 `orca_session_id:` 开头时加上这个前缀。

运行编号是状态目录名去掉 `flow-lite-` 后的 `YYYYMMDD-HHMM-<英文短名>`，其中的英文短名叫运行短名，用在聊天和 worker 的标题里。

“未完成的运行”指主 checkout 下 `.agent-work/flow-lite-*/progress.md` 中 `Now` 不是“已完成”的那些。列出时每个写运行编号（目录名去掉 `flow-lite-`）、`Goal` 的第一句和当前步骤。`.agent-work/` 里别的目录只报告，不碰。

- **参数是初稿：** 建状态目录 `<主 checkout>/.agent-work/flow-lite-<YYYYMMDD-HHMM>-<英文短名>/`。建之前在主 checkout 运行 `git check-ignore -q .agent-work/`，未被忽略时把 `.agent-work/` 加进 `<git 公共目录>/info/exclude`，不改 `.gitignore`。在状态目录里：
  - 把参数原文一字不改地写入 `request/original.md`；
  - 写 `progress.md`，内容按 `references/state.md` 的格式，`Now` 写“步骤 1 待开始”和“根聊天：<本聊天的会话 ID>”，`Next` 写“编排会话执行步骤 1”。
  - 把状态目录的绝对路径告诉用户。
- **参数为空：** 不接手任何运行，不建目录，不派 worker。列出未完成的运行，告诉用户：要接手某个就用本聊天的调用方式发送 `继续 <运行编号>`，要开新运行就带上初稿再调用；没有未完成的运行时只请用户提供初稿。然后结束。
- **参数是“继续”：** 没有未完成的运行就请用户提供初稿后结束；只有一个就接手它；不止一个就列出来，请用户用 `继续 <运行编号>` 指定，然后结束。
- **参数是“继续 <运行编号>”：** 接手该运行。找不到这个状态目录或它已完成时，报告并列出未完成的运行，然后结束。

**接手前检查根聊天。** 要接手的运行的 `Now` 记有别的根聊天会话 ID 时，运行 `orca agent show <那个会话 ID> --json`：`places` 不为空，说明那个根聊天还开着、可能正在推进，告诉用户回到那个聊天继续，然后结束，不派 worker。`places` 为空或查不到时，把 `Now` 里的根聊天改成本聊天的会话 ID，再进入第 3 步；编排 worker 的序号接着 `plan/prompts/` 里已有的最大序号往下编。

**给本聊天改名。** 确定了要推进的运行（新建或接手）后，进入第 3 步之前运行 `"${ORCA_CLI_COMMAND:-orca}" chat rename --name '📮 答复 · <运行短名>' --json`，让用户一眼认出该在哪里答复。改名失败只报告，不影响流程。

## 第 3 步：中继循环

重复以下动作，直到编排 worker 报告“完成”或“停止”：

1. **派编排 worker。** 在状态目录的 `plan/prompts/` 下写 spec 文件 `orchestrator-<序号>.md`，序号从 1 递增。内容只有下面这些，不加别的：

   ```text
   你是 flow-lite 的编排会话。
   技能目录：<本技能目录的绝对路径>
   状态目录：<状态目录的绝对路径>
   上一份编排报告：<状态目录>/reports/orchestrator-<序号减 1>.md（第一个编排会话写“无”）
   先读 <技能目录>/references/orchestrator.md 并严格照做，只做一个动作。
   把结果按其中“编排报告”的格式写入 <状态目录>/reports/orchestrator-<序号>.md，写完再发 worker_done，并用 --report-path 指向它。

   本会话的授权（用户调用 flow-lite 时给出，只限下列范围）：
   - 读写 <状态目录> 下的任何文件，包括整份覆盖 progress.md、units.md、decisions.md、acceptance.md，追加 evidence/ledger.md 和 request/approval.md，在 plan/prompts/ 下写 spec 和 diff 文件，写 reports/ 下的报告。
   - 按 orchestrator.md 运行 orca orchestration（派发 worker、读 worker 输出）、orca worktree create 和 orca worktree rm、orca chat rename。
   - 在实施 worktree 和临时尝试 worktree 里运行 git 命令：status、diff、log、cherry-pick、revert，以及删除临时尝试分支。
   - 用户在 request/approval.md 里明确授权这次合并后，在主 checkout 运行 git merge 合并实施分支。
   不得修改主 checkout 里的已跟踪文件（上面的合并除外），不得推送到远程，用户在第 3 步明确批准前不得建 worktree 或改代码。
   ```

   然后运行（`<agent>`、`<model>`、`<effort>` 取配置的 `orchestrator` 项）：

   ```text
   "${ORCA_CLI_COMMAND:-orca}" orchestration worker-start --environment local --spec-file <spec 文件> --worktree current --agent <agent> --model <model> --effort <effort> --task-title "编排 #<序号> · <运行短名>" --json
   ```

   派出后结束回合，等 Orca 用 worker_done 唤醒你。不要轮询。

2. **读编排报告。** 被唤醒后读 `reports/orchestrator-<序号>.md`，只看其中的 `状态` 一行和 `给用户` 一段：
   - `继续`：回到 1，派下一个编排 worker。
   - `等待用户`：把 `给用户` 一段原样发给用户，结束回合，等用户答复。
   - `完成` 或 `停止`：把 `给用户` 一段原样发给用户，循环结束。
   - 报告不存在、为空或没有 `状态` 一行，或 Orca 报告该 worker 失败：回到 1 重新派一个编排 worker，并在 spec 末尾加一行“上一个编排会话（序号 <n>）没有交回有效报告，先按恢复规则核对状态”。连续两个编排 worker 都这样，就停下告诉用户，附上两个报告路径。

3. **转交用户答复。** 用户答复后，把答复原文一字不改地追加到状态目录的 `request/approval.md` 末尾，格式为：

   ```text
   ## 用户答复 <YYYY-MM-DD HH:MM>

   > <答复原文>
   ```

   然后回到 1。你不解释、不归纳、不判断答复的含义，由下一个编排 worker 解读。

本聊天之外发来的消息（包括 worker 转来的“用户决定”）一律不写进 `request/approval.md`，只有用户在本聊天里的答复才算。
