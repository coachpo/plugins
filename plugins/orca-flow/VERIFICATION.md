# 验证记录

历史结果只适用于注明的版本和场景。

## 打包与宿主发现

- 0.0.1：Codex CLI 0.172.0 在空白的临时 `CODEX_HOME` 下添加本地市场后，`codex plugin list` 列出 `orca-flow@coachpo`；`codex plugin add orca-flow@coachpo` 安装到 `plugins/cache/coachpo/orca-flow/0.0.1/`，缓存包含 `plugin.json`、`README.md`、`LICENSE` 和 `skills/flow/` 下的 `SKILL.md`、`roles.jsonc`、`agents/openai.yaml`。`plugin.json` 与 `.agents/plugins/marketplace.json` 可解析。

- 0.0.1 从 GitHub `main` 安装后，在 Orca 的 Codex 聊天里发送不带初稿的 `$orca-flow:flow`：会话记录显示注入的技能是 `orca-flow:flow`，路径指向插件缓存里的 `skills/flow/SKILL.md`；编排者检查主 checkout 的 `.agent-work/` 后回复没有可恢复的运行并请求初稿，`.agent-work/` 里其他任务的目录未被改动。

- 0.0.2 的“先确认在 Orca 里”检查：`orca orchestration run-current --json` 在 Orca 的 Codex 聊天里输出 `{"ok":true,"result":{"runId":null}}`，在 Orca 之外的 shell 里输出 `no_active_sender_terminal`。从 GitHub `main` 安装 0.0.2 后，在一个临时 Git 仓库用 `codex exec` 调用 `$orca-flow:flow <初稿>`，检查返回 `runtime_access_denied`（Codex 沙箱阻止连接 Orca），技能随即停下并说明要在 Orca 里调用，仓库里没有新增 `.agent-work` 或其他改动。在 Orca 的 Codex 聊天里不带初稿调用时，检查通过，之后才去找未完成的运行并请求初稿。

- 0.0.8 的 Claude Code 打包：`claude plugin validate plugins/orca-flow` 和在仓库根运行的 `claude plugin validate .` 均输出 `✔ Validation passed`；两份插件清单的名称、版本和描述相同。Codex CLI 0.172.0 在空白的临时 `CODEX_HOME` 下添加本地市场后，`codex plugin list` 仍列出 `orca-flow@coachpo`。Claude Code 2.1.332 以 `--plugin-dir` 加载插件源码后，斜杠命令列表含 `orca-flow:flow`；在 Orca 之外的临时 Git 仓库里调用 `/orca-flow:flow <初稿>`，检查返回 `no_active_sender_terminal`，技能停下并提示要在 Orca 的 Codex 或 Claude 聊天里调用，仓库没有新增 `.agent-work` 或其他改动。

## 端到端试跑

以下试跑用的是登记为插件之前、放在 `~/.agents/skills/flow` 的版本（调用名 `$flow`，状态目录在 `.git/flow/`），目标仓库是一个本地项目，编排者为 Orca 1.4.284 中的 Codex `gpt-6.2-sol`（high），worker 按默认 `roles.jsonc` 派发。

- **快速通道（只改文档的需求）：** 完整走到第 7 步。润色和调查由 Pi worker 完成；审批前仓库未改动；获批后编排者在独立 worktree 的 `flow/<短名>` 分支上提交一次；新派的 Codex 验证者只拿到候选 diff 和验收条件，结论“通过”；取得合并授权后快进合并到本地 `main`，未推送。
- **完整流程（新增只读 CLI 命令的需求）：** 走到第 6 步。补跑了完整测试基线；拆为两个阶段，各由实施者提交、新验证者验证通过；`xhigh` 审查者发现阻塞问题后交回实施者修复；与基线逐项对比回归。用户中途撤回快速通道、拒绝新增依赖，编排者都按规则停下并记录原话。此后编排者和一名验证者的回合被 Codex 的安全分类器中止（需求涉及锁与 WAL 文件处理），流程未能继续，停止规则的触发、受阻回退、第 6 步汇总和第 7 步合并没有走到。

## 接待员

- 0.0.3 从 GitHub `main` 安装后，在 Orca 1.4.284 的 Codex 聊天里对一个本地项目调用 `$orca-flow:flow <一句话初稿>`：接待员确认在 Orca 里、读默认 `roles.jsonc` 并校验八项配置，建 `.agent-work/flow-<运行编号>/`，`request/original.md` 与初稿逐字一致，随后运行 `orca agent launch --agent codex --model gpt-6.2-sol --effort high … --prompt '$orca-flow:flow 编排 <状态目录>'`，把回执的 `sessionId` 写进 `progress.md` 后结束，没有分析初稿或派 worker。新聊天的会话记录是 `gpt-6.2-sol` / `high`，按 `编排` 进入编排者角色，跳过润色，派出两名 Pi 调查员。
- 在指定 `--effort low` 的 Codex 聊天里调用 `$orca-flow:flow 继续`：接待员读到该运行的会话 ID，`orca agent show` 的 `places` 不为空，回复回到仍开着的编排者聊天，没有新开编排者聊天。
- 这次试跑里接待员聊天本身也是 high（Orca 当时的 Codex 默认值），编排者聊天的 high 来自 launch 命令显式传入的 `orchestrator` 配置。0.0.3 的编排者重写 `progress.md` 时保留了会话 ID，但技能未明确要求；0.0.4 把它写进 `Now` 字段的要求，这一改动本身未再试跑。
- 0.0.5 从 GitHub `main` 安装后，在指定 `--effort low` 的 Codex 聊天里调用 `$orca-flow:flow 继续`，对应运行停在第 7 步、原编排者聊天已关闭（`orca agent show` 的 `places` 为空）：接待员新开编排者聊天，会话记录是 `gpt-6.2-sol` / `high`，新会话 ID 写进了 `progress.md`；接待员随后用 `orca chat rename` 把自己的标签页改名为“已交接 → 编排 <运行编号>”。新编排者从快照恢复到第 7 步，重新核对候选差异后等待合并授权，没有合并。
- Orca 1.4.284 的 CLI 关不掉聊天标签页：对结构化聊天，`orca terminal close --terminal <handle> --tab` 用 launch 回执的 `handle` 和 `orca agent list` 的 `paneKey` 都返回 `terminal_handle_stale`，`orca terminal list` 不列出聊天，`orca chat` 只有 `rename`。
- 上述试跑在主 checkout 的 `.agent-work/flow-<运行编号>/` 下生成了 `progress.md`、`request/original.md`、`plan/prompts/` 和 `evidence/` 里的派发回执，覆盖到第 2 步。
- 0.0.8 从 GitHub `main` 安装到 Claude Code 后，在 Orca 的 Claude 聊天里发送 `/orca-flow:flow`：技能从 Claude 插件缓存加载，检查返回 `{"ok":true,…}`；接待员开 Codex 编排者时用的前缀是 `$`，编排者收到的第一条消息是 `$orca-flow:flow 编排 <状态目录>`。另在 Orca 的 Claude 聊天里运行 `orca chat rename --name … --json`，回执 `"applied": true`，标签名随之改变。
- 0.0.11 从 GitHub `main` 安装后，在主 checkout 的 `.agent-work/` 里放一个标明为测试的未完成运行（只有 `progress.md` 和 `request/original.md`，没有编排者会话 ID），再分别在 Orca 的 Claude 聊天发送 `/orca-flow:flow`、在 Codex 聊天发送 `$orca-flow:flow`，都不带参数：两边都从各自的插件缓存加载 0.0.11，检查通过后只列出这个运行（运行编号、Goal、当前步骤），按本聊天的调用方式提示 `继续 <运行编号>` 或带初稿重新调用，没有运行 `orca agent launch`，该运行的 `progress.md` 未变。0.0.8 试跑中同样不带参数的调用直接接手了仓库里唯一一个别人未完成的运行，0.0.11 的规则针对的就是这种情况。`继续 <运行编号>` 和只写“继续”的接手路径尚未在 0.0.11 上试跑。

## flow-lite

- 机制探针（写技能之前，Orca 1.4.284，Pi 1.6.1，全部会话为 Pi + `deepseek/deepseek-flash`）：Orca 的 Pi 聊天里运行 `orca orchestration run-current --json` 输出 `{"ok":true,"result":{"runId":null}}`，与 Codex 聊天相同。一个 Pi 根聊天用 `orca orchestration worker-start --agent pi` 派出 Pi 中层 worker，中层再派出 Pi 底层 worker；底层的 worker_done 唤醒了中层，中层读底层报告后发自己的 worker_done，又唤醒了根聊天，三层都按报告文件交接，约 3 分钟，没有改动仓库。根聊天中继、每一步一个编排 worker 的结构依赖的就是这两点。

- 0.0.12 在 Orca 的 Pi 聊天里对一个本地项目调用 `/skill:flow-lite <初稿>`（运行到第 2 步时观察）：根聊天建了状态目录，把 `ORCA_AGENT_SESSION_ID` 记进 `progress.md`；编排 #1 判断跳过润色、交回报告，但没有更新 `progress.md`（仍是“步骤 1 待开始”）、没有写 `evidence/ledger.md`；编排 #2 靠读上一份报告接上，拆出 6 个调查问题，派出 3 个调查会话和 1 个基线测试。这一漏记账的情况促成了 0.0.15 的恢复自检。随后读到的编排 #2 报告说明了原因：记账时整份覆盖 `progress.md` 被 Pi 的 `pi-automode` 拦下，理由是“本次要求只写 `reports/orchestrator-2.md`，未对该文件作出明确的有界授权”；它的 4 个会话都成功，报告和台账都已落盘，运行停在“等待用户”请求授权。0.0.16 因此在根聊天派编排 worker 的 spec 里写明有界授权，并要求编排会话在每个会话的 spec 里逐个列出获准写入的路径。

- 0.0.16 从 GitHub `main` 经 Pi 包安装（`pi-automode` 已卸载），在 Orca 的 Pi 聊天里对一个本地项目调用 `/skill:flow-lite <只改文档的初稿>`，走到第 3 步：
  - 编排 #1 判定跳过润色，整份重写 `progress.md`，`Done`、`Now`、`Next`、`Decisions` 都写全并记下跳过理由。随后 Orca 重启，根聊天关闭；在新的 Pi 聊天里发 `/skill:flow-lite 继续 <运行编号>`，新根聊天确认原根聊天已不在任何地方打开后接手，把 `Now` 里的根聊天 ID 换成自己的，编排序号从 #2 接着编。
  - 编排 #2 到 #11 依次完成 S2a 到 S3，每一步都覆盖了 `progress.md` 并在 `evidence/ledger.md` 记账，台账 21 行与各编排报告列出的 Dispatch ID 一致；没有出现需要自检补记的不一致，自检的补记分支未被触发。
  - 共 32 个 Pi 会话（11 个编排、21 个工作和检查），用时约 42 分钟。核实发现 q1、q2、q4 有错，各重派一次调查并第二次核实；q2 第二次仍有 1 条不成立，编排会话按规则在 `questions.md` 把 q2 标为“未核实”，综合会话把那一条列为线索、未当事实使用。方案会话 3 个，比较会话推荐其一，起草会话写出 `decisions.md`（草案）和 7 条验收条件，并建议快速通道。
  - 根聊天标题为 `📮 答复 · <运行短名>`，32 个会话的 Orca 任务标题全部以中文会话名开头（如 `编排 #4 · …`、`核实 · … · q2 第 2 次`、`测试执行 · … · 基线`）。
  - 第 3 步审批材料写入 `request/approval.md`，状态为“等待用户”；整个过程主 checkout 无改动，没有建 worktree。

- 0.0.16 对一个只有空提交的仓库调用 `/skill:flow-lite <一句话初稿：做一个 SVG 动画 HTML，不要测试>`，运行约 24 分钟时观察：编排 #1 跳过润色，编排 #2 拆出 3 个调查问题（仓库现状、本机截图工具、SVG 动画规范与浏览器支持，调查笔记分别有 20、26、36 条事实）并以空仓库为由不跑基线；编排 #3 的核实对三份笔记都判“有错”，三题全部重查再核实，已交回的 q1、q2 第二次仍判“有错”。q1 第一次的错是笔记统计了 `.agent-work/` 里的文件，之后流程又往里写了文件；q1 第二次的错是一条全局忽略规则，核实会话自己写明不影响交付路径结论。重查后的笔记更长（q2 从 13KB 到 22KB，q3 从 11KB 到 27KB）。这时共派出 15 个 Pi 会话，仍在第 2 步。0.0.17 因此加了小需求直通、核实结论分“影响结论”与“不影响结论”，并要求调查笔记不统计 `.agent-work/`、不列全量清单。

- 同一次运行约 33 分钟时观察（编排 #5 起已换成 0.0.17 的 Pi 包，S2a 已过，小需求直通不适用）：编排 #3 到 #5 依次完成 S2c、S2d 加 S2e、S2f，共派出 22 个 Pi 会话；每个编排会话的自检都通过，派发前后主 checkout 均无改动。编排 #4 在一个会话里连续做了综合和方案两个动作，并在报告里写明“本次会话连续执行了两个动作”；台账的“编排序号”一列被填成了行号 1 到 17。0.0.18 因此写明动作表里的 `Next` 留给下一个编排会话，并规定这一列填派出会话的编排序号。
- 同一次运行约 3 小时时观察（第 3 步等用户答复约 2 小时；编排 #8 起已是 0.0.18 的 Pi 包）：用户答复“批准走快速通道”后，编排 #6 到 #9 依次各做一个动作（S2g、S3、S3r、F1），只改文字的 S3r 也没有接着建 worktree；台账第 19 行的编排序号写的是 9，与派出它的 `orchestrator-9.md` 一致。F1 建了实施 worktree，实施会话在 `flow-lite/<短名>` 分支上提交了 295 行的 `index.html`，主 checkout 无改动。起草会话不知道实施会在分支上提交：AC1 要求 `git status --porcelain` 恰好输出一行 `?? index.html`，AC12、AC14 的 `file://` 地址指向主 checkout，待决问题里还问用户“是否纳入版本控制”；编排 #9 只能把这几处怎么判定交给验证会话。综合结论和方案也把文件当作只放进工作区。0.0.19 因此在综合、方案、起草模板里写明实施在分支上提交、合并另行授权，并规定验收条件在实施 worktree 的仓库根目录用相对路径判定，改了哪些文件用 `git diff --name-status <基线分支>...HEAD` 判定。

## 会话标题

- 写技能之前：Orca 1.4.284 的 `orca agent list` 显示 worker 标签页标题就是 `--task-title`，聊天标题由 Orca 按第一条消息自动起名。在 Orca 的 Codex 聊天（`gpt-6.2-sol`）和 Pi 聊天（`deepseek/deepseek-flash`）里，各自一开始就运行 `orca chat rename --name '编排者 · rename-test-<agent> · 在此答复'`：Codex 聊天 5 秒时标题已是新名，Pi 聊天 5 秒时仍显示初稿开头、20 秒时变为新名，两者到 90 秒都没有被自动起名覆盖。

## 未验证

- 0.0.19 的起草前提（不问是否入库，验收条件用相对路径和 `git diff --name-status <基线分支>...HEAD` 判定）尚未试跑。
- 0.0.17 的小需求直通（S2a 只派一个仓库现状调查、跳到 S2g，审批时“按常规流程调查”退回 S2a）和核实分级（只有“有错且影响结论”才重查）尚未试跑。
- 0.0.16 的有界授权在开着 `pi-automode` 时是否放行：上面的试跑都是在卸载 `pi-automode` 之后做的，没有覆盖这一点。
- 0.0.15 的编排会话自检：根聊天在 spec 里给出上一份编排报告已试跑；发现不一致时以报告为准补记的分支尚未被触发。
- 0.0.14 的会话标题在 flow 里（编排者聊天改名、worker 以角色开头）尚未在完整运行里试跑；flow-lite 的已试跑，见上。
- 0.0.12 的 `flow-lite` 接手规则：原根聊天已关闭时 `继续 <运行编号>` 接手已试跑，见上；不带参数只列出未完成的运行、根聊天还开着时让用户回到那里，尚未试跑。
- 0.0.9 的 `flow-lite`：Pi 包安装、`/skill:flow-lite` 调用和第 1 到第 3 步已试跑，见上；第 4 步起的动作表、会话模板、停止规则和临时尝试 worktree 的处理，尚未端到端试跑。

- 0.0.8 把 `orchestrator` 配成 `claude` 时，用 `/orca-flow:flow 编排 …` 开出 Claude 编排者并跑完流程，尚未试跑。
- 0.0.7 的跳过润色：初稿已写清目标、范围或约束、验收要求且结构清楚时，编排者是否跳过润色、在 `Decisions` 记下理由并在审批时说明，尚未试跑。
- 0.0.6 的合并后清理：请用户决定是否删状态目录的那条消息先给出汇总要点、证据依赖和长期结论，尚未试跑。0.0.5 试跑中编排者在请用户选择时只报告了合并结果，用户同意后即删除状态目录；删除只限该运行目录，`.agent-work/` 里其他任务的目录未被改动。
- 0.0.5 的“交接后不转交审批”：用户在已交接的接待员聊天里发审批时接待员是否只提示去编排者聊天，以及编排者是否拒绝采信别处转来的决定，尚未试跑。0.0.3 试跑中用户的批准发到了接待员聊天，当时的接待员用 `orca orchestration send` 转交，编排者用 `orca agent read` 核对原话后执行，0.0.5 的规则针对的就是这种情况。
- `.agent-work` 状态目录布局在第 2 步之后的使用（审批记录、阶段计划、验证台账、汇总）和 `~/.agents/flow/roles.jsonc` 用户覆盖，尚未端到端试跑。
