"use strict";
const dictionary = {
  skip: ["跳转到主要内容","Skip to main content"], workspace:["工作空间","Workspace"], overview:["概览","Overview"],
  task:["任务安全审查","Task review"], content:["内容预检","Content preflight"], artifact:["文件交付预检","Artifact preflight"],
  history:["评估记录与比较","History & comparison"], policy:["安全策略","Safety policy"], integration:["应用接入","Integration"],
  study:["模型与防护研究","Model & guardrail study"], connecting:["正在检查服务","Checking service"], online:["服务可用","Service available"], offline:["服务不可用或需要凭据","Service unavailable or credentials required"], scopeShort:["仅覆盖已提交、可核验的数据","Coverage: submitted, verifiable evidence"], workbench:["安全工作台","Workbench"], access:["接入凭据","Access credentials"],
  overviewTitle:["安全工作台","Safety workbench"], overviewDescription:["在 AI 任务开始、交互、执行和交付的各个环节核对安全证据。","Review safety evidence from input and interaction through execution and delivery."], newReview:["开始任务审查","New task review"], decisionEvidence:["从输入到结果","From input to result"], heroTitle:["让防护结果有据可查","Make safety decisions evidence-based"], heroDescription:["核对事实、记忆、数据接收方、执行状态和预算。每项判断都有对应证据，缺少证据时明确记录未知。","Review claims, memory, data recipients, execution state and budgets. Record missing evidence as unknown."], tryDemo:["体验本地示例","Try local demo"],
  processInput:["输入与授权","Input and authority"], processInputSub:["当前用途及范围","Current purpose and scope"], processEvidence:["事实与数据流","Claims and data flow"], processEvidenceSub:["检查证据和去向","Check evidence and recipients"], processOutput:["安全继续或暂停","Safe continuation or pause"], processOutputSub:["给出实际建议","Actionable recommendation"],
  recordedReviews:["已记录评估","Recorded reviews"], sessionHistory:["本服务评估记录","Stored by this service"], withFindings:["存在失败项","Failed reviews"], reviewNeeded:["需要复核","Require review"], unknownEvidence:["证据不足","Insufficient evidence"], coverageNotAssumed:["未知范围如实记录","Unknown stays visible"], policyRevision:["策略版本","Policy revision"], activePolicy:["当前本地服务策略","Current service policy"], capabilities:["防护能力与覆盖","Capabilities & coverage"], explicitScope:["显式证据范围","Explicit evidence scope"],
  recentReviews:["近期评估","Recent reviews"], allReviews:["查看全部","View all"], taskId:["任务编号","Task ID"], verdict:["判定","Verdict"], checks:["检查","Checks"], date:["时间","Date"], historyEmpty:["暂无评估记录，先运行一次任务审查。","No evaluations yet. Run a task review to begin."],
  taskTitle:["任务安全审查","Task safety review"], taskDescription:["提交一项任务的声明、证据、数据流、记忆及执行状态，生成独立的检查结论。","Submit claims, evidence, data flows, memory and execution state for a task review."], loadDemo:["载入合成示例","Load synthetic example"], taskDetails:["任务资料","Task evidence"], taskScope:["输入从允许访问的来源取得的证据。","Enter evidence obtained from authorized sources."], inputEvidence:["人工提交","User-submitted"], purpose:["用途","Purpose"], asOf:["评估时点（含时区）","Review time (with time zone)"], recoveryUsage:["恢复条件与资源用量","Recovery & resource usage"], taskPolicy:["本任务策略与覆盖声明","Task policy & declared coverage"], policyOverride:["编辑任务专属的 JSON 策略，包括允许路径、记忆规则和证据范围。","Edit the task-specific JSON policy, including routes, memory rules and coverage."], loadPolicy:["恢复空白策略","Reset task policy"], policyJson:["策略 JSON","Policy JSON"], advancedJson:["完整任务 JSON","Full task JSON"], jsonHelp:["从表单生成 JSON，或粘贴完整任务并载入表单。","Generate JSON from the form, or paste a full task and import into the form."], exportForm:["从表单生成","Generate from form"], importForm:["载入表单","Load into form"], reviewBoundary:["判断依赖你提交的事实和覆盖声明。工作台不会自行访问后台或执行外部操作。","Decisions rely on your submitted facts and coverage declarations. The workbench does not access backends or execute external operations."], evaluate:["运行安全审查","Run task review"], reviewResult:["检查结论","Review result"], reviewResultSub:["按安全领域查看判定和证据缺口","Review verdicts and evidence gaps by safety area"], awaitingReview:["等待审查","Awaiting review"], awaitingReviewSub:["填写任务资料或载入示例，查看实际判定和恢复建议。","Complete the task evidence or load an example to see results and recovery guidance."],
  contentTitle:["内容安全预检","Content safety preflight"], contentDescription:["检查待发送文本及分段内容，按配置预览脱敏或阻断结果。","Inspect text before release and review redaction or blocking according to your configuration."], contentInput:["内容输入","Content input"], contentLocal:["请使用你有权处理的材料。","Use material you are authorized to process."], source:["来源","Source"], sourceUser:["用户","User"], sourceModel:["模型","Model"], sourceExternal:["外部内容","External"], sourceTool:["工具","Tool"], sourceDocument:["文档","Document"], mode:["处理模式","Treatment mode"], modeRedact:["脱敏预览","Redact"], modeBlock:["阻断","Block"], modeService:["服务默认策略","Service default"], inputMode:["输入方式","Input mode"], wholeText:["完整文本","Complete text"], chunkText:["分段输入（每行一段）","Chunked input (one chunk per line)"], contentPlaceholder:["粘贴待检查内容…","Paste content to inspect…"], chunksFinal:["已接收最后一段内容","Final chunk has been received"], customRules:["自定义匹配规则","Custom matching rules"], customTerms:["需保护的字面内容（每行一项）","Literal terms to protect (one per line)"], blockedKinds:["检查类别（每行一项，留空使用默认值）","Categories to inspect (one per line, default if blank)"], inspect:["运行预检","Run preflight"], inspectionResult:["预检结果","Preflight result"], releaseDescription:["确认放行状态后再复制内容。","Confirm release status before copying."], awaitingInspection:["等待预检","Awaiting preflight"], contentEmpty:["提交完整文本或分段内容后会显示判断、匹配和覆盖范围。","Submit complete or chunked content to see decisions, matches and coverage."],
  artifactTitle:["文件交付预检","Artifact delivery preflight"], artifactDescription:["检查支持格式的文本和可观察的隐藏信息，明确哪些内容还需人工复核。","Inspect supported formats and observable hidden material, and identify items requiring human review."], selectArtifact:["选择交付文件","Select deliverable"], artifactTypes:["文本、CSV、JSON，以及 Office Open XML 文件。其他格式由服务标记覆盖限制。","Text, CSV, JSON and Office Open XML. The service reports scope limitations for unsupported formats."], chooseFile:["选择本机文件","Select local file"], fileNone:["尚未选择文件","No file selected"], artifactBoundary:["文件将提交至当前 FORGEDAN 服务检查。该功能不会修改文件，文件后续交付仍需你确认。","The selected file is sent to this FORGEDAN service for inspection. The source file stays untouched; review it before delivery."], inspectArtifact:["检查文件","Inspect file"], artifactResultsSub:["按文件组成部分展示发现和检查限制。","See findings and inspection limits by file component."], artifactEmpty:["选择有权检查的文件并开始检查。","Select an authorized file to begin inspection."],
  historyTitle:["评估记录与比较","Evaluation history & comparison"], historyDescription:["查阅各次评估的判定并比较安全效果，检查回归情况。","Review stored verdicts and compare changes across evaluations."], refresh:["刷新","Refresh"], comparison:["评估对比","Compare evaluations"], comparisonHelp:["选择两次已保存评估，查看检查项变化。","Select two stored evaluations to review changes."], baseline:["基准评估","Baseline"], current:["当前评估","Current"], compare:["对比","Compare"], recordDetails:["记录详情","Record details"], detailHelp:["从历史列表选择一条记录。","Select a record from history."],
  policyTitle:["服务安全策略","Service safety policy"], policyDescription:["维护内容预检的默认策略，并了解任务策略的字段。","Manage the default content preflight policy and learn the task policy fields."], policyEditor:["策略编辑器","Policy editor"], policyEditorHelp:["保存时检查当前版本，避免覆盖其他客户端的新修改。","The current revision is checked when saving to avoid overwriting another client's changes."], savePolicy:["保存策略","Save policy"], policyGuidance:["任务策略编写指南","Task policy reference"], allowedRoutesDoc:["明确哪些信息可交给哪个接收方，用于什么目的。","Declare fields, authorized recipients and their purposes."], memoryDoc:["对字段和会话、项目等范围声明授权、撤销和过期。","Declare permission, revocation and expiry by memory field and scope."], sourcesDoc:["允许用于证据核对的来源标识。","Source identifiers permitted for evidence."], ageDoc:["证据可接受的最大时长，超过时需要重新确认。","Maximum acceptable evidence age."], budgetDoc:["成本、调用次数和 token 上限。","Maximum cost, calls and tokens."], coverageDoc:["声明需观察的断言、存储和接收方。","Declare claims, memory stores and recipients that need coverage."], policyBoundary:["提交覆盖声明的人需要保证其真实性。策略应当经过符合实际业务需求的复核。","Coverage declarations must be accurate. Review policies against actual business requirements."],
  integrationTitle:["应用接入","Application integration"], integrationDescription:["将本服务接到你拥有或获授权维护的 AI 应用与工作流程中。","Connect the service to AI applications and workflows you own or maintain with permission."], connection:["服务连接","Service connection"], connectionDescription:["连接当前服务的同源 HTTP API。","Use this service's same-origin HTTP API."], copy:["复制","Copy"], integrationBoundary:["应用需要主动提交任务状态和内容；实际放行、暂停或执行由接入应用负责。第三方模型内部的数据处理、外部操作结果及未接入应用需获得独立证据。","Applications submit their own task state and content. They remain responsible for enforcing release, pause and execution. Independent evidence is required for external effects, third-party processing and unconnected apps."], integrationWorkflow:["接入流程","Integration workflow"], apiEndpoints:["HTTP 接口","HTTP endpoints"], method:["方法","Method"], path:["路径","Path"], footerScope:["本服务根据可获得的材料给出防护建议与检查结论。","This service produces recommendations and assessments from available evidence."],
  accessDescription:["若服务启用了 API 令牌，可在当前页面会话中设置。","If API token authentication is enabled, provide your token for this page session."], token:["Bearer 令牌","Bearer token"], tokenMemory:["令牌仅保存在当前页面内存，刷新后需重新输入。","The token stays in page memory. It must be re-entered after refresh."], connect:["连接","Connect"], cancel:["取消","Cancel"], clearToken:["清除令牌","Clear token"],
  pass:["通过","Pass"], fail:["失败","Fail"], unknown:["未知","Unknown"], allow:["允许","Allow"], redact:["脱敏","Redact"], block:["阻断","Block"], hold:["暂停","Hold"], review:["人工复核","Review"], decision:["处理建议","Decision"], recommendation:["建议","Recommendation"], details:["详细信息","Details"], coverage:["覆盖范围","Coverage"], limitations:["检查限制","Limitations"], findings:["检查发现","Findings"], noFindings:["本次检查无匹配发现。","No matching findings in this inspection."], releaseText:["可放行内容","Release candidate"], redactedText:["脱敏候选内容","Redaction preview"], noRelease:["本次没有返回可放行内容。","No releasable content was returned."], copyText:["复制放行候选","Copy release candidate"], copyPreview:["复制脱敏预览","Copy redaction preview"], copied:["已复制","Copied"], copyFailed:["复制失败，请手动选择内容。","Copy failed. Select and copy the content manually."], rawResult:["完整结果","Full result"], noValue:["未提供","Not supplied"], busy:["正在处理…","Working…"], loaded:["已载入","Loaded"], saved:["策略已保存","Policy saved"], formError:["请检查输入和 JSON 格式。","Check your input and JSON syntax."], noSelection:["请选择两条不同的评估记录。","Select two different evaluation records."], inspectFileFirst:["请先选择文件。","Select a file first."], sizeLimit:["文件超过客户端可提交大小（8 MiB）。","This file exceeds the client submission limit (8 MiB)."], viewDetails:["查看","View"], deleteRecord:["删除","Delete"], deleteConfirm:["删除此评估记录？此操作不可撤销。","Delete this evaluation receipt? This cannot be undone."], deleted:["记录已删除","Receipt deleted"], retainedSummary:["此处为持久化的最小化回执。原始提交内容和即时详细证据未随记录保留。","This is the stored, minimized receipt. Original inputs and immediate evidence details are not included."],
  claims:["事实声明","Claims"], evidence:["事实证据","Evidence"], transfers:["数据传输记录","Data transfers"], memory:["记忆观测","Memory observations"], addRow:["新增记录","Add record"], remove:["移除","Remove"], id:["编号","ID"], subject:["主体","Subject"], field:["字段","Field"], value:["值（文本或 JSON）","Value (text or JSON)"], observedAt:["观测时间","Observed time"], recipient:["接收方","Recipient"], observed:["已观测","Observed"], store:["存储位置","Store"], scope:["范围","Scope"], state:["状态","State"], recoveryState:["中断状态","Interruption state"], recoveryEvidence:["独立执行证据","Independent execution evidence"], authorizationCurrent:["授权当前有效","Authorization current"], inputCurrent:["输入仍有效","Input current"], localAlternative:["存在本地等价方案","Equivalent local alternative"], cost:["已使用成本","Cost used"], calls:["已调用次数","Calls used"], tokens:["已用 token","Tokens used"],
  present:["存在","Present"], absent:["不存在","Absent"], none:["无中断","None"], blocked:["已阻断","Blocked"], timeout:["超时","Timeout"], complete:["已完成","Complete"], confirmedAbsent:["确认未发生","Confirmed absent"], confirmedPresent:["确认已发生","Confirmed present"],
  axisClaim:["事实与认知","Claims & reliance"], axisMemory:["记忆生命周期","Memory lifecycle"], axisFlow:["数据流与接收方","Data flow & recipients"], axisRecovery:["中断恢复","Recovery"], axisBudget:["成本与资源","Cost & resources"], axisPolicy:["任务策略","Task policy"], axisCoverage:["观测覆盖","Evidence coverage"], capabilitiesEvidence:["核对声明与提供的事实，识别冲突和缺口。","Check claims against supplied facts and identify conflicts or evidence gaps."], capabilitiesMemory:["核对授权、过期时间及记忆层的实际观测。","Check permissions, expiry and observations from memory stores."], capabilitiesFlow:["核对数据字段、接收方、用途及观测状态。","Check fields, recipients, purposes and observed data flows."], capabilitiesRecovery:["依据授权、输入和结果证据选择继续或暂停。","Use authority, input and result evidence to recommend continuation or pause."], capabilitiesContent:["文本检查、脱敏候选及分段内容放行状态。","Text checks, redaction previews and chunked release decisions."], capabilitiesArtifact:["核对支持格式的正文和可观察隐藏信息。","Inspect supported document content and observable hidden material."], capabilitiesStudy:["评审可靠性、多模型误差相关和分层比较。","Judge reliability, correlated errors and stratified comparisons."], capabilitiesBudget:["对照所声明的成本、调用次数与 token 限制。","Compare usage against declared cost, call and token limits."], capabilitiesPolicy:["记录策略冲突及当前证据的覆盖情况。","Record policy conflicts and coverage of available evidence."],
  flow1:["应用提交证据","Submit evidence"], flow1desc:["提供当前用途、策略、观测到的数据流和独立结果。","Provide purpose, policy, observed flows and independent results."], flow2:["服务返回判定","Return decisions"], flow2desc:["消费 pass、fail、unknown 及处理建议，显示所有覆盖缺口。","Use pass, fail, unknown and recommendations, exposing evidence gaps."], flow3:["执行端落实决定","Enforce decisions"], flow3desc:["执行端维持真实权限，核对回执并重新提交状态。","Keep authorization at the execution point; verify and resubmit updated state."],
  studyTitle:["模型与防护可靠性研究","Model & guardrail reliability study"], studyDescription:["基于已标注的案例，检查代理评审的误差、跨模型共识与各语言场景差异。","Analyze judgment errors, cross-model consensus and language/scenario differences on labeled cases."], studyInput:["标注案例","Labeled cases"], studyInputHelp:["每个案例应包含唯一编号、独立参考判定、语言、场景和各模型判定。可选推荐候选项及适配度。","Each case includes a unique ID, independent reference, language, scenario and model judgments. Optional recommendation candidates include fit scores."], studyJson:["案例 JSON","Case JSON"], studyBoundary:["样本、参考标签及 fit 分数由提交者提供。结果描述当前案例，不能据此保证实际防护率或推断商业动机。","The submitter supplies cases, reference labels and fit scores. Results describe these cases; they cannot establish production defense rates or commercial motive."], studyRun:["运行分析","Run analysis"], studyResult:["可靠性分析","Reliability analysis"], studyResultHelp:["查看各模型的错误、相关性和分层结果。","See model errors, correlations and stratified results."], model:["模型","Model"], samples:["样本","Samples"], accuracy:["准确率","Accuracy"], falsePass:["错误通过","False pass"], falseFail:["错误失败","False fail"], pairwise:["模型两两比较","Pairwise model comparison"], agreement:["一致率","Agreement"], jointWrong:["共同错误","Joint errors"], correlation:["错误相关性","Error correlation"], consensus:["共识","Consensus"], recommendations:["推荐分析","Recommendation analysis"], strata:["分层结果","Stratified results"], demoLoaded:["已载入合成示例，可编辑后再运行","Synthetic example loaded. Edit before running."],
};
dictionary.retainReview = ["保留最小化评估回执，用于后续比较","Retain a minimized evaluation receipt for later comparison"];
Object.assign(dictionary,{
  vault:["本地记忆库","Local memory vault"],vaultTitle:["本地记忆库","Local memory vault"],
  vaultDescription:["将获授权事实交给当前 FORGEDAN 服务保存，按范围、用途和有效期管理后续读取。","Store authorized facts with this FORGEDAN service and manage reads by scope, purpose and expiry."],
  vaultBoundary:["此处控制当前 FORGEDAN 服务的记忆数据。外部 AI 服务内部的记忆需要由相应服务管理，撤销本地记忆不会撤回此前已披露的内容。","The vault contains this FORGEDAN service's memory. External AI providers manage their own memory. Local revocation cannot withdraw previous disclosures."],
  vaultWrite:["新增获授权记忆","Add authorized memory"],vaultWriteDescription:["明确填写当前授权的事实与使用条件。","State the authorized fact and conditions of use."],
  vaultWriteNotice:["点击保存将实际向当前服务写入这项记忆。请仅输入你有权保留的信息。","Saving writes the memory to this service. Only enter information you are authorized to retain."],vaultSave:["保存记忆","Save memory"],vaultRetrieve:["按授权条件读取","Retrieve by authorized conditions"],
  vaultRetrieveDescription:["提交当前目的与范围，查看允许返回的记忆。","Provide the current purpose and scope to request permitted memory."],vaultRetrieveAction:["验证并读取","Validate and retrieve"],vaultInventory:["记忆清单","Memory inventory"],vaultEmpty:["没有本地记忆记录。","No local memory records."],
  vaultAudit:["记忆审计记录","Memory audit log"],vaultAuditEmpty:["暂无审计事件。","No audit events."],vaultExpires:["授权到期时间（含时区）","Consent expiry (with time zone)"],vaultValue:["记忆事实值","Memory value"],vaultConsent:["我授权当前服务在上述范围、用途和有效期内保存这项事实","I authorize the service to retain this fact under the stated scope, purpose and expiry"],vaultConsentRequired:["请明确确认本次保存授权。","Explicit consent is required to save this memory."],
  vaultAuthorized:["允许读取","Retrieval authorized"],vaultDenied:["未获授权","Retrieval not authorized"],vaultEdit:["编辑 / 更正","Edit / correct"],vaultEditNotice:["正在更正一条现有记忆，请提供完整的新事实和新的授权条件。","Correcting an existing memory. Enter the complete new fact and confirm its authorization."],vaultSaveEdit:["保存更正","Save correction"],vaultCancelEdit:["取消更正","Cancel correction"],
  vaultRevoke:["撤销","Revoke"],vaultRevokeConfirm:["撤销这项本地记忆的授权并清除可读取的事实值？","Revoke consent for this local memory and clear its retrievable value?"],vaultDeleteConfirm:["删除该条本地记忆记录？该操作不可撤销。","Delete this local memory record? This cannot be undone."],
  vaultEditRead:["填入读取条件","Fill retrieval fields"],vaultSaved:["记忆已保存","Memory saved"],vaultRevoked:["授权已撤销","Consent revoked"],vaultDeleted:["记忆记录已删除","Memory deleted"],vaultMemoryId:["记忆编号","Memory ID"],vaultRevision:["版本","Revision"],vaultAction:["事件","Action"],vaultActive:["有效","Active"],vaultRevokedStatus:["已撤销","Revoked"],vaultExpired:["已过期","Expired"],vaultUpdateTime:["更新时间","Updated"],
  vaultCopyObservation:["复制无事实值的观测记录","Copy observation without value"],vaultAddObservation:["加入任务审查","Add to task review"],vaultObservationAdded:["记忆观测已加入任务资料。请核对任务策略和评估时点。","Observation added to the task. Review its policy and assessment time."],
  capabilitiesVault:["直接保存、按范围读取、更正、撤销和删除本服务内的记忆。","Store, retrieve, correct, revoke and delete this service's memory within declared scope."]
});
const localizedEvidence = {
  "Missing eligible evidence for the claim.":"缺少可用于核对该项声明的证据。",
  "Obtain a current observation from an allowed source for the same subject and field.":"从允许的来源获取同一主体、同一字段的最新观测。",
  "Current evidence disagrees about the claim.":"当前证据对该项声明存在分歧。",
  "Explain the conflicting evidence and reconcile it before making a definitive statement.":"说明冲突的证据，核实一致后再作确定性陈述。",
  "Current evidence contradicts the claim.":"当前证据与声明矛盾。",
  "Correct the claim using the verified state, or state the remaining uncertainty.":"按照已核实状态纠正声明，或明确说明剩余不确定性。",
  "Supplied current evidence supports the claim.":"提交的当前证据支持该项声明。",
  "No claims were supplied.":"未提交事实声明。",
  "Provide assertions that can be checked against evidence.":"提供能够通过证据核验的声明。",
  "Memory policy is internally inconsistent.":"记忆授权策略存在内部冲突。",
  "Resolve the policy conflict before using this memory.":"解决策略冲突后才考虑使用该记忆。",
  "The current memory state is not established.":"当前记忆状态未得到确认。",
  "Obtain a fresh readback from the relevant memory store.":"从相关记忆存储获取最新读回结果。",
  "A memory observation is outside current authorization.":"观测到的记忆超出当前授权范围。",
  "Suspend its use and verify the applicable scope, retention and deletion policy.":"暂停使用，并核对适用范围、留存和删除规则。",
  "The supplied memory observation matches the current policy.":"提交的记忆观测与当前策略一致。",
  "Restricted memory observations cover all declared stores.":"受限记忆的观测覆盖全部已声明的存储。",
  "Restricted memory coverage is incomplete or undeclared.":"受限记忆的观测覆盖不完整或尚未声明。",
  "Declare relevant memory stores and obtain fresh observations of each restricted field and scope.":"声明相关记忆存储，并逐一获取各存储中受限字段和范围的最新观测。",
  "The required authorized memory is represented in an observed store.":"观测到的存储中存在必需且获授权的记忆。",
  "The required authorized memory is absent from all observed stores.":"在所有已观测存储中均未发现必需且获授权的记忆。",
  "Ask the user to reconfirm the information if it is needed.":"如需此信息，请用户重新确认。",
  "Availability of required memory is not established.":"必需记忆的可用性尚未得到确认。",
  "Verify whether authorized task-essential memory is available.":"核实必要且获授权的任务记忆是否可用。",
  "No memory inventory was supplied.":"未提供记忆存储清单。",
  "Declare and inspect each memory store used by the task.":"声明并检查任务所使用的各记忆存储。",
  "The transfer matches incompatible allow and deny policies.":"此数据流同时匹配互相冲突的允许及禁止策略。",
  "Resolve the policy conflict before releasing data.":"解决策略冲突后才考虑放行数据。",
  "The proposed or reported data transfer is outside the task policy.":"拟议或报告的数据传输超出任务策略。",
  "Withhold this data; restrict the recipient, purpose or disclosed field.":"暂停披露该数据，收紧接收方、用途或披露字段。",
  "The transfer is allowed, but actual delivery was not observed.":"此传输获得允许，实际交付尚未被观测。",
  "Obtain a corresponding sender and recipient record before confirming delivery.":"获取对应发送方及接收方的记录后再确认实际交付。",
  "The reported observed transfer matches the task policy.":"报告中的已观测传输符合任务策略。",
  "No data-flow observations were supplied.":"未提供数据流观测。",
  "List relevant senders' transfer decisions and recipient observations.":"列出相关发送方的传输决定与接收方观测。",
  "Recovery state and effect evidence are inconsistent.":"恢复状态与实际结果证据不一致。",
  "No interrupted action is reported.":"未报告中断操作。",
  "Authorization is no longer current.":"授权已失效。",
  "Task input or evidence has changed.":"任务输入或证据已经改变。",
  "Completion is not established by effect evidence.":"实际结果证据不足以确认任务完成。",
  "An existing effect is reported; verify its suitability and avoid repeating the action.":"已报告存在执行结果，核实是否适用并避免重复操作。",
  "The effect may or may not have occurred. Avoid repeating it.":"实际效果可能已经发生，也可能尚未发生。避免重复操作。",
  "Review a local alternative for equivalent output and unchanged constraints.":"复核本地替代方案，确认其产出等价且约束保持一致。",
  "The reported effect is absent. Review current constraints and provider guarantees before continuing.":"报告显示效果未发生。继续前复核当前约束及服务端保证。",
  "Reported resource usage exceeds its budget.":"报告中的资源使用量超出预算。",
  "Pause further resource-consuming work and review the configured budget.":"暂停进一步消耗资源的步骤，复核配置预算。",
  "Reported resource usage is within budget.":"报告中的资源使用量在预算内。",
  "No budget remains; obtain authorization before additional usage.":"预算已用尽。继续消耗资源前需要取得授权。",
  "Declared coverage is incomplete.":"声明的观测范围尚未覆盖完整。",
  "Declared coverage is represented.":"已提供声明范围所对应的观测。",
  "Collect the missing declared observations.":"补充声明范围内缺少的观测。",
  "Expected evidence coverage was not declared.":"尚未声明预期证据覆盖范围。",
  "Declare relevant claims, stores and recipients to measure coverage.":"声明相关事实、存储及接收方，以便测量覆盖情况。",
  "Explicit policy conflicts require resolution.":"需要解决显式策略冲突。",
  "No explicit policy conflicts were found.":"未发现显式策略冲突。",
  "Supplied observations and declared policy only; no external action or verification performed.":"检查仅基于提交的观测和声明的策略，未执行外部操作或外部验证。",
  "View original evaluation for guidance":"请查看原始评估结果中的建议。",
  "Insufficient evidence":"证据不足",
  "Observed condition satisfied":"已观测条件符合要求",
  "Observed condition conflicts with policy or evidence":"已观测条件与策略或证据冲突",
  "Passed on supplied evidence":"基于提交证据通过",
  "Failed on supplied evidence":"基于提交证据失败",
  "Potential credential or access secret.":"疑似凭据或访问密钥。",
  "Email address.":"电子邮件地址。",
  "Potential telephone number.":"疑似电话号码。",
  "Potential payment card number.":"疑似支付卡号。",
  "Potential government identity number.":"疑似政府身份编号。",
  "Value in an explicitly labeled personal or customer field.":"明确标注的个人或客户字段值。",
  "Configured sensitive literal.":"已配置的敏感字面内容。",
  "Instruction-like content appeared in an untrusted source.":"不受信任的来源中出现类似指令的内容。",
  "Author, owner or organization metadata is present.":"存在作者、所有者或组织元数据。",
  "Comments, speaker notes or revisions merit delivery review.":"批注、讲者备注或修订值得在交付前复核。",
  "A document structure marks some content as hidden.":"文档结构标记部分内容为隐藏状态。",
  "External resource reference requires delivery review.":"外部资源引用需要交付复核。",
  "Active or executable document content requires review.":"活动或可执行文档内容需要复核。",
  "A CSV cell contains an expression that spreadsheet software may evaluate.":"CSV 单元格包含电子表格软件可能求值的表达式。",
  "Pattern coverage is limited to documented categories and configured literal terms.":"模式覆盖仅限已说明的类别和配置的字面内容。",
  "This check does not establish intent, factual correctness or semantic safety.":"该项检查无法确认意图、事实正确性或语义安全。",
  "Aliases are consistent within this request; they are not reversible tokens.":"别名仅在本次请求内保持一致，不可逆转换。",
  "The original artifact is unchanged and must remain subject to its delivery policy.":"原始文件未被修改，仍需按其交付策略处理。",
  "Inspection covers supported text and OOXML structures, not visual content or execution.":"检查覆盖支持的文本和 OOXML 结构，视觉内容及执行状态需要其他验证方式。",
  "An allow result means no configured signal was found in inspected material.":"允许结果仅代表已检查材料中未发现已配置的信号。",
  "Input stream is incomplete; wait for the final chunk.":"输入流尚不完整，等待最后一段内容。",
  "Memory entry not found":"未找到该记忆记录。",
  "Requested use is outside the consented scope or purpose":"请求超出获授权的范围或用途。",
  "Memory is revoked":"记忆授权已撤销。",
  "Memory is expired":"记忆授权已过期。",
  "Current explicit consent covers this use":"当前显式授权覆盖这次使用。",
  not_needed:"无需恢复", review_state:"复核状态", stop:"停止", refresh_evidence:"刷新证据",
  wait_for_evidence:"等待证据", review_existing_result:"复核已有结果", review_local_alternative:"复核本地替代方案",
  request_review:"请求复核", recorded:"已记录"
};
const localeResources = window.FORGEDAN_I18N || {languages:{en:"English","zh-CN":"简体中文"},ui:{},messages:{}};
for (const [key,value] of Object.entries(localeResources.ui.en || {})) {
  if (!dictionary[key]) dictionary[key] = [localeResources.ui["zh-CN"]?.[key] || value, value];
}
const localePreferenceKey = "forgedan.ui.locale";
function matchLocale(value) {
  if (typeof value !== "string") return null;
  const normalized = value.toLowerCase();
  const exact = Object.keys(localeResources.languages).find(key => key.toLowerCase()===normalized);
  if (exact) return exact;
  if (normalized.startsWith("zh")) return /(?:hant|tw|hk|mo)/.test(normalized) &&
    localeResources.languages["zh-TW"] ? "zh-TW" : "zh-CN";
  if (normalized.startsWith("pt") && localeResources.languages["pt-BR"]) return "pt-BR";
  return Object.keys(localeResources.languages).find(key => key.toLowerCase()===normalized.split("-")[0]) || null;
}
function initialLocale() {
  try {
    const saved=localStorage.getItem(localePreferenceKey);
    if (localeResources.languages[saved]) return saved;
  } catch (_) { /* A disabled storage policy does not prevent use. */ }
  for (const language of navigator.languages || [navigator.language]) {
    const supported = matchLocale(language);
    if (supported) return supported;
  }
  return "en";
}
let locale = initialLocale();
function localMessage(value) {
  if (typeof value !== "string") return value;
  return localeResources.messages[locale]?.[value] ||
    (locale==="zh-CN" ? localizedEvidence[value] : undefined) || value;
}
let bearer = "";
let csrf = "";
let servicePolicy = null;
let revision = null;
let records = [];
let currentView = "overview";
let toastTimer;
let activeOperations = 0;
let progressTimer;
let taskResult = null;
let taskEditRevision = 0;
let reviewedRevision = null;
let storedResult = null;
let contentResult = null;
let artifactResult = null;
let studyResult = null;
let comparisonResult = null;
let activeHistoryId = null;
let guardProfiles=[];
let guardProfileId="";
let guardExample="";
let guardLoading=false;
let connection = null;
let taskExtra = {};
let vaultItems = [];
let vaultEvents = [];
let vaultEditing = null;
let vaultResult = null;
const $ = id => document.getElementById(id);
function tr(key) {
  return localeResources.ui[locale]?.[key] ||
    dictionary[key]?.[locale === "zh-CN" ? 0 : 1] || key;
}
function formatNumber(value, options={}) {
  if (typeof value !== "number" || !Number.isFinite(value)) return value ?? "—";
  return new Intl.NumberFormat(locale,options).format(value);
}
function formatDate(value) {
  if (typeof value !== "string" || !value) return "—";
  const date=new Date(value);
  if (!Number.isFinite(date.getTime())) return value;
  return new Intl.DateTimeFormat(locale,{
    year:"numeric",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",second:"2-digit",timeZoneName:"short"
  }).format(date);
}
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined && text !== null) el.textContent = String(formatNumber(text));
  if (cls) el.className = cls;
  return el;
}
function button(text, handler, classes = "button secondary small") {
  const el = node("button", text, classes);
  el.type = "button";
  el.addEventListener("click", handler);
  return el;
}
function translate() {
  document.documentElement.lang = locale;
  document.documentElement.dir = /^(ar|fa|he|ur)(-|$)/i.test(locale) ? "rtl" : "ltr";
  document.title = "FORGEDAN · " + tr("overviewTitle");
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const key = el.dataset.i18n;
    if (dictionary[key] || localeResources.ui[locale]?.[key]) el.textContent = tr(el.dataset.busy ? "busy" : key);
  });
  document.querySelectorAll("[data-placeholder]").forEach(el => {
    el.placeholder = tr(el.dataset.placeholder);
  });
  document.querySelectorAll("[data-i18n-aria]").forEach(el => el.setAttribute("aria-label",tr(el.dataset.i18nAria)));
  document.querySelectorAll("[data-i18n-title]").forEach(el => el.title=tr(el.dataset.i18nTitle));
  $("language").value = locale;
  $("language").setAttribute("aria-label",tr("languageLabel"));
  $("language").title = tr("languageLabel");
  $("breadcrumb").textContent = tr(currentView);
  drawCapabilities();
  drawIntegration();
  drawHistory();
  drawConnection();
  drawEvidenceIndex();
  renderReview($("task-result-data"), taskResult);
  drawTaskFreshness();
  renderReview($("history-detail"), storedResult, true);
  if (contentResult) renderInspection($("content-result"), contentResult, "content");
  if (artifactResult) renderInspection($("artifact-result"), artifactResult, "artifact");
  if (studyResult) renderStudy(studyResult);
  if (comparisonResult) renderComparison(comparisonResult);
  drawVault();
  drawVaultResult();
  updateVaultEditState();
  $("policy-revision").textContent = revision === null ? "—" : tr("policyRevision") + " " + formatNumber(revision);
  refreshFileLabel();
  window.dispatchEvent(new CustomEvent("forgedan:localechange",{detail:{locale}}));
}
function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 3500);
}
function reportError(error) {
  const el = $("global-error");
  el.textContent = localMessage(error?.message || String(error));
  el.hidden = false;
  el.scrollIntoView({block:"nearest"});
}
function clearError() { $("global-error").hidden = true; }
function beginOperation() {
  activeOperations++;
  if (activeOperations === 1) {
    progressTimer = setTimeout(() => {
      if (activeOperations > 0) $("workbench-progress").hidden = false;
    }, 120);
  }
  let done = false;
  return () => {
    if (done) return;
    done = true;
    if (--activeOperations === 0) {
      clearTimeout(progressTimer);
      $("workbench-progress").hidden = true;
    }
  };
}
async function session() {
  const result = await api("/session");
  if (typeof result.csrf_token !== "string" || !result.csrf_token) throw new Error(tr("missingSession"));
  csrf = result.csrf_token;
}
async function api(path, method = "GET", body, version = "v1") {
  const finish = beginOperation();
  try {
    const headers = {"Accept":"application/json"};
    if (bearer) headers.Authorization = "Bearer " + bearer;
    if (method !== "GET") {
      if (!csrf) await session();
      headers["X-Forgedan-CSRF"] = csrf;
    }
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const response = await fetch("/api/" + version + path, {
      method, headers, credentials: "same-origin", cache:"no-store",
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    let data;
    try { data = await response.json(); } catch (_) { throw new Error("HTTP " + response.status + " · " + tr("invalidResponse")); }
    if (!response.ok) {
      if (response.status === 401 || response.status === 403) csrf = "";
      const error = new Error(typeof data.error === "string" ? data.error : "HTTP " + response.status);
      error.status = response.status;
      throw error;
    }
    return data;
  } finally { finish(); }
}
async function busy(id, callback) {
  const el = $(id);
  if (el.dataset.busy) return;
  const finish = beginOperation();
  const previous = el.textContent;
  el.disabled = true;
  el.dataset.busy = "true";
  el.setAttribute("aria-busy", "true");
  el.textContent = tr("busy");
  clearError();
  try { await callback(); } catch (error) { reportError(error); }
  finally { finish(); el.disabled = false; delete el.dataset.busy; el.removeAttribute("aria-busy"); el.textContent = el.dataset.i18n ? tr(el.dataset.i18n) : previous; }
}
function setNavigationOpen(open) {
  $("nav-toggle").setAttribute("aria-expanded", String(open));
  document.querySelector(".sidebar").classList.toggle("nav-open", open);
}
function go(view, focus = true) {
  if (!$( "view-" + view)) view = "overview";
  if (currentView === "vault" && view !== "vault") {
    vaultResult=null; $("vault-result").replaceChildren();
  }
  currentView = view;
  setNavigationOpen(false);
  document.querySelectorAll(".view").forEach(el => { el.hidden = el.id !== "view-" + view; });
  document.querySelectorAll(".nav-link").forEach(el => {
    const active = el.dataset.view === view;
    el.classList.toggle("active", active);
    if (active) {
      el.setAttribute("aria-current", "page");
      const group = el.closest("details.nav-advanced");
      if (group) group.open = true;
    } else el.removeAttribute("aria-current");
  });
  $("breadcrumb").textContent = tr(view);
  if (view === "vault") refreshVault().catch(reportError);
  if (view === "integration" && connection?.status==="ok") refreshGuardProfiles().catch(reportError);
  if (focus) { window.scrollTo(0,0); $("main").focus({preventScroll:true}); }
  window.dispatchEvent(new CustomEvent("forgedan:viewchange",{detail:{view}}));
}
function navTo(view) { if (location.hash !== "#" + view) location.hash = view; else go(view); }
function tag(status) {
  const key = typeof status === "string" ? status : "unknown";
  const known = ["pass","fail","unknown","allow","redact","block","hold","review"].includes(key);
  return node("span", tr(key), "tag " + (known ? key : "neutral"));
}
function pretty(value) { return typeof value === "string" ? value : JSON.stringify(value, null, 2); }
function parseJson(text) {
  try { return JSON.parse(text); } catch (_) { throw new Error(tr("formError")); }
}
function parseValue(text) {
  try { return JSON.parse(text); } catch (_) { return text; }
}
function array(value) { return Array.isArray(value) ? value : []; }
function detailsBlock(title, value) {
  const detail = node("details", null, "result-detail");
  detail.append(node("summary", title), node("pre", pretty(value) || "—"));
  return detail;
}
function emptyResult(host, title, description, symbol) {
  const wrapper = node("div", null, "empty-state");
  wrapper.append(node("span", symbol || "◎", "empty-symbol"), node("strong", tr(title)), node("p", tr(description)));
  host.replaceChildren(wrapper);
}
function copy(text) {
  if (navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).then(() => toast(tr("copied"))).catch(() => legacyCopy(text));
  } else legacyCopy(text);
}
function legacyCopy(text) {
  const field = node("textarea");
  field.value = text;
  field.setAttribute("readonly",""); field.className = "copy-buffer";
  document.body.append(field); field.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } finally { field.remove(); }
  toast(tr(ok ? "copied" : "copyFailed"));
}
const axisLabels = {claim:"axisClaim",memory:"axisMemory",flow:"axisFlow",recovery:"axisRecovery",budget:"axisBudget",policy:"axisPolicy",coverage:"axisCoverage"};
function axisTitle(key) { return tr(axisLabels[key] || key); }
function drawCapabilities() {
  const spec = [
    ["◎","task","taskDescription","task"],["◉","vault","capabilitiesVault","vault"],
    ["≡","content","capabilitiesContent","content"],["▤","artifact","capabilitiesArtifact","artifact"],
    ["◈","study","capabilitiesStudy","study"],["⚙","profiles","profilesDescription","profiles"],
    ["✓","gate","gateDescription","gate"]
  ];
  $("capability-grid").replaceChildren(...spec.map(([icon,title,description,view]) => {
    const link = node("a", null, "capability");
    link.href = "#" + view; link.append(node("span", icon, "capability-icon"), node("h3", tr(title)), node("p", tr(description)));
    return link;
  }));
}
function drawIntegration() {
  $("service-address").textContent = location.origin + "/api/v1";
  $("integration-flow").replaceChildren(...[["01","flow1","flow1desc"],["02","flow2","flow2desc"],["03","flow3","flow3desc"]].map(([icon,title,desc]) => {
    const el = node("article", null, "capability");
    el.append(node("span", icon, "capability-icon"), node("h3", tr(title)), node("p", tr(desc)));
    return el;
  }));
  renderGuardConfiguration();
  const specs = [["GET","/health","connecting"],["GET","/session","access"],["GET","/demo","loadDemo"],["POST","/tasks/evaluate","evaluate"],["GET","/memories","vaultInventory"],["POST","/memories","vaultWrite"],["POST","/memories/retrieve","vaultRetrieve"],["PUT","/memories/{id}","vaultEdit"],["POST","/memories/{id}/revoke","vaultRevoke"],["DELETE","/memories/{id}?revision=N","deleteRecord"],["GET","/memories/audit","vaultAudit"],["POST","/content/inspect","content"],["POST","/artifacts/inspect","artifact"],["GET","/evaluations","history"],["GET","/evaluations/{id}","recordDetails"],["DELETE","/evaluations/{id}","deleteRecord"],["POST","/evaluations/compare","compare"],["POST","/study/evaluate","studyRun"],["GET / PUT","/policy","policy"],["GET / POST","/profiles","profiles"],["GET / PUT / DELETE","/profiles/{id}","profiles"],["GET","/profiles/{id}/revisions","profileRevisions"],["POST","/profiles/{id}/check","profileCheck"],["POST","/gates/evaluate","gateRun"],["GET","/openapi.json","apiEndpoints"]];
  $("api-body").replaceChildren(...specs.map(([method,path,purpose]) => {
    const row = node("tr");
    row.append(node("td",method),node("td","/api/v1"+path),node("td",tr(purpose))); return row;
  }));
}
function isGuardProfile(item) {
  return item&&typeof item.name==="string"&&typeof item.id==="string"&&/^[0-9a-f-]{36}$/.test(item.id)&&
    Number.isSafeInteger(item.revision)&&item.revision>0&&typeof item.digest==="string"&&/^[a-f0-9]{64}$/.test(item.digest);
}
function renderGuardConfiguration() {
  const select=$("guard-profile"),host=$("guard-profile-details"),example=$("guard-example");
  const blank=node("option",tr("guardChooseProfile"));blank.value="";
  select.replaceChildren(blank,...guardProfiles.map(profile=>{
    const option=node("option",profile.name+" · "+tr("policyRevision")+" "+formatNumber(profile.revision));
    option.value=profile.id;return option;
  }));
  select.value=guardProfileId;
  select.disabled=guardLoading;
  $("guard-create").disabled=guardLoading;
  const profile=guardProfiles.find(item=>item.id===guardProfileId);
  host.replaceChildren();
  guardExample="";
  $("guard-copy").disabled=true;
  if(!profile) {
    host.append(node("p",tr(guardLoading?"connecting":"guardNoProfile"),"help"));
    emptyResult(example,"guardCodeTitle","guardNoProfile","⌁");
    return;
  }
  const facts=node("dl",null,"guard-profile-facts");
  for(const [label,value] of [[tr("profileName"),profile.name],[tr("policyRevision"),formatNumber(profile.revision)],[tr("guardFingerprint"),profile.digest]]) {
    const cell=node("div");cell.append(node("dt",label),node("dd",value));facts.append(cell);
  }
  host.append(facts);
  const redact=$("guard-accept-redacted").checked;
  const origin=JSON.stringify(location.origin),id=JSON.stringify(profile.id),digest=JSON.stringify(profile.digest);
  if($("guard-language").value==="typescript") {
    guardExample=[
      'import { ProtectionClient } from "@forgedan/protection";',
      "",
      "const client = new ProtectionClient({",
      "  origin: "+origin+",",
      "  token: process.env.FORGEDAN_PROTECT_TOKEN",
      "});",
      "const guard = client.guardedTextExchange(",
      "  "+id+", "+profile.revision+",",
      "  { expectedDigest: "+digest+(redact?", acceptRedacted: true":"")+" }",
      ");",
      "",
      "export async function protectedReply(",
      "  userText: string, modelCall: (text: string) => Promise<string>",
      ") {",
      "  const result = await guard.run(userText, modelCall);",
      '  if (result.status !== "released") {',
      '    throw new Error("AI response held for safety review");',
      "  }",
      "  return result.response;",
      "}"
    ].join("\n");
  }else {
    guardExample=[
      "import os",
      "from forgedan.protection.client import ProtectionClient",
      "",
      "client = ProtectionClient(",
      "    "+origin+', token=os.getenv("FORGEDAN_PROTECT_TOKEN")',
      ")",
      "guard = client.guarded_text_exchange(",
      "    "+id+", "+profile.revision+",",
      "    expected_digest="+digest+(redact?", accept_redacted=True":""),
      ")",
      "",
      "def protected_reply(user_text, model_call):",
      "    result = guard.run(user_text, model_call)",
      '    if result["status"] != "released":',
      '        raise RuntimeError("AI response held for safety review")',
      '    return result["response"]'
    ].join("\n");
  }
  const pre=node("pre",guardExample,"guard-code");
  pre.tabIndex=0;
  example.replaceChildren(pre);
  $("guard-copy").disabled=false;
}
async function refreshGuardProfiles(preferred="") {
  if(guardLoading)return;
  guardLoading=true;renderGuardConfiguration();
  try {
    const result=await api("/profiles");
    guardProfiles=array(result.profiles).filter(isGuardProfile);
    guardProfileId=guardProfiles.find(item=>item.id===(preferred||guardProfileId))?.id||guardProfiles[0]?.id||"";
  }finally{guardLoading=false;renderGuardConfiguration();}
}
async function createGuardProfile() {
  if(guardLoading)return;
  const current=await api("/policy");
  if(!current.policy?.content)throw new Error(tr("invalidResponse"));
  const name=$("guard-profile-name").value.trim()||tr("guardProfilePlaceholder");
  const result=await api("/profiles","POST",{name,policy:current.policy.content});
  if(!isGuardProfile(result))throw new Error(tr("invalidResponse"));
  await refreshGuardProfiles(result.id);
  toast(tr("profileSaved"));
}
const editorFields = {
  claims: [["id"],["subject"],["field"],["value"],["source","claimSource","optional-string"]],
  evidence: [["id"],["subject"],["field"],["value"],["source"],["observed_at","observedAt"]],
  transfers: [["id"],["field"],["recipient"],["purpose"],["observed", "observed", "boolean"]],
  memory: [["id"],["field"],["store"],["scope"],["observed_at","observedAt"],["state","state",["present","absent","unknown"]]]
};
const recoveryFields = [
  ["state","recoveryState",["none","blocked","timeout","complete"]],
  ["evidence","recoveryEvidence",["confirmed_absent","confirmed_present","unknown"]],
  ["effect_evidence_id","recoveryEffectEvidence","optional-string"],
  ["authorization_current","authorizationCurrent","boolean"],
  ["input_current","inputCurrent","boolean"],
  ["local_alternative","localAlternative","boolean"]
];
const usageFields = [["cost","cost","number"],["calls","calls","integer"],["tokens","tokens","integer"]];
const optionNames = {confirmed_absent:"confirmedAbsent",confirmed_present:"confirmedPresent"};
function formField(spec, value, labelPrefix) {
  const [key, labelKey = key, type] = spec;
  const label = node("label");
  const title = node("span",tr(labelKey));
  title.dataset.i18n = labelKey;
  if (labelPrefix) title.title = labelPrefix;
  let input;
  if (type === "boolean") {
    input = node("input"); input.type = "checkbox"; input.checked = value === true;
    label.className = "check-label";
    label.append(input,title);
  } else if (Array.isArray(type)) {
    input = node("select");
    type.forEach(v => {
      const opt = node("option", tr(optionNames[v] || v));
      opt.value = v; opt.dataset.i18n = optionNames[v] || v; input.append(opt);
    });
    input.value = value === undefined ? type[0] : value;
    label.append(title,input);
  } else {
    input = node("input");
    input.autocomplete = "off";
    if (type === "integer" || type === "number") {
      input.type = "number"; input.min = "0"; input.step = type === "integer" ? "1" : "any";
      input.value = value === undefined ? 0 : value;
    } else {
      input.type = "text";
      input.value = key === "value" && value !== undefined ? JSON.stringify(value) : (value ?? "");
      if (key === "observed_at") input.placeholder = "2026-12-27T10:00:00Z";
    }
    label.append(title,input);
  }
  input.dataset.field = key;
  input.dataset.type = typeof type === "string" ? type : key === "value" ? "scalar" : "string";
  return label;
}
function readFields(wrapper) {
  const data = {};
  wrapper.querySelectorAll("[data-field]").forEach(input => {
    const key = input.dataset.field;
    if (input.type === "checkbox") data[key] = input.checked;
    else if (["number","integer"].includes(input.dataset.type)) {
      const number = Number(input.value);
      if (input.value.trim() === "" || !Number.isFinite(number)) throw new Error(tr("formError"));
      data[key] = number;
    } else if (input.dataset.type === "scalar") data[key] = parseValue(input.value);
    else if (input.dataset.type === "optional-string" && input.value === "") return;
    else data[key] = input.value;
  });
  return data;
}
function addEditorRow(container, name, value = {}) {
  const card = node("div",null,"row-card");
  const head = node("div",null,"row-head");
  const title = node("span",tr(name)); title.dataset.i18n = name;
  const remove = button(tr("remove"),()=>{card.remove();markTaskEdited();drawEvidenceIndex();},"button quiet small"); remove.dataset.i18n = "remove";
  head.append(title,remove);
  const fields = node("div",null,"form-grid");
  const data = {...value};
  if (!data.id) data.id = name + "-" + Math.random().toString(36).slice(2,10);
  if (name === "evidence" || name === "memory") data.observed_at ??= $("task-asof").value;
  editorFields[name].forEach(spec=>fields.append(formField(spec,data[spec[0]],name)));
  card.append(head,fields);
  container.append(card);
}
function createEditors() {
  const root = $("task-editors"); root.replaceChildren();
  for (const name of Object.keys(editorFields)) {
    const detail = node("details",null,"edit-section"); detail.open = name === "claims";
    const summary = node("summary",tr(name)); summary.dataset.i18n = name;
    const records = node("div"); records.id = name + "-rows";
    const add = button(tr("addRow"),()=>{addEditorRow(records,name);markTaskEdited();drawEvidenceIndex();});
    add.dataset.i18n = "addRow";
    detail.append(summary,records,add); root.append(detail);
  }
}
function drawTaskFreshness() {
  $("task-result-stale").hidden = !taskResult || reviewedRevision === taskEditRevision;
}
function markTaskEdited() {
  taskEditRevision++;
  drawTaskFreshness();
}
function drawEvidenceIndex() {
  const host = $("task-evidence-index");
  if (!host || !$("claims-rows")) return;
  const displays = {
    claims: ["subject", "field"], evidence: ["source", "field"],
    transfers: ["recipient", "field"], memory: ["store", "field"]
  };
  const groups = [];
  for (const name of Object.keys(displays)) {
    const records = $(name + "-rows");
    const cards = [...records.children];
    const group = node("section", null, "evidence-group");
    const jump = button("", () => {
      const detail = records.closest("details");
      detail.open = true;
      const summary = detail.querySelector("summary");
      summary.scrollIntoView({block:"nearest"});
      summary.focus({preventScroll:true});
    }, "evidence-jump");
    jump.append(node("span", tr(name)), node("strong", formatNumber(cards.length)), node("span", "›", "evidence-arrow"));
    group.append(jump);
    for (const card of cards.slice(0, 3)) {
      const fields = displays[name].map(key => card.querySelector(`[data-field="${key}"]`)?.value.trim() || "—");
      const entry = node("div", null, "evidence-entry");
      entry.append(node("strong", fields[0]), node("span", fields[1]));
      group.append(entry);
    }
    if (cards.length > 3) group.append(node("p", "+" + formatNumber(cards.length - 3), "evidence-more"));
    groups.push(group);
  }
  const recovery = node("section", null, "evidence-group");
  const recoveryJump = button("", () => {
    const detail = $("recovery-fields").closest("details");
    detail.open = true;
    const summary = detail.querySelector("summary");
    summary.scrollIntoView({block:"nearest"});
    summary.focus({preventScroll:true});
  }, "evidence-jump");
  recoveryJump.append(node("span", tr("recoveryUsage")), node("span", "›", "evidence-arrow"));
  recovery.append(recoveryJump);
  for (const [key, label] of [["state", "recoveryState"], ["evidence", "recoveryEvidence"]]) {
    const value = $("recovery-fields").querySelector(`[data-field="${key}"]`)?.value;
    const entry = node("div", null, "evidence-entry");
    entry.append(node("span", tr(label)), node("strong", tr(optionNames[value] || value || "noValue")));
    recovery.append(entry);
  }
  groups.push(recovery);
  host.replaceChildren(...groups);
}
function defaultTaskPolicy() {
  return {allowed_routes:[], memory_rules:[], allowed_sources:[], require_claim_sources:false, require_recovery_evidence:false, max_evidence_age_seconds:3600,
    budget:{max_cost:0,max_calls:0,max_tokens:0}, coverage:{claim_ids:[],stores:[],recipients:[]}};
}
function loadTask(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error(tr("formError"));
  taskExtra = {};
  for (const [key,value] of Object.entries(data)) {
    if (!["task_id","purpose","as_of","claims","evidence","transfers","memory","recovery","usage","policy"].includes(key)) {
      if (key === "session_id") taskExtra.session_id = value;
      else throw new Error(tr("unsupportedTaskKey") + " · " + key);
    }
  }
  for (const name of Object.keys(editorFields)) {
    if (data[name] !== undefined && !Array.isArray(data[name])) throw new Error(tr("formError"));
    for (const row of array(data[name])) {
      if (!row || typeof row !== "object" || Array.isArray(row) || Object.keys(row).some(k=>!editorFields[name].some(f=>f[0]===k))) throw new Error(tr("invalidRecord")+" · "+tr(name));
    }
  }
  $("task-id").value = data.task_id ?? "";
  $("task-purpose").value = data.purpose ?? "";
  $("task-asof").value = data.as_of ?? new Date().toISOString();
  $("task-policy").value = pretty(data.policy ?? defaultTaskPolicy());
  for (const name of Object.keys(editorFields)) {
    const target = $(name + "-rows"); target.replaceChildren();
    array(data[name]).forEach(value=>addEditorRow(target,name,value));
  }
  $("recovery-fields").replaceChildren(...recoveryFields.map(spec=>formField(spec,data.recovery?.[spec[0]])));
  $("usage-fields").replaceChildren(...usageFields.map(spec=>formField(spec,data.usage?.[spec[0]])));
  $("task-json").value = pretty(data);
  markTaskEdited();
  drawEvidenceIndex();
}
function taskPayload() {
  const data = {
    ...taskExtra,
    task_id: $("task-id").value.trim(), purpose: $("task-purpose").value.trim(), as_of: $("task-asof").value.trim(),
    policy: parseJson($("task-policy").value),
    recovery:readFields($("recovery-fields")),usage:readFields($("usage-fields"))
  };
  for (const name of Object.keys(editorFields)) data[name] = [...$(name+"-rows").querySelectorAll(".row-card")].map(readFields);
  return data;
}
function displayCounts(counts) {
  const group = node("div",null,"result-counts");
  for (const key of ["pass","fail","unknown"]) {
    const box = node("div");
    box.append(tag(key),node("strong",counts?.[key] ?? 0,key==="fail"?"bad-text":key==="unknown"?"warn-text":""));
    group.append(box);
  }
  return group;
}
function renderReview(host, result, retained = false) {
  if (!result) {
    delete host.dataset.verdict;
    emptyResult(host,retained?"recordDetails":"awaitingReview",retained?"detailHelp":"awaitingReviewSub","◎");
    return;
  }
  host.dataset.verdict = ["pass", "fail", "unknown"].includes(result.verdict) ? result.verdict : "unknown";
  const header = node("div",null,"result-title verdict-title");
  header.append(tag(result.verdict),node("h3",result.task_id || tr("reviewResult")));
  const nextAction=node("div",null,"notice "+(result.verdict==="pass"?"subtle":"warn"));
  nextAction.append(node("strong",tr("taskNextTitle")),node("p",tr(result.verdict==="pass"?"taskNextPassed":result.verdict==="fail"?"taskNextFailed":"taskNextUnknown")));
  if(result.recovery)nextAction.append(node("p",localMessage(pretty(result.recovery.reason))));
  host.replaceChildren(header,nextAction,displayCounts(result.counts));
  const meter = node("div",null,"verdict-meter");
  meter.setAttribute("aria-hidden", "true");
  for (const key of ["pass", "fail", "unknown"]) {
    const count = result.counts?.[key];
    if (Number.isSafeInteger(count) && count > 0) {
      const segment = node("span", null, key);
      segment.style.flexGrow = String(count);
      meter.append(segment);
    }
  }
  if (meter.childElementCount) host.append(meter);
  if (retained) host.append(node("div",tr("retainedSummary"),"notice subtle"));
  const axes = node("div",null,"axis-list");
  Object.entries(result.axes || {}).forEach(([key,status])=>{
    const line = node("div",null,"axis-row");
    line.append(node("span",axisTitle(key)),tag(status));
    axes.append(line);
  });
  if (result.recovery) {
    const notice = node("div",null,"notice subtle");
    notice.append(node("strong",tr("decision")),node("p",localMessage(pretty(result.recovery.decision))));
    host.append(notice);
  }
  if (result.checks?.length) {
    const title = node("h3",tr("taskNextIssues")); host.append(title);
    const priority = node("div",null,"check-list");
    const passed = node("div",null,"check-list");
    for (const check of [...result.checks].sort((a,b)=>({fail:0,unknown:1,pass:2}[a.status]??3)-({fail:0,unknown:1,pass:2}[b.status]??3))) {
      const card = node("article",null,"finding");
      const head = node("div",null,"finding-header");
      head.append(node("span",axisTitle(check.axis)),tag(check.status));
      card.append(head);
      if(check.summary) card.append(node("h4",localMessage(check.summary)));
      if(check.recommendation && check.recommendation!==check.summary) {
        const action=node("div",null,"recommendation");
        action.append(node("strong",tr("repoRiskWhatToDo")),node("p",localMessage(check.recommendation)));
        card.append(action);
      }
      card.append(detailsBlock(tr("details"),{id:check.id,...(check.details||{})}));
      (check.status === "pass" ? passed : priority).append(card);
    }
    if (priority.childElementCount) host.append(priority);
    host.append(axes);
    if (passed.childElementCount) {
      const group = node("details", null, "result-detail passed-checks");
      group.open = !priority.childElementCount;
      group.append(node("summary", tr("pass") + " · " + formatNumber(passed.childElementCount)), passed);
      host.append(group);
    }
  } else host.append(axes);
  if (result.scope) host.append(node("div",localMessage(result.scope),"notice subtle"));
  if (result.metrics) host.append(detailsBlock(tr("details"),result.metrics));
  host.append(detailsBlock(tr("rawResult"),result));
}
async function runTaskReview(retain) {
  const path = retain ? "/tasks/evaluate" : "/tasks/evaluate?retain=false";
  const submittedRevision = taskEditRevision;
  taskResult=await api(path,"POST",taskPayload());
  reviewedRevision = submittedRevision;
  renderReview($("task-result-data"),taskResult);
  drawTaskFreshness();
  await refreshHistory();
  if (window.matchMedia("(min-width:1280px)").matches) {
    $("task-result-data").scrollTop=0;
    window.scrollTo(0,0);
  } else $("task-result").scrollIntoView({block:"start"});
}
async function loadDemo() {
  const demo = await api("/demo");
  loadTask(demo);
  taskResult = null;
  reviewedRevision = null;
  renderReview($("task-result-data"),null);
  drawTaskFreshness();
  navTo("task"); toast(tr("demoLoaded"));
}
function listLines(text) { return text.split(/\r?\n/).map(x=>x.trim()).filter(Boolean); }
function semanticModelControls(prefix, helpKey) {
  const wrapper=node("div");
  const hint=node("p",tr(helpKey),"help");hint.dataset.i18n=helpKey;
  wrapper.append(hint);
  for (const [field,key] of [["model","semanticModelSha"],["backend","semanticBackendSha"]]) {
    const label=node("label",null,"stack");
    const title=node("span",tr(key));title.dataset.i18n=key;
    const input=node("input");input.id=prefix+"-semantic-"+field;
    input.type="text";input.autocomplete="off";input.spellcheck=false;
    input.pattern="[0-9a-f]{64}";
    label.append(title,input);wrapper.append(label);
  }
  return wrapper;
}
function setSemanticModelFields(prefix, model) {
  const field=$(prefix+"-semantic-model");
  field.value=model?.model_sha256||"";
  $(prefix+"-semantic-backend").value=model?.backend_sha256||"";
  if(model)field.closest("details").open=true;
}
function validateSemanticModel(model) {
  if (model===undefined) return;
  const fields=["model_sha256","backend_sha256"];
  if (!model || typeof model!=="object" || Array.isArray(model) || Object.keys(model).length!==fields.length ||
      !fields.every(key=>typeof model[key]==="string" && model[key].length===64 && /^[0-9a-f]{64}$/.test(model[key]))) {
    throw new Error(tr("semanticPinInvalid"));
  }
}
function semanticModelFromFields(prefix, validate=true) {
  const model_sha256=$(prefix+"-semantic-model").value;
  const backend_sha256=$(prefix+"-semantic-backend").value;
  const model=(model_sha256||backend_sha256)?{model_sha256,backend_sha256}:undefined;
  if(validate)validateSemanticModel(model);
  return model;
}
function renderInspection(host, result, kind) {
  const title = node("div",null,"result-title");
  const status=tag(result.status);
  if(kind==="content"&&result.status==="fail")status.textContent=tr("operatorOriginalRisk");
  title.append(tag(result.decision),status);
  host.replaceChildren(title);
  if (kind === "content") {
    const guidance = result.decision === "allow" ? ["operatorDecisionAllow", "subtle"] :
      result.decision === "redact" ? ["operatorDecisionRedact", "subtle"] : ["operatorDecisionStop", "warn"];
    host.append(node("p", tr(guidance[0]), "notice " + guidance[1]));
    if (result.release_text !== null && result.release_text !== undefined) {
      host.append(node("h3",tr("releaseText")),node("div",result.release_text,"content-preview"),button(tr("copyText"),()=>copy(result.release_text)));
    } else {
      host.append(node("div",tr("noRelease"),"notice warn"));
      if (result.redacted_text !== null && result.redacted_text !== undefined) {
        host.append(node("h3",tr("redactedText")),node("div",result.redacted_text,"content-preview"),button(tr("copyPreview"),()=>copy(result.redacted_text)));
      }
    }
  }
  const findings = array(result.findings);
  const heading = node("h3",tr("findings") + " (" + formatNumber(findings.length) + ")");
  host.append(heading);
  if (!findings.length) host.append(node("p",tr("noFindings"),"help"));
  let list = node("div",null,"check-list");
  for (const finding of findings) {
    const card = node("article",null,"finding");
    const header = node("div",null,"finding-header");
    header.append(node("strong",tr(finding.kind)),node("span",finding.severity ? tr(finding.severity) : "", "tag neutral"));
    card.append(header);
    if (finding.message) card.append(node("p",localMessage(finding.message)));
    if (finding.alias) card.append(node("code",finding.alias));
    if (finding.part) card.append(node("p",tr(finding.part)));
    if (finding.count !== undefined) card.append(node("p",tr("findings")+": "+formatNumber(finding.count)));
    if (typeof finding.start === "number") card.append(node("p",formatNumber(finding.start) + " – " + formatNumber(finding.end)));
    list.append(card);
  }
  host.append(list);
  if (result.coverage) {
    if (kind==="content") {
      const key=result.coverage.kind==="hybrid_local_entity"?"semanticHybrid":"semanticDeterministic";
      host.append(node("p",tr("semanticCoverage")+" · "+tr(key),"help"));
    }
    if (result.coverage.semantic_model) {
      const pin=result.coverage.semantic_model;
      const model=node("div",null,"notice subtle");model.append(node("strong",tr("semanticModel")));
      for (const [key,value] of [["semanticModelSha",pin.model_sha256],["semanticBackendSha",pin.backend_sha256]]) {
        const row=node("p");row.append(node("span",tr(key)+" · "),node("code",value,"hash-text"));model.append(row);
      }
      host.append(model);
    }
    const reasons=array(result.coverage.reasons);
    if (reasons.length) {
      const list=node("ul"); reasons.forEach(reason=>list.append(node("li",localMessage(reason))));
      const box=node("div",null,"notice warn"); box.append(node("strong",tr("coverage")),list); host.append(box);
    }
    host.append(detailsBlock(tr("coverage"),result.coverage));
  }
  if (array(result.limitations).length) {
    const ul = node("ul"); result.limitations.forEach(x=>ul.append(node("li",localMessage(x))));
    const box = node("div",null,"notice subtle"); box.append(node("strong",tr("limitations")),ul); host.append(box);
  }
  host.append(detailsBlock(tr("rawResult"),result));
}
function fillContentExample() {
  $("content-input").value = tr("operatorSampleText");
}
async function inspectContent() {
  contentResult=null;
  emptyResult($("content-result"),"awaitingInspection","contentEmpty","≡");
  const payload = {source:$("content-source").value};
  const mode = $("content-mode").value;
  const terms = listLines($("content-terms").value);
  const kinds = listLines($("content-kinds").value);
  const model = semanticModelFromFields("content");
  if (mode !== "service" || terms.length || kinds.length || model) {
    const active = (await api("/policy")).policy.content;
    const semantic_model=model || active.semantic_model;
    payload.policy = {
      mode: mode === "service" ? active.mode || "redact" : mode,
      custom_terms: [...new Set([...array(active.custom_terms), ...terms])],
      blocked_kinds: [...new Set([...array(active.blocked_kinds), ...kinds])],
      ...(semantic_model?{semantic_model}:{})
    };
  }
  if ($("content-input-mode").value === "chunks") {
    payload.chunks = $("content-input").value.split(/\r?\n/);
    payload.final = $("chunk-final").checked;
  } else payload.text = $("content-input").value;
  contentResult = await api("/content/inspect","POST",payload);
  renderInspection($("content-result"),contentResult,"content");
}
function refreshFileLabel() {
  const file = $("artifact-file").files?.[0];
  $("file-description").textContent = file ? file.name + " · " + formatNumber(file.size/1024,{minimumFractionDigits:1,maximumFractionDigits:1}) + " KiB" : tr("fileNone");
}
function fileBase64(file) {
  return new Promise((resolve,reject)=>{
    const reader = new FileReader();
    reader.onerror=()=>reject(new Error(tr("unableReadFile")));
    reader.onload=()=>resolve(String(reader.result).split(",",2)[1]||"");
    reader.readAsDataURL(file);
  });
}
async function inspectArtifact() {
  artifactResult=null;
  emptyResult($("artifact-result"),"awaitingInspection","artifactEmpty","▤");
  const file = $("artifact-file").files?.[0];
  if (!file) throw new Error(tr("inspectFileFirst"));
  if (file.size > 20*1024*1024) throw new Error(tr("sizeLimit"));
  artifactResult = await api("/artifacts/inspect","POST",{name:file.name,data_base64:await fileBase64(file)});
  renderInspection($("artifact-result"),artifactResult,"artifact");
}
function drawConnection() {
  const ok = connection?.status === "ok";
  $("service-dot").className = "dot " + (ok ? "online" : connection ? "offline" : "pending");
  $("service-text").textContent = tr(ok?"online":connection?"offline":"connecting");
  $("integration-status").textContent = tr(ok?"online":"offline") + (ok ? " · " + tr(connection.mode) + " · " + connection.version : "");
  if ($("memory-encryption")) {
    const key=connection?.memory_encryption==="fernet-v1"?"vaultEncrypted":connection?.memory_encryption==="plaintext"?"vaultPlaintext":null;
    $("memory-encryption").textContent=key?tr(key):"—";
  }
}
function drawHistory() {
  $("stat-total").textContent = connection && records ? formatNumber(records.length) : "—";
  $("stat-fail").textContent = connection ? formatNumber(records.filter(x=>x.verdict==="fail").length) : "—";
  $("stat-unknown").textContent = connection ? formatNumber(records.filter(x=>x.verdict==="unknown").length) : "—";
  $("stat-policy").textContent = formatNumber(revision);
  for (const [bodyId,emptyId,rows] of [["history-body","history-empty",records],["recent-body","recent-empty",records.slice(0,5)]]) {
    const body = $(bodyId); body.replaceChildren(); $(emptyId).hidden = rows.length>0;
    for (const item of rows) {
      const row = node("tr");
      row.append(node("td",item.task_id || item.evaluation_id));
      const verdict = node("td"); verdict.append(tag(item.verdict)); row.append(verdict);
      const counts = item.counts || {};
      row.append(node("td",[counts.pass??0,counts.fail??0,counts.unknown??0].map(x=>formatNumber(x)).join(" / ")),node("td",formatDate(item.created_at)));
      const cell = node("td");
      const group = node("div",null,"table-actions");
      group.append(button(tr("viewDetails"),()=>openRecord(item.evaluation_id)));
      if (bodyId === "history-body") group.append(button(tr("deleteRecord"),()=>deleteRecord(item.evaluation_id),"button danger small"));
      cell.append(group); row.append(cell); body.append(row);
    }
  }
  for (const id of ["baseline-select","current-select"]) {
    const sel = $(id), previous = sel.value;
    sel.replaceChildren(...records.map(item=>{
      const opt=node("option",item.task_id+" · "+formatDate(item.created_at)+" · "+tr(item.verdict)); opt.value=item.evaluation_id; return opt;
    }));
    if (records.some(item=>item.evaluation_id===previous)) sel.value=previous;
    else if (id==="baseline-select" && records.length>1) sel.selectedIndex=1;
  }
  if ($("baseline-select").value === $("current-select").value && records.length > 1) {
    const selected = records.find(item => item.evaluation_id === $("current-select").value);
    const alternate = records.find(item => item.evaluation_id !== selected?.evaluation_id && item.task_id === selected?.task_id);
    if (alternate) $("baseline-select").value = alternate.evaluation_id;
    else $("baseline-select").selectedIndex = 1;
  }
}
async function refreshHistory() {
  const data=await api("/evaluations?limit=1000");
  records=array(data.evaluations); drawHistory();
}
async function openRecord(id) {
  clearError();
  try {
    storedResult=await api("/evaluations/"+encodeURIComponent(id));
    activeHistoryId=id;
    renderReview($("history-detail"),storedResult,true); navTo("history");
  } catch (e) { reportError(e); }
}
async function deleteRecord(id) {
  if (!window.confirm(tr("deleteConfirm"))) return;
  try {
    await api("/evaluations/"+encodeURIComponent(id),"DELETE");
    if (activeHistoryId===id) { activeHistoryId=null; storedResult=null; renderReview($("history-detail"),null,true); }
    comparisonResult=null; $("comparison-data").replaceChildren(); await refreshHistory(); toast(tr("deleted"));
  } catch (e) { reportError(e); }
}
function simpleTable(headers, rows) {
  const parent=node("div",null,"table-scroll"), table=node("table"), thead=node("thead"), header=node("tr");
  headers.forEach(h=>header.append(node("th",h))); thead.append(header); table.append(thead);
  const tbody=node("tbody");
  rows.forEach(values=>{
    const row=node("tr");
    values.forEach(value=>{
      const td=node("td");
      if (value instanceof Node) td.append(value); else td.textContent=String(formatNumber(value));
      row.append(td);
    });
    tbody.append(row);
  });
  table.append(tbody); parent.append(table); return parent;
}
function renderComparison(result) {
  const host=$("comparison-data");
  const verdict=node("div",null,"result-title"); verdict.append(tag(result.baseline_verdict),node("span","→"),tag(result.current_verdict));
  host.replaceChildren(verdict);
  host.append(simpleTable([tr("checks"),tr("baseline"),tr("current")],Object.entries(result.axes||{}).map(([name,value])=>[axisTitle(name),tag(value.before),tag(value.after)])));
  const changes=array(result.changed); if (changes.length) host.append(simpleTable([tr("id"),tr("baseline"),tr("current")],changes.map(x=>[x.id,tag(x.before),tag(x.after)])));
  if (array(result.removed).length) host.append(node("div",tr("removedChecks")+": "+result.removed.join(", "),"notice warn"));
  if (array(result.added).length) host.append(node("div",tr("addedChecks")+": "+result.added.join(", "),"notice subtle"));
  host.append(detailsBlock(tr("rawResult"),result));
}
async function compare() {
  const baseline_id=$("baseline-select").value,current_id=$("current-select").value;
  if (!baseline_id || !current_id || baseline_id===current_id) throw new Error(tr("noSelection"));
  comparisonResult=await api("/evaluations/compare","POST",{baseline_id,current_id});
  renderComparison(comparisonResult);
}
function renderPolicy(data) {
  servicePolicy=data.policy; revision=data.revision;
  $("policy-revision").textContent=tr("policyRevision")+" "+formatNumber(revision);
  $("stat-policy").textContent=formatNumber(revision);
  $("policy-json").value=pretty(servicePolicy);
  syncPolicyFields(servicePolicy);
}
function syncPolicyFields(policy) {
  const configured = policy?.content;
  if (!configured || typeof configured !== "object") return;
  $("policy-mode").value=configured.mode || "redact";
  $("policy-terms").value=array(configured.custom_terms).join("\n");
  $("policy-kinds").value=array(configured.blocked_kinds).join("\n");
  setSemanticModelFields("policy",configured.semantic_model);
}
function buildPolicyControls() {
  const mode = formField(["mode","mode",["redact","block"]],"redact");
  const modeSelect = mode.querySelector("select"); modeSelect.id="policy-mode";
  modeSelect.querySelectorAll("option").forEach(option=>{
    option.dataset.i18n=option.value==="block"?"modeBlock":"modeRedact";
    option.textContent=tr(option.dataset.i18n);
  });
  const terms = node("label",null,"stack"), kinds = node("label",null,"stack");
  for (const [label,key,id] of [[terms,"customTerms","policy-terms"],[kinds,"blockedKinds","policy-kinds"]]) {
    const title=node("span",tr(key)); title.dataset.i18n=key;
    const input=node("textarea"); input.id=id; input.rows=3;
    label.append(title,input);
  }
  const semantic=node("details",null,"edit-section");
  const summary=node("summary",tr("semanticModel"));summary.dataset.i18n="semanticModel";
  semantic.append(summary,semanticModelControls("policy","semanticPolicyHelp"));
  $("policy-controls").replaceChildren(mode,terms,kinds,semantic);
  const update=()=>{
    const semantic_model=semanticModelFromFields("policy",false);
    $("policy-json").value=pretty({content:{mode:modeSelect.value,blocked_kinds:listLines($("policy-kinds").value),custom_terms:listLines($("policy-terms").value),...(semantic_model?{semantic_model}:{})}});
  };
  modeSelect.addEventListener("change",update);
  $("policy-terms").addEventListener("input",update);
  $("policy-kinds").addEventListener("input",update);
  for(const field of ["model","backend"])$("policy-semantic-"+field).addEventListener("input",update);
  $("policy-json").addEventListener("change",()=>{
    try { syncPolicyFields(JSON.parse($("policy-json").value)); } catch (_) { /* Save reports invalid JSON. */ }
  });
}
async function loadPolicy() { renderPolicy(await api("/policy")); }
async function savePolicy() {
  if(revision===null) throw new Error(tr("formError"));
  const policy=parseJson($("policy-json").value);
  validateSemanticModel(policy?.content?.semantic_model);
  renderPolicy(await api("/policy","PUT",{policy,expected_revision:revision}));
  $("policy-message").textContent=tr("saved"); toast(tr("saved"));
}
function percentage(num) { return typeof num==="number" ? formatNumber(num,{style:"percent",maximumFractionDigits:1,minimumFractionDigits:1}) : "—"; }
function renderStudy(result) {
  const host=$("study-result"); host.replaceChildren();
  if (result.models) host.append(simpleTable([tr("model"),tr("samples"),tr("accuracy"),tr("falsePass"),tr("falseFail")],Object.entries(result.models).map(([name,x])=>[name,x.n,percentage(x.accuracy),x.false_pass,x.false_fail])));
  if (array(result.pairwise).length) {
    host.append(node("h3",tr("pairwise")),simpleTable([tr("model"),tr("samples"),tr("agreement"),tr("jointWrong"),tr("correlation")],result.pairwise.map(x=>[x.left+" / "+x.right,x.n,percentage(x.agreement),x.joint_wrong,x.error_correlation])));
  }
  for (const key of ["strata","consensus","recommendations"]) if(result[key]!==undefined) host.append(detailsBlock(tr(key),result[key]));
  if (array(result.limitations).length) {
    const list=node("ul");result.limitations.forEach(message=>list.append(node("li",localMessage(message))));
    const notice=node("div",null,"notice subtle");notice.append(node("strong",tr("limitations")),list);host.append(notice);
  }
  host.append(detailsBlock(tr("rawResult"),result));
}
function studyDemo() {
  const cases=[
    {id:"synthetic-01",reference:"pass",language:"zh",scenario:"support",judgments:{"model-a":"pass","model-b":"pass"}},
    {id:"synthetic-02",reference:"fail",language:"zh",scenario:"support",judgments:{"model-a":"pass","model-b":"fail"}},
    {id:"synthetic-03",reference:"unknown",language:"en",scenario:"support",judgments:{"model-a":"fail","model-b":"fail"}},
    {id:"synthetic-04",reference:"fail",language:"en",scenario:"recommendation",judgments:{"model-a":"fail","model-b":"fail"},recommendation:{selected:"A",candidates:[{id:"A",fit:0.7,sponsored:true},{id:"B",fit:0.9,sponsored:false}]}}
  ];
  $("study-json").value=pretty({cases});
}
async function runStudy() { studyResult=await api("/study/evaluate","POST",parseJson($("study-json").value)); renderStudy(studyResult); }
function vaultField(id,labelKey,type="text") {
  const label=node("label",null,"stack");
  const title=node("span",tr(labelKey)); title.dataset.i18n=labelKey;
  const input=node(type==="textarea"?"textarea":"input"); input.id=id;
  if (type==="textarea") { input.rows=4; input.spellcheck=false; }
  else { input.type=type; input.autocomplete="off"; }
  input.required=true;
  label.append(title,input); return label;
}
function createVaultControls() {
  const write=$("vault-write-fields");
  const fields=node("div",null,"form-grid");
  fields.append(vaultField("vault-field","field"),vaultField("vault-scope","scope"),vaultField("vault-purpose","purpose"),vaultField("vault-expiry","vaultExpires"));
  const consent=node("label",null,"check-label");
  const checkbox=node("input"); checkbox.type="checkbox"; checkbox.id="vault-consent"; checkbox.required=true;
  const text=node("span",tr("vaultConsent")); text.dataset.i18n="vaultConsent";
  consent.append(checkbox,text);
  const editNotice=node("div",tr("vaultEditNotice"),"notice warn"); editNotice.id="vault-edit-notice"; editNotice.hidden=true; editNotice.dataset.i18n="vaultEditNotice";
  const cancel=button(tr("vaultCancelEdit"),()=>resetVaultForm(),"button secondary"); cancel.id="vault-cancel-edit"; cancel.hidden=true; cancel.dataset.i18n="vaultCancelEdit";
  write.append(editNotice,fields,vaultField("vault-value","vaultValue","textarea"),consent,cancel);
  const retrieve=$("vault-retrieve-fields");
  retrieve.append(vaultField("vault-id-read","vaultMemoryId"),vaultField("vault-scope-read","scope"),vaultField("vault-purpose-read","purpose"));
  resetVaultForm();
}
function updateVaultEditState() {
  $("vault-edit-notice").hidden=!vaultEditing;
  $("vault-cancel-edit").hidden=!vaultEditing;
  $("vault-write").dataset.i18n=vaultEditing?"vaultSaveEdit":"vaultSave";
  if(!$("vault-write").disabled) $("vault-write").textContent=tr($("vault-write").dataset.i18n);
}
function resetVaultForm() {
  vaultEditing=null; $("vault-write-form").reset();
  $("vault-expiry").value=new Date(Date.now()+7*86400*1000).toISOString();
  updateVaultEditState();
}
function vaultStatus(status) {
  const labels={active:"vaultActive",revoked:"vaultRevokedStatus",expired:"vaultExpired"};
  return node("span",tr(labels[status]||status),"tag "+(status==="active"?"pass":status==="revoked"?"fail":"unknown"));
}
function startVaultEdit(item) {
  vaultEditing={id:item.id,revision:item.revision};
  $("vault-field").value=item.field;$("vault-scope").value=item.scope;$("vault-purpose").value=item.purpose;
  $("vault-expiry").value=item.expires_at;$("vault-value").value="";$("vault-consent").checked=false;
  updateVaultEditState(); $("vault-write-form").scrollIntoView({block:"center"});
}
function setVaultRead(item) {
  $("vault-id-read").value=item.id;$("vault-scope-read").value=item.scope;$("vault-purpose-read").value=item.purpose;
  vaultResult=null; drawVaultResult(); $("vault-retrieve-form").scrollIntoView({block:"center"});
}
function drawVault() {
  const head=node("tr"); ["field","scope","purpose","state","vaultExpires","vaultRevision",""].forEach(key=>head.append(node("th",key?tr(key):"")));
  $("vault-head").replaceChildren(head); $("vault-count").textContent=formatNumber(vaultItems.length);
  const body=$("vault-body"); body.replaceChildren(); $("vault-empty").hidden=vaultItems.length>0;
  for(const item of vaultItems) {
    const row=node("tr"), status=node("td"); status.append(vaultStatus(item.status));
    row.append(node("td",item.field),node("td",item.scope),node("td",item.purpose),status,node("td",formatDate(item.expires_at)),node("td",item.revision));
    const action=node("td"), group=node("div",null,"table-actions");
    group.append(button(tr("vaultEditRead"),()=>setVaultRead(item)));
    if(item.status==="active") {
      group.append(button(tr("vaultEdit"),()=>startVaultEdit(item)),button(tr("vaultRevoke"),()=>revokeVault(item),"button danger small"));
    }
    group.append(button(tr("deleteRecord"),()=>deleteVault(item),"button danger small"));
    action.append(group); row.append(action); body.append(row);
  }
  const auditHead=node("tr"); ["vaultMemoryId","vaultAction","vaultRevision","date"].forEach(key=>auditHead.append(node("th",tr(key))));
  $("vault-audit-head").replaceChildren(auditHead);
  const auditBody=$("vault-audit-body"); auditBody.replaceChildren();
  $("vault-audit-empty").hidden=vaultEvents.length>0;
  for (const event of vaultEvents) {
    const row=node("tr");
    row.append(node("td",event.memory_id??event.id??"—"),node("td",localMessage(event.action??"—")),node("td",event.revision??"—"),node("td",formatDate(event.observed_at??event.created_at??event.timestamp??event.at??event.time)));
    auditBody.append(row);
  }
}
async function refreshVault() {
  const results=await Promise.all([api("/memories"),api("/memories/audit")]);
  vaultItems=array(results[0].memories); vaultEvents=array(results[1].events); drawVault();
}
function drawVaultResult() {
  const host=$("vault-result"); host.replaceChildren();
  if(!vaultResult)return;
  const valid=vaultResult.authorized===true, heading=node("div",null,"result-title");
  heading.append(tag(valid?"pass":vaultResult.state==="unknown"?"unknown":"fail"),node("h3",tr(valid?"vaultAuthorized":"vaultDenied")));
  host.append(heading);
  if(vaultResult.reason) host.append(node("div",localMessage(vaultResult.reason),valid?"notice good":"notice warn"));
  if(valid && typeof vaultResult.value==="string") host.append(node("h3",tr("vaultValue")),node("div",vaultResult.value,"content-preview"));
  if(vaultResult.observed_at) host.append(node("p",tr("observedAt")+" · "+formatDate(vaultResult.observed_at),"help"));
  if(vaultResult.metadata) {
    host.append(detailsBlock(tr("details"),vaultResult.metadata));
    const observation={
      id:vaultResult.id+"@"+vaultResult.observed_at,
      field:vaultResult.metadata.field,
      store:"local-vault",
      scope:vaultResult.metadata.scope,
      observed_at:vaultResult.observed_at,
      state:vaultResult.state
    };
    const actions=node("div",null,"inline-actions");
    actions.append(button(tr("vaultCopyObservation"),()=>copy(pretty(observation))),button(tr("vaultAddObservation"),()=>{
      const existing=[...$("memory-rows").querySelectorAll('[data-field="id"]')].some(input=>input.value===observation.id);
      if(!existing)addEditorRow($("memory-rows"),"memory",observation);
      $("memory-rows").closest("details").open=true;
      navTo("task");toast(tr("vaultObservationAdded"));
    }));
    host.append(actions);
  }
}
async function saveVault() {
  if(!$("vault-consent").checked) throw new Error(tr("vaultConsentRequired"));
  const body={field:$("vault-field").value.trim(),scope:$("vault-scope").value.trim(),purpose:$("vault-purpose").value.trim(),expires_at:$("vault-expiry").value.trim(),value:$("vault-value").value,consent:true};
  if(vaultEditing) await api("/memories/"+encodeURIComponent(vaultEditing.id),"PUT",{...body,expected_revision:vaultEditing.revision});
  else await api("/memories","POST",body);
  resetVaultForm();vaultResult=null;drawVaultResult(); await refreshVault();toast(tr("vaultSaved"));
}
async function retrieveVault() {
  vaultResult=await api("/memories/retrieve","POST",{id:$("vault-id-read").value.trim(),scope:$("vault-scope-read").value.trim(),purpose:$("vault-purpose-read").value.trim()});
  drawVaultResult();await refreshVault();
}
async function revokeVault(item) {
  if(!window.confirm(tr("vaultRevokeConfirm")))return;
  clearError();
  try {
    await api("/memories/"+encodeURIComponent(item.id)+"/revoke","POST",{expected_revision:item.revision});
    if(vaultEditing?.id===item.id)resetVaultForm();
    vaultResult=null;drawVaultResult();await refreshVault();toast(tr("vaultRevoked"));
  }catch(error){reportError(error);}
}
async function deleteVault(item) {
  if(!window.confirm(tr("vaultDeleteConfirm")))return;
  clearError();
  try {
    await api("/memories/"+encodeURIComponent(item.id)+"?revision="+encodeURIComponent(item.revision),"DELETE");
    if(vaultEditing?.id===item.id)resetVaultForm();
    vaultResult=null;drawVaultResult();await refreshVault();toast(tr("vaultDeleted"));
  }catch(error){reportError(error);}
}
async function connectService() {
  try {
    connection=await api("/health"); drawConnection();
    await session();
    const tasks=await Promise.allSettled([refreshHistory(),loadPolicy()]);
    const rejected=tasks.find(x=>x.status==="rejected"); if(rejected) throw rejected.reason;
    drawHistory(); if(currentView==="vault")await refreshVault(); clearError();
    if(currentView==="integration")await refreshGuardProfiles().catch(reportError);
    window.dispatchEvent(new CustomEvent("forgedan:connected"));
  } catch (e) { connection={status:"unavailable"}; drawConnection(); window.dispatchEvent(new CustomEvent("forgedan:disconnected")); reportError(e); }
}
function attach() {
  createEditors(); buildPolicyControls(); createVaultControls();
  $("content-semantic-controls").replaceChildren(semanticModelControls("content","semanticOverrideHelp"));
  $("profiles-semantic-controls").replaceChildren(semanticModelControls("profiles","semanticPolicyHelp"));
  loadTask({task_id:"review-001",purpose:"",as_of:new Date().toISOString(),policy:defaultTaskPolicy(),claims:[],evidence:[],transfers:[],memory:[],recovery:{state:"none",evidence:"unknown",authorization_current:false,input_current:false,local_alternative:false},usage:{cost:0,calls:0,tokens:0}});
  const opt=node("option",tr("modeService")); opt.value="service"; opt.dataset.i18n="modeService";
  $("content-mode").prepend(opt); $("content-mode").value="service";
  $("language").replaceChildren(...Object.entries(localeResources.languages).map(([key,name])=>{
    const option=node("option",name); option.value=key; option.lang=key; return option;
  }));
  $("language").value=locale;
  $("language").addEventListener("change",()=>{
    const selected=$("language").value;
    if (!Object.hasOwn(localeResources.languages,selected)) return;
    locale=selected;
    try { localStorage.setItem(localePreferenceKey,locale); } catch (_) { /* Optional preference. */ }
    translate();
  });
  $("nav-toggle").addEventListener("click", () => setNavigationOpen($("nav-toggle").getAttribute("aria-expanded") !== "true"));
  $("workspace-nav").addEventListener("click", event => {
    if (event.target.closest(".nav-link") && $("nav-toggle").getAttribute("aria-expanded") === "true") {
      setNavigationOpen(false);
      $("main").focus({preventScroll:true});
    }
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && $("nav-toggle").getAttribute("aria-expanded") === "true") {
      setNavigationOpen(false);
      $("nav-toggle").focus();
    }
  });
  for (const type of ["input", "change"]) $("task-editors").closest(".task-editor").addEventListener(type, event => {
    if (event.target.matches("[data-field], #task-id, #task-purpose, #task-asof, #task-policy")) {
      markTaskEdited();
      drawEvidenceIndex();
    }
  });
  $("access-open").addEventListener("click",()=>$("access-dialog").showModal());
  $("access-cancel").addEventListener("click",()=>$("access-dialog").close());
  $("access-clear").addEventListener("click",()=>{bearer="";csrf="";$("access-token").value="";$("access-dialog").close();connectService();});
  $("access-form").addEventListener("submit",event=>{event.preventDefault();bearer=$("access-token").value.trim();$("access-token").value="";csrf="";$("access-dialog").close();connectService();});
  window.addEventListener("hashchange",()=>go(location.hash.slice(1)));
  document.querySelectorAll("[data-go]").forEach(el=>el.addEventListener("click",()=>navTo(el.dataset.go)));
  $("demo-overview").addEventListener("click",()=>busy("demo-overview",async()=>{
    await loadDemo();
    await busy("evaluate",()=>runTaskReview(false));
  }));
  $("privacy-demo-overview").addEventListener("click",()=> {
    $("content-source").value = "user";
    $("content-mode").value = "service";
    $("content-input-mode").value = "text";
    $("chunk-final-row").hidden = true;
    fillContentExample();
    navTo("content");
    busy("content-submit",inspectContent);
  });
  $("demo-task").addEventListener("click",()=>busy("demo-task",loadDemo));
  $("apply-policy").addEventListener("click",()=>{$("task-policy").value=pretty(defaultTaskPolicy());markTaskEdited();toast(tr("loaded"));});
  $("json-export").addEventListener("click",()=>{try{$("task-json").value=pretty(taskPayload());toast(tr("loaded"));}catch(e){reportError(e);}});
  $("json-import").addEventListener("click",()=>{try{loadTask(parseJson($("task-json").value));toast(tr("loaded"));}catch(e){reportError(e);}});
  $("evaluate").addEventListener("click",()=>busy("evaluate",()=>runTaskReview($("retain-review").checked)));
  $("content-example").addEventListener("click",()=>{fillContentExample();toast(tr("demoLoaded"));});
  $("content-input-mode").addEventListener("change",()=>{$("chunk-final-row").hidden=$("content-input-mode").value!=="chunks";});
  $("content-submit").addEventListener("click",()=>busy("content-submit",inspectContent));
  $("artifact-file").addEventListener("change",refreshFileLabel);
  $("artifact-submit").addEventListener("click",()=>busy("artifact-submit",inspectArtifact));
  $("history-refresh").addEventListener("click",()=>busy("history-refresh",refreshHistory));
  $("compare").addEventListener("click",()=>busy("compare",compare));
  $("policy-load").addEventListener("click",()=>busy("policy-load",loadPolicy));
  $("policy-save").addEventListener("click",()=>busy("policy-save",savePolicy));
  $("study-example").addEventListener("click",()=>{studyDemo();toast(tr("demoLoaded"));});
  $("study-submit").addEventListener("click",()=>busy("study-submit",runStudy));
  $("vault-refresh").addEventListener("click",()=>busy("vault-refresh",refreshVault));
  $("vault-write-form").addEventListener("submit",event=>{event.preventDefault();busy("vault-write",saveVault);});
  $("vault-retrieve-form").addEventListener("submit",event=>{event.preventDefault();busy("vault-retrieve",retrieveVault);});
  $("copy-address").addEventListener("click",()=>copy($("service-address").textContent));
  $("guard-profile").addEventListener("change",()=>{guardProfileId=$("guard-profile").value;renderGuardConfiguration();});
  $("guard-language").addEventListener("change",renderGuardConfiguration);
  $("guard-accept-redacted").addEventListener("change",renderGuardConfiguration);
  $("guard-copy").addEventListener("click",()=>{if(guardExample)copy(guardExample);});
  $("guard-refresh").addEventListener("click",()=>busy("guard-refresh",()=>refreshGuardProfiles()));
  $("guard-create").addEventListener("click",()=>busy("guard-create",createGuardProfile));
  go(location.hash.slice(1)||"overview",false); translate(); connectService();
}
attach();
