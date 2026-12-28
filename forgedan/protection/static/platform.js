"use strict";
{
  const routeNames = new Set(["overview", "projects", "acceptance", "observation"]);
  const projectSelects = ["platform-project-select", "platform-task-project", "platform-observe-project"];
  const taskSelects = ["platform-task-select", "platform-observe-task"];
  const pageErrors = {
    overview: "platform-home-error",
    projects: "platform-projects-error",
    acceptance: "platform-acceptance-error",
    observation: "platform-observation-error"
  };
  const verdictKeys = {
    accepted: "platformAccepted", failed: "platformFailed", insufficient: "platformInsufficient"
  };
  const conditionKeys = {
    supported: "platformSupported", contradicted: "platformContradicted", insufficient: "platformInsufficient"
  };
  const jobKeys = {
    queued: "platformQueued", running: "platformRunning", retry_wait: "platformRetryWait",
    failed: "platformJobFailed", completed: "platformJobCompleted", cancelled: "platformJobCancelled"
  };
  const eventKeys = {
    "task.started": "platformTaskStarted", "task.ended": "platformTaskEnded",
    "agent.claim": "platformAgentClaim", "agent.span": "platformAgentSpan",
    "artifact.observed": "platformArtifactEvent", "ci.observed": "platformCIEvent",
    "guard.decision.recorded": "platformGuardEvent"
  };
  const pendingJobs = new Set(["queued", "running", "retry_wait"]);
  const selectKey = "forgedan.platform.project";
  const taskKey = "forgedan.platform.task";
  function readPreference(key) {
    try { return sessionStorage.getItem(key) || ""; } catch (_) { return ""; }
  }
  function savePreference(key, value) {
    try {
      if (value) sessionStorage.setItem(key, value);
      else sessionStorage.removeItem(key);
    } catch (_) {}
  }

  let projects = [], sources = [], tasks = [], registeredRepos = [];
  let projectId = readPreference(selectKey), taskId = readPreference(taskKey);
  let detail = null, draftCriteria = [], draftSequence = 0;
  let sourceSetup = null, syncSummary = null, focusedEvent = "";
  let loading = false, action = "", initialized = false, repoUnavailable = false;
  let requestEpoch = 0, pollTimer = null, pollUntil = 0, visibleEvents = 30;
  let loadError = null;
  const messages = {};

  const request = (path, method = "GET", body) => api("/platform" + path, method, body, "v2");
  const projectPath = () => "/projects/" + encodeURIComponent(projectId);
  const taskPath = () => projectPath() + "/tasks/" + encodeURIComponent(taskId);
  const sourcePath = id => projectPath() + "/sources/" + encodeURIComponent(id);
  const currentProject = () => projects.find(project => project.project_id === projectId);
  const available = value => value !== undefined && value !== null && value !== "";
  const positive = value => Number.isSafeInteger(value) && value > 0;
  function activeSource(source) { return source.active === true; }

  function projectSelected(value) {
    if (value === projectId) return;
    projectId = value;
    taskId = "";
    savePreference(selectKey, projectId);
    savePreference(taskKey, "");
    resetProjectDetails();
  }
  function taskSelected(value) {
    if (taskId === value) return;
    taskId = value;
    savePreference(taskKey, taskId);
    detail = null;
    syncSummary = null;
    focusedEvent = "";
    visibleEvents = 30;
  }
  function resetProjectDetails() {
    sources = [];
    tasks = [];
    detail = null;
    sourceSetup = null;
    syncSummary = null;
    focusedEvent = "";
    draftCriteria = [];
    draftSequence = 0;
    visibleEvents = 30;
    $("platform-task-title").value = "";
    $("platform-source-name").value = "";
    $("platform-run-id").value = "";
  }
  function clearPoll() {
    if (pollTimer !== null) window.clearTimeout(pollTimer);
    pollTimer = null;
  }
  function clearMessage(view) { delete messages[view]; }
  function setMessage(view, text, technical) {
    messages[view] = {text, technical};
  }
  function renderErrors() {
    for (const [view, id] of Object.entries(pageErrors)) {
      const host = $(id);
      const message = messages[view] || (loadError && {text:"platformUnavailable", technical:loadError.message});
      host.hidden = !message;
      host.replaceChildren();
      if (!message) continue;
      host.append(node("p", tr(message.text)));
      if (message.technical) host.append(detailsBlock(tr("details"), localMessage(message.technical)));
    }
  }
  function option(value, label) {
    const item = node("option", label);
    item.value = value;
    return item;
  }
  function fillSelect(id, rows, key, label, chosen, prompt) {
    const select = $(id), before = select.value;
    select.replaceChildren(option("", tr(prompt)), ...rows.map(row => option(key(row), label(row))));
    select.value = chosen || before;
    if (!rows.some(row => key(row) === chosen)) select.value = "";
  }
  function projectLabel(project) { return project.name || project.project_id; }
  function taskLabel(task) { return task.title || task.task_id; }
  function sourceLabel(source) { return source.repo || source.name || source.source_id; }
  function sourceKindLabel(kind) {
    return tr(kind === "github" ? "platformGithubSource" : kind === "agent" ? "platformAgentSource" : "unknown");
  }
  function safeDate(value) { return available(value) ? formatDate(value) : "—"; }
  function facts(entries, cls = "platform-facts") {
    const list = node("dl", null, cls);
    for (const [label,value] of entries) {
      if (!available(value)) continue;
      const row = node("div"), dd = node("dd");
      if (value instanceof Node) dd.append(value);
      else dd.textContent = typeof value === "number" ? formatNumber(value) : String(value);
      row.append(node("dt",label),dd);
      list.append(row);
    }
    return list;
  }
  function stateBadge(key, style = "neutral") {
    return node("span",tr(key),"tag " + style);
  }
  function jobBadge(status) {
    return stateBadge(jobKeys[status] || "unknown", status === "failed" ? "fail" : pendingJobs.has(status) ? "unknown" : "neutral");
  }
  function taskSummary(task) {
    if (loadError) return {key:"platformUnavailable",style:"unknown"};
    const evaluation = task?.latest_evaluation;
    if (!evaluation) return {key:"platformNotEvaluated",style:"neutral"};
    if (evaluation.stale === true || evaluation.current === false || evaluation.task_revision !== task.task_revision) {
      return {key:"platformStale",style:"unknown"};
    }
    return {
      key: verdictKeys[evaluation.verdict] || "platformInsufficient",
      style: evaluation.verdict === "accepted" ? "pass" : evaluation.verdict === "failed" ? "fail" : "unknown"
    };
  }
  function note(key, style = "subtle") { return node("p",tr(key),"notice "+style); }
  function empty(host, title, description) {
    emptyResult(host,title,description,"⌁");
  }
  function stat(label,value) {
    const item = node("div",null,"platform-stat");
    item.append(node("strong",available(value) ? value : "—"),node("span",tr(label)));
    return item;
  }
  function renderHome() {
    const host = $("platform-home-summary");
    host.replaceChildren();
    if (!initialized && !loadError && (loading || connection?.status === "ok")) {
      empty(host,"connecting","platformLoading");
      return;
    }
    if (loadError || !initialized) {
      empty(host,"platformUnavailable","platformUnavailableHelp");
      return;
    }
    if (!initialized || !currentProject()) {
      empty(host,"platformNoProjects","platformStartHelp");
      return;
    }
    host.append(node("h3",projectLabel(currentProject())));
    const list = node("div",null,"platform-stats");
    list.append(stat("platformProjectCount",projects.length),stat("platformActiveSources",sources.filter(activeSource).length),stat("platformTaskCount",tasks.length));
    if (tasks.length) {
      list.append(stat("platformPendingTasks",tasks.filter(task => taskSummary(task).key !== "platformAccepted").length));
    }
    host.append(list);
    if (!tasks.length) host.append(note("platformNoTasksHelp"));
    else host.append(note("platformCoverageBoundary"));
  }
  function renderProject() {
    const project = currentProject(), host = $("platform-project-summary");
    host.replaceChildren();
    if (project) {
      host.append(node("strong", projectLabel(project)),node("p",project.project_id,"platform-id"));
    } else host.append(node("p",tr("platformNoProjects"),"help"));
  }
  function sourceCard(source) {
    const card = node("article",null,"platform-source-card");
    const head = node("div",null,"platform-row-head");
    head.append(node("strong",sourceLabel(source)),stateBadge(activeSource(source)?"platformSourceActive":"platformSourceRevoked",activeSource(source)?"neutral":"unknown"));
    card.append(head,node("p",sourceKindLabel(source.kind),"help"));
    card.append(facts([
      [tr("platformSourceId"),node("code",source.source_id)],
      [tr("platformRepositoryId"),source.repository_id],
      [tr("date"),safeDate(source.created_at)]
    ]));
    if (activeSource(source)) {
      const actions = node("div",null,"inline-actions");
      if (source.kind === "agent") actions.append(button(tr("platformSetupSource"),()=>{
        sourceSetup = {source};
        renderSourceSetup();
      },"button secondary small"));
      const revoke = button(tr("platformRevokeSource"),()=>revokeSource(source),"button quiet small");
      revoke.disabled=Boolean(action)||loading;
      actions.append(revoke);
      card.append(actions);
    }
    return card;
  }
  function renderSources() {
    const list = $("platform-source-list");
    if (loading && currentProject() && !sources.length) empty(list,"connecting","platformLoading");
    else if (!currentProject()) empty(list,"platformNoProjects","platformSelectProjectHelp");
    else if (!sources.length) empty(list,"platformNoSources","platformNoSourcesHelp");
    else list.replaceChildren(...sources.map(sourceCard));
  }
  function sdkExample(source) {
    const origin = JSON.stringify(location.origin);
    const p = JSON.stringify(projectId), sid = JSON.stringify(source.source_id);
    return [
      "import os",
      "from forgedan.protection.client import ProtectionClient",
      "",
      "client = ProtectionClient("+origin+")",
      "",
      "def record_task_start(task_id, session_id, trace_id, event_id):",
      "    collector = client.event_collector(",
      "        project_id="+p+",",
      "        source_id="+sid+",",
      '        source_token=os.environ["FORGEDAN_SOURCE_TOKEN"],',
      "        task_id=task_id, session_id=session_id, trace_id=trace_id,",
      "    )",
      "    return collector.submit([collector.task_started(event_id)])"
    ].join("\n");
  }
  function renderSourceSetup() {
    const host = $("platform-source-setup");
    host.replaceChildren();
    if (!sourceSetup || sourceSetup.source.project_id!==projectId) return;
    const source=sourceSetup.source;
    const card=node("section",null,"platform-source-setup");
    card.append(node("h3",tr("platformSourceSetupTitle")),node("p",tr("platformAgentInstruction"),"help"));
    card.append(facts([
      [tr("platformProjectId"),node("code",projectId)],
      [tr("platformSourceId"),node("code",source.source_id)],
      [tr("platformEndpoint"),location.origin+"/api/v2/platform/events/batch"]
    ]));
    if (sourceSetup.token) {
      card.append(note("platformTokenOnce","warn"));
      const tokenLine=node("div",null,"platform-token-line");
      tokenLine.append(node("code",sourceSetup.token),button(tr("copy"),()=>{if(sourceSetup?.token)copy(sourceSetup.token);},"button secondary small"));
      card.append(tokenLine);
    } else card.append(note("platformTokenUnavailable"));
    const code=sdkExample(source), codeBlock=node("pre",code,"guard-code");
    codeBlock.tabIndex=0;
    card.append(node("h3",tr("platformSdkExample")),codeBlock,button(tr("copy"),()=>copy(code),"button secondary small"));
    card.append(note("platformEventBoundary"));
    host.append(card);
  }
  function renderRepositorySelectors() {
    const githubList=registeredRepos.filter(repo=>!sources.some(source=>activeSource(source)&&source.kind==="github"&&source.repo?.toLowerCase()===repo.toLowerCase()));
    const old=$("platform-github-repo").value;
    fillSelect("platform-github-repo",githubList,row=>row,row=>row,old,"platformChooseRepo");
    const githubStatus = $("platform-github-bind-form").querySelector(".platform-repo-status");
    if (githubStatus) githubStatus.remove();
    if (repoUnavailable || !githubList.length) {
      const message = node("p",tr(repoUnavailable?"platformRepoUnavailable":"platformNoRegisteredRepo"),"help platform-repo-status");
      $("platform-github-bind-form").append(message);
    }
    const eligible=sources.filter(source=>activeSource(source)&&source.kind==="github"&&positive(source.repository_id));
    const oldSource=$("platform-criterion-source").value;
    fillSelect("platform-criterion-source",eligible,row=>row.source_id,sourceLabel,
      eligible.some(source=>source.source_id===oldSource)?oldSource:eligible[0]?.source_id,"platformChooseRepo");
  }
  function repoValid(repo) {
    return typeof repo==="string"&&/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repo)&&repo.split("/").every(part=>part!=="."&&part!=="..");
  }
  function runLink(repo,runId,attempt) {
    if (!repoValid(repo)||!positive(runId)||!positive(attempt)) return node("code",String(runId||"—"));
    const anchor=node("a",tr("platformRun")+" "+runId+" / "+tr("platformAttempt")+" "+attempt,"text-link");
    anchor.href="https://github.com/"+repo.split("/").map(encodeURIComponent).join("/")+"/actions/runs/"+runId+"/attempts/"+attempt;
    anchor.target="_blank";anchor.rel="noopener noreferrer";
    return anchor;
  }
  function commitLink(repo,sha) {
    if (!repoValid(repo)||typeof sha!=="string"||!(/^[0-9a-f]{40}$/.test(sha))) return node("code",sha||"—");
    const link=node("a",sha,"text-link platform-id");
    link.href="https://github.com/"+repo.split("/").map(encodeURIComponent).join("/")+"/commit/"+sha;
    link.target="_blank";link.rel="noopener noreferrer";return link;
  }
  function parseRun(value,repo) {
    const raw=value.trim();
    if (/^[1-9]\d*$/.test(raw)&&positive(Number(raw))) return {id:Number(raw)};
    try {
      const url=new URL(raw);
      const match=url.pathname.match(/^\/([^/]+)\/([^/]+)\/actions\/runs\/([1-9]\d*)(?:\/attempts\/([1-9]\d*))?\/?$/);
      if (url.protocol!=="https:"||url.hostname!=="github.com"||url.port||url.username||url.password||
          !match||decodeURIComponent(match[1]+"/"+match[2]).toLowerCase()!==repo.toLowerCase()||
          !positive(Number(match[3]))||(match[4]&&!positive(Number(match[4])))) return null;
      return {id:Number(match[3]),attempt:match[4]?Number(match[4]):null};
    } catch (_) { return null; }
  }
  function renderDraftCriteria() {
    const host=$("platform-criteria-editor");
    host.replaceChildren();
    if (!draftCriteria.length) {
      host.append(node("p",tr("platformNoCriteria"),"help"));
      return;
    }
    for (const criterion of draftCriteria) {
      const {data,repo,observed}=criterion;
      const item=node("article",null,"platform-criterion-draft");
      const title=node("div",null,"platform-row-head");
      const remove=button(tr("remove"),()=>{
        if(action||loading)return;
        draftCriteria=draftCriteria.filter(row=>row!==criterion);
        renderDraftCriteria();renderControls();
      },"button quiet small");
      remove.disabled=Boolean(action)||loading;
      title.append(node("strong",tr("platformCISuccess")),remove);
      item.append(title,facts([
        [tr("githubRepository"),repo],
        [tr("repoRiskCommit"),commitLink(repo,data.sha)],
        [tr("platformCIRecord"),runLink(repo,data.run_id,data.attempt)],
        [tr("platformObservedStatus"),runStatusText(observed.status,observed.conclusion)],
        [tr("observedAt"),safeDate(observed.observed_at)]
      ]));
      host.append(item);
    }
  }
  function renderTaskList() {
    const host=$("platform-task-list");
    if (!currentProject()) { empty(host,"platformNoProjects","platformSelectProjectHelp");return; }
    if (!tasks.length) { empty(host,loading?"connecting":"platformNoTasks",loading?"platformLoading":"platformNoTasksHelp");return; }
    host.replaceChildren();
    for (const task of tasks) {
      const b=button("",()=>{if(action||loading)return;taskSelected(task.task_id);refreshDetail(true);},"platform-task-row");
      b.disabled=Boolean(action)||loading;
      b.classList.toggle("selected",task.task_id===taskId);
      if (task.task_id===taskId)b.setAttribute("aria-current","true");
      const title=node("strong",taskLabel(task));
      const state=taskSummary(task);
      b.append(title,stateBadge(state.key,state.style),node("small",safeDate(task.updated_at||task.created_at)));
      host.append(b);
    }
  }
  function latestEvaluation() {
    if (!detail?.task) return null;
    const summaries=array(detail.evaluations);
    const id=detail.task.latest_evaluation?.evaluation_id;
    return summaries.find(item=>item.evaluation_id===id)||
      [...summaries].sort((a,b)=>String(b.created_at||"").localeCompare(String(a.created_at||"")))[0]||null;
  }
  function eventIndex() {
    const items=new Map();
    for (const event of [...array(detail?.events),...array(detail?.evidence),...array(detail?.claims),...array(detail?.artifacts)]) {
      if (event?.event_id) items.set(event.event_id,event);
    }
    return items;
  }
  function evaluationView() {
    const evaluation=latestEvaluation(), task=detail?.task;
    const pending=array(detail?.jobs).some(job=>pendingJobs.has(job.status));
    if (!evaluation || !task) return {evaluation,key:pending?"platformWaitingEvaluation":"platformNotEvaluated",style:"neutral",current:false};
    if (evaluation.stale===true||evaluation.current===false||evaluation.task_revision!==task.task_revision) return {evaluation,key:"platformStale",style:"unknown",current:false};
    if (pending) return {evaluation,key:"platformWaitingEvaluation",style:"unknown",current:false};
    const evidence=eventIndex();
    if (evaluation.verdict==="accepted" && (!array(task.criteria).length||array(task.criteria).some(criterion=>{
      const result=array(evaluation.criteria).find(item=>item.criterion_id===criterion.criterion_id);
      return result?.status!=="supported"||!array(result.evidence_ids).some(id=>evidence.has(id));
    }))) return {evaluation,key:"platformEvidenceUnavailable",style:"unknown",current:false};
    return {evaluation,key:verdictKeys[evaluation.verdict]||"platformInsufficient",
      style:evaluation.verdict==="accepted"?"pass":evaluation.verdict==="failed"?"fail":"unknown",current:true};
  }
  function sourceForCriterion(criterion) {
    return sources.find(source=>source.kind==="github"&&source.repository_id===criterion.repository_id);
  }
  function exhibitEvidence(id) {
    focusedEvent=id;
    if (currentView!=="observation") navTo("observation");
    else { renderObservation(); focusEvent(); }
  }
  function renderCondition(criterion,result,current) {
    const card=node("article",null,"platform-condition");
    const status=current&&result?result.status:null;
    card.dataset.conditionStatus=status||"unknown";
    const head=node("div",null,"platform-row-head");
    head.append(node("h3",tr("platformCISuccess")),stateBadge(status?conditionKeys[status]||"platformInsufficient":"platformNotEvaluated",
      status==="supported"?"pass":status==="contradicted"?"fail":"unknown"));
    card.append(head);
    const source=sourceForCriterion(criterion),repo=source?.repo;
    card.append(facts([
      [tr("platformCriterionId"),node("code",criterion.criterion_id)],
      [tr("githubRepository"),repo||criterion.repository_id],
      [tr("repoRiskCommit"),commitLink(repo,criterion.sha)],
      [tr("platformCIRecord"),runLink(repo,criterion.run_id,criterion.attempt)]
    ]));
    if (result&&current) {
      card.append(note(status==="supported"?"platformSupportedHelp":status==="contradicted"?"platformContradictedHelp":"platformInsufficientHelp",status==="supported"?"subtle":"warn"));
      const index=eventIndex(), refs=array(result.evidence_ids);
      if (refs.length) {
        const refList=node("div",null,"platform-reference-list");
        refList.append(node("strong",tr("platformEvidenceRefs")));
        for (const id of refs) {
          const event=index.get(id);
          if (event) {
            const link=button(tr("platformViewEvidence")+" · "+id,()=>exhibitEvidence(id),"button secondary small");
            refList.append(link);
          }
          else refList.append(node("code",id+" · "+tr("platformEvidenceUnavailable")));
        }
        card.append(refList);
      }
    } else card.append(node("p",tr("platformAwaitEvidence"),"help"));
    return card;
  }
  function renderTaskDetail() {
    const host=$("platform-task-detail");
    $("platform-task-actions").hidden=!detail;
    $("platform-copy-task").disabled=!detail||!latestEvaluation();
    if (!detail?.task) {
      empty(host,taskId&&loading?"connecting":"platformNoTaskSelected",taskId&&loading?"platformLoading":"platformSelectTaskHelp");
      return;
    }
    const task=detail.task,view=evaluationView();
    const title=node("div",null,"platform-row-head");
    title.append(node("h3",taskLabel(task)),stateBadge(view.key,view.style));
    host.replaceChildren(title);
    const next=view.key==="platformAccepted"?"platformAcceptedHelp":view.key==="platformFailed"?"platformFailedHelp":
      view.key==="platformStale"?"platformStaleHelp":view.key==="platformWaitingEvaluation"?"platformWaitingHelp":"platformInsufficientHelp";
    host.append(note(next,view.key==="platformAccepted"?"subtle":"warn"));
    const conditions=node("div",null,"platform-condition-list");
    conditions.append(node("h3",tr("platformCriteria")));
    for (const criterion of array(task.criteria)) {
      const result=array(view.evaluation?.criteria).find(item=>item.criterion_id===criterion.criterion_id);
      conditions.append(renderCondition(criterion,result,view.current));
    }
    if (!array(task.criteria).length) conditions.append(note("platformNoCriteria"));
    host.append(conditions);
    const summary=node("div",null,"platform-stats");
    summary.append(stat("platformReceivedEvents",array(detail.events).length),stat("platformClaims",array(detail.claims).length),
      stat("platformEvidence",array(detail.evidence).length),stat("platformArtifacts",array(detail.artifacts).length));
    host.append(summary,note("platformClaimBoundary"));
    const technical=node("details",null,"result-detail");
    technical.append(node("summary",tr("platformEvaluationDetails")),facts([
      [tr("taskId"),node("code",task.task_id)],
      [tr("platformTaskRevision"),task.task_revision],
      [tr("platformEvaluationId"),view.evaluation?.evaluation_id],
      [tr("platformContextDigest"),view.evaluation?.context_digest],
      [tr("platformEvaluationTime"),view.evaluation?safeDate(view.evaluation.created_at):null]
    ]));
    if (view.evaluation?.reason) technical.append(node("p",localMessage(view.evaluation.reason),"help"));
    host.append(technical);
    const evaluations=array(detail.evaluations);
    if (evaluations.length>1) {
      const history=node("details",null,"result-detail");
      history.append(node("summary",tr("platformEvaluationHistory")+" ("+formatNumber(evaluations.length)+")"));
      const list=node("div",null,"platform-history-list");
      for (const evaluation of evaluations) {
        const row=node("div",null,"platform-history-row");
        row.append(node("span",safeDate(evaluation.created_at)),stateBadge(evaluation.stale||evaluation.current===false?"platformStale":verdictKeys[evaluation.verdict]||"platformInsufficient",evaluation.stale||evaluation.current===false?"unknown":"neutral"),node("code",evaluation.evaluation_id));
        list.append(row);
      }
      history.append(list);host.append(history);
    }
  }
  function renderJobs() {
    const host=$("platform-job-state");
    host.replaceChildren();
    if (!detail) return;
    const jobs=[...array(detail.jobs)].sort((a,b)=>String(b.updated_at||"").localeCompare(String(a.updated_at||"")));
    if (jobs.length) {
      const card=node("section",null,"platform-job-card");
      const head=node("div",null,"platform-row-head");
      head.append(node("strong",tr("platformJobState")),jobBadge(jobs[0].status));
      card.append(head);
      if (pendingJobs.has(jobs[0].status)) card.append(node("p",tr("platformWorkerAwait"),"help"));
      const jobDetails=node("details",null,"result-detail");
      jobDetails.append(node("summary",tr("repoRiskTechnical")),facts([
        [tr("platformJobId"),node("code",jobs[0].job_id)],
        [tr("platformAttempt"),available(jobs[0].attempt)?String(jobs[0].attempt)+(available(jobs[0].max_attempts)?"/"+jobs[0].max_attempts:""):null],
        [tr("date"),safeDate(jobs[0].updated_at)],
        [tr("platformJobError"),jobs[0].error_class]
      ]));
      card.append(jobDetails);
      if (jobs.length>1) {
        const all=node("details",null,"result-detail");
        all.append(node("summary",tr("platformJobHistory")+" ("+formatNumber(jobs.length)+")"));
        for (const job of jobs) {
          const row=node("div",null,"platform-history-row");
          row.append(jobBadge(job.status),node("code",job.job_id),node("span",safeDate(job.updated_at)));
          all.append(row);
        }
        card.append(all);
      }
      host.append(card);
    }
    if (syncSummary) {
      const section=node("details",null,"platform-sync-summary result-detail");
      const observations=array(syncSummary.observations), errors=array(syncSummary.errors);
      section.append(node("summary",tr("platformSyncSummary")+" · "+tr("platformSyncedRuns")+" "+formatNumber(observations.length)+" · "+tr("platformSyncErrors")+" "+formatNumber(errors.length)));
      if(errors.length)section.open=true;
      for (const row of observations) {
        const info=node("div",null,"platform-row-head");
        info.append(node("span",tr("platformRun")+" "+row.run_id),node("span",runStatusText(row.status,row.conclusion)));
        section.append(info);
        if (row.counts&&typeof row.counts==="object") section.append(facts([
          [tr("platformIngested"),row.counts.accepted],
          [tr("platformDuplicates"),row.counts.duplicate??row.counts.duplicates],
          [tr("platformRejected"),row.counts.rejected]
        ]));
      }
      for (const error of errors) {
        const item=node("div",null,"notice warn");
        item.append(node("strong",tr("platformCIUnavailable")+" · "+error.criterion_id));
        if (error.error) item.append(detailsBlock(tr("details"),localMessage(String(error.error))));
        section.append(item);
      }
      host.append(section);
    }
  }
  function runStatusText(status,conclusion) {
    function label(value) {
      const key = {
        queued:"platformQueued", in_progress:"platformRunning", running:"platformRunning", completed:"platformJobCompleted",
        success:"ssSuccess", failure:"ssFailure", failed:"ssFailure", cancelled:"platformJobCancelled",
        timed_out:"platformRunTimeout", action_required:"platformRunAction", skipped:"ssSkipped", neutral:"unknown"
      }[value];
      return value ? key ? tr(key) : String(value) : tr("unknown");
    }
    return label(status)+(conclusion?" · "+label(conclusion):"");
  }
  function eventContent(event) {
    const attributes=event.attributes||{},source=sources.find(row=>row.source_id===event.source_id),rows=[];
    if (event.event_type==="agent.claim") rows.push([tr("platformCriterionId"),attributes.criterion_id],
      [tr("platformClaimStatement"),tr(attributes.asserted==="completed"?"platformClaimCompleted":attributes.asserted==="failed"?"platformClaimFailed":"unknown")]);
    if (event.event_type==="agent.span") rows.push([tr("platformOperation"),tr(({model:"platformOpModel",tool:"platformOpTool",test:"platformOpTest",other:"platformOpOther"})[attributes.operation]||"unknown")],
      [tr("state"),runStatusText(attributes.status)]);
    if (event.event_type==="artifact.observed") rows.push([tr("platformArtifactId"),attributes.artifact_id],[tr("platformArtifactDigest"),node("code",attributes.sha256||"—")]);
    if (event.event_type==="ci.observed") rows.push([tr("platformRepositoryId"),attributes.repository_id],
      [tr("repoRiskCommit"),commitLink(source?.repo,attributes.sha)],
      [tr("platformCIRecord"),runLink(source?.repo,attributes.run_id,attributes.attempt)],
      [tr("platformObservedStatus"),runStatusText(attributes.status,attributes.conclusion)]);
    if (event.event_type==="guard.decision.recorded") rows.push(
      [tr("state"),tr(attributes.stage==="input"?"guardInput":attributes.stage==="output"?"guardOutput":"unknown")],
      [tr("decision"),tr(attributes.decision||"unknown")],
      [tr("repoRiskScopeTitle"),tr(attributes.coverage_complete===true?"sourceComplete":"sourceIncomplete")]);
    return rows;
  }
  function renderEvent(event) {
    const card=node("article",null,"platform-event");
    card.tabIndex=-1;
    card.dataset.eventId=event.event_id;
    const head=node("div",null,"platform-row-head");
    head.append(node("h3",eventKeys[event.event_type]?tr(eventKeys[event.event_type]):event.event_type||tr("unknown")),
      node("span",safeDate(event.occurred_at||event.received_at),"help"));
    card.append(head);
    if (event.source_active===false) card.append(note("platformSourceRevoked","warn"));
    if (event.event_type==="agent.claim") card.append(node("p",tr("platformClaimBoundary"),"help"));
    const source=sources.find(item=>item.source_id===event.source_id);
    card.append(facts([
      [tr("platformSourceName"),source?sourceLabel(source):event.source_id],
      ...eventContent(event)
    ]));
    const tech=node("details",null,"result-detail");
    tech.append(node("summary",tr("repoRiskTechnical")),facts([
      [tr("platformEventId"),node("code",event.event_id)],
      [tr("platformSourceId"),node("code",event.source_id)],
      [tr("platformEventSourceId"),event.source_event_id],
      [tr("observedAt"),safeDate(event.occurred_at)],
      [tr("platformReceivedAt"),safeDate(event.received_at)],
      [tr("platformSessionId"),event.session_id],
      [tr("platformTraceId"),event.trace_id],
      [tr("platformSpanId"),event.span_id],
      [tr("platformContextDigest"),event.digest]
    ]));
    card.append(tech);
    return card;
  }
  function renderObservation() {
    const host=$("platform-events"),summary=$("platform-observe-summary");
    summary.replaceChildren();
    $("platform-events-page").hidden=true;
    if (!detail?.task) {
      empty(host,taskId&&loading?"connecting":"platformNoTaskSelected",taskId&&loading?"platformLoading":"platformSelectTaskHelp");return;
    }
    const events=array(detail.events);
    const ordered=[...events].sort((a,b)=>String(b.occurred_at||b.received_at||"").localeCompare(String(a.occurred_at||a.received_at||""))||String(a.event_id).localeCompare(String(b.event_id)));
    const requested=focusedEvent?ordered.findIndex(item=>item.event_id===focusedEvent):-1;
    if (requested>=visibleEvents) visibleEvents=requested+1;
    summary.append(node("strong",tr("platformReceivedEvents")+" "+formatNumber(events.length)),node("p",tr("platformTimelineBoundary"),"help"));
    if (!events.length) { empty(host,"platformNoEvents","platformNoEventsHelp");return; }
    const list=node("div",null,"platform-timeline");
    for (const event of ordered.slice(0,visibleEvents)) list.append(renderEvent(event));
    host.replaceChildren(list);
    $("platform-events-page").hidden=visibleEvents>=events.length;
  }
  function focusEvent() {
    if (!focusedEvent||currentView!=="observation") return;
    const card=[...$("platform-events").querySelectorAll("[data-event-id]")].find(item=>item.dataset.eventId===focusedEvent);
    if (card) {
      card.classList.add("focused");
      card.scrollIntoView({block:"center"});
      card.focus({preventScroll:true});
      focusedEvent="";
    }
  }
  function renderControls() {
    const working=loading||Boolean(action), selected=Boolean(currentProject());
    for (const id of [...projectSelects,...taskSelects])$(id).disabled=working;
    for (const id of ["platform-github-repo","platform-source-name","platform-task-title","platform-criterion-source","platform-run-id"])$(id).disabled=working||!selected;
    $("platform-project-create").disabled=working;
    $("platform-project-name").disabled=working;
    $("platform-github-bind").disabled=working||!selected||!$("platform-github-repo").value;
    $("platform-agent-create").disabled=working||!selected;
    $("platform-add-criterion").disabled=working||!selected||!$("platform-criterion-source").value;
    $("platform-task-create").disabled=working||!selected||!draftCriteria.length;
    $("platform-evaluate").disabled=working||!detail?.task||!array(detail.task.criteria).length;
    for (const id of ["platform-home-refresh","platform-projects-refresh","platform-tasks-refresh","platform-observe-refresh"])$(id).disabled=Boolean(action);
  }
  function render() {
    for (const id of projectSelects) fillSelect(id,projects.filter(project=>project.active===true),project=>project.project_id,projectLabel,projectId,"platformChooseProject");
    for (const id of taskSelects) fillSelect(id,tasks,task=>task.task_id,taskLabel,taskId,"platformChooseTask");
    renderHome();renderProject();renderSources();renderSourceSetup();renderRepositorySelectors();
    renderDraftCriteria();renderTaskList();renderTaskDetail();renderJobs();renderObservation();renderErrors();renderControls();
  }
  function renderDetailOnly() {
    renderTaskList();renderTaskDetail();renderJobs();renderObservation();renderHome();renderErrors();renderControls();
  }
  async function loadTaskDetail(epoch,pid,tid) {
    if (!tid) return null;
    const base="/projects/"+encodeURIComponent(pid)+"/tasks/"+encodeURIComponent(tid);
    const result=await request(base);
    if (epoch!==requestEpoch||pid!==projectId||tid!==taskId) return null;
    if (!result.task||result.task.task_id!==tid||result.task.project_id!==pid) throw new Error(tr("invalidResponse"));
    if (!Array.isArray(result.jobs)) {
      const jobResult=await request("/projects/"+encodeURIComponent(pid)+"/jobs");
      if (epoch!==requestEpoch||pid!==projectId||tid!==taskId) return null;
      result.jobs=array(jobResult.jobs).filter(job=>job.task_id===tid);
    }
    return result;
  }
  async function allRows(path,key,epoch) {
    const rows=[];
    const size=200;
    for(let offset=0; ; offset+=size) {
      const result=await request(path+"?limit="+size+"&offset="+offset);
      if(epoch!==requestEpoch)return [];
      if(!Array.isArray(result[key]))throw new Error(tr("invalidResponse"));
      rows.push(...result[key]);
      if(result[key].length<size)return rows;
    }
  }
  async function reload(allowWhileAction=false) {
    if (action&&!allowWhileAction) return;
    const epoch=++requestEpoch;
    clearPoll();loading=true;loadError=null;clearMessage(currentView);render();
    try {
      const response=await allRows("/projects","projects",epoch);
      if (epoch!==requestEpoch)return;
      projects=response;
      initialized=true;
      const selected=projects.find(project=>project.project_id===projectId&&project.active===true);
      if (!selected) projectSelected(projects.find(project=>project.active===true)?.project_id||"");
      if (!projectId) {
        sources=[];tasks=[];detail=null;return;
      }
      const pid=projectId,path=projectPath();
      const fetchRepos=currentView==="projects"||currentView==="overview";
      const [sourceResult,taskResult,repoResult]=await Promise.all([allRows(path+"/sources","sources",epoch),allRows(path+"/tasks","tasks",epoch),
        fetchRepos?api("/github/status").then(value=>({value})).catch(()=>({error:true})):Promise.resolve(null)]);
      if (epoch!==requestEpoch||pid!==projectId)return;
      sources=sourceResult;tasks=taskResult;
      if (repoResult) {
        repoUnavailable=repoResult.error===true;
        registeredRepos=repoUnavailable?[]:array(repoResult.value.repositories).map(item=>typeof item==="string"?item:item?.full_name).filter(repo=>repoValid(repo));
        const initial=repoResult.value?.repository;
        if (repoValid(initial)&&!registeredRepos.includes(initial))registeredRepos.unshift(initial);
      }
      if (!tasks.some(task=>task.task_id===taskId))taskSelected(tasks[0]?.task_id||"");
      if (!taskId) detail=null;
      else if (currentView==="acceptance"||currentView==="observation") {
        const value=await loadTaskDetail(epoch,pid,taskId);
        if (value&&epoch===requestEpoch)detail=value;
      }
    } catch(error) {
      if (epoch!==requestEpoch)return;
      loadError=error;detail=null;
      if (error.status===401||error.status===403) {
        projects=[];sources=[];tasks=[];detail=null;sourceSetup=null;registeredRepos=[];initialized=false;
      }
    } finally {
      if (epoch===requestEpoch){loading=false;render();focusEvent();schedulePoll();}
    }
  }
  async function refreshDetail(manual=false) {
    if (!projectId||!taskId) {detail=null;render();return;}
    if (action&&!manual)return;
    const epoch=++requestEpoch,pid=projectId,tid=taskId;
    clearPoll();
    if (manual) {loading=true;pollUntil=Date.now()+180000;clearMessage(currentView);renderDetailOnly();}
    try {
      const value=await loadTaskDetail(epoch,pid,tid);
      if (value&&epoch===requestEpoch) {
        detail=value;
        tasks=tasks.map(task=>task.task_id===tid?{...task,...value.task}:task);
        loadError=null;
      }
    }catch(error){
      if(epoch!==requestEpoch)return;
      setMessage(currentView,"platformUnavailable",error.message);
      loadError=error;detail=null;
    }finally{
      if(epoch===requestEpoch){loading=false;renderDetailOnly();focusEvent();schedulePoll();}
    }
  }
  function schedulePoll() {
    clearPoll();
    if (!["acceptance","observation"].includes(currentView)||!detail||action) return;
    if (!array(detail.jobs).some(job=>pendingJobs.has(job.status)))return;
    if (!pollUntil)pollUntil=Date.now()+180000;
    if (Date.now()<pollUntil)pollTimer=window.setTimeout(()=>refreshDetail(false),1700);
  }
  async function perform(name, view, fn) {
    if (action||loading)return;
    action=name;clearMessage(view);renderControls();renderErrors();
    const el=$(name), prior=el.textContent, finish=beginOperation();
    el.setAttribute("aria-busy","true");el.dataset.busy="true";el.textContent=tr("busy");
    try {
      await fn();
    } catch(error) {
      setMessage(view,"platformActionError",error.message);
      if (error.status===401||error.status===403) {
        detail=null;sourceSetup=null;
      }
    } finally {
      action="";finish();el.removeAttribute("aria-busy");delete el.dataset.busy;
      el.textContent=el.dataset.i18n?tr(el.dataset.i18n):prior;
      render();schedulePoll();
    }
  }
  async function createProject() {
    const name=$("platform-project-name").value.trim();
    if(!name)throw new Error(tr("platformProjectName"));
    const result=await request("/projects","POST",{name});
    if (!result.project_id)throw new Error(tr("invalidResponse"));
    projectSelected(result.project_id);$("platform-project-name").value="";
    await reload(true);toast(tr("platformProjectCreated"));
  }
  async function bindGithub() {
    const repo=$("platform-github-repo").value;
    if (!currentProject()||!registeredRepos.includes(repo))throw new Error(tr("platformChooseRepo"));
    await request(projectPath()+"/sources","POST",{kind:"github",repo});
    await reload(true);toast(tr("platformSourceBound"));
  }
  async function createAgent() {
    const name=$("platform-source-name").value.trim();
    if(!currentProject()||!name)throw new Error(tr("platformSourceName"));
    const result=await request(projectPath()+"/sources","POST",{kind:"agent",name});
    const source=result.source||result;
    if(!source.source_id||source.project_id!==projectId)throw new Error(tr("invalidResponse"));
    const token=result.token||result.source_token;
    if(currentView==="projects") sourceSetup={source,token:typeof token==="string"?token:null};
    $("platform-source-name").value="";
    await reload(true);toast(tr("platformSourceBound"));
  }
  async function revokeSource(source) {
    if (action||loading||!activeSource(source)||source.project_id!==projectId)return;
    if(!window.confirm(tr("platformRevokeConfirm")))return;
    const finish=beginOperation();action="revoke";clearMessage("projects");renderControls();
    try {
      await request(sourcePath(source.source_id)+"/revoke","POST",{});
      if(sourceSetup?.source.source_id===source.source_id)sourceSetup=null;
      await reload(true);
      toast(tr("platformSourceRevoked"));
    }catch(error){setMessage("projects","platformActionError",error.message);}
    finally{action="";finish();render();}
  }
  async function addCriterion() {
    const sid=$("platform-criterion-source").value,source=sources.find(row=>row.source_id===sid&&activeSource(row)&&row.kind==="github");
    if(!source||!positive(source.repository_id))throw new Error(tr("platformChooseRepo"));
    const parsed=parseRun($("platform-run-id").value,source.repo);
    if(!parsed)throw new Error(tr("platformInvalidRun"));
    const record=await request(sourcePath(sid)+"/ci","POST",parsed.attempt?{run_id:parsed.id,attempt:parsed.attempt}:{run_id:parsed.id});
    if(record.repository_id!==source.repository_id||record.repo?.toLowerCase()!==source.repo.toLowerCase()||
      record.run_id!==parsed.id||!positive(record.attempt)||!(/^[0-9a-f]{40}$/.test(record.sha||"")))throw new Error(tr("invalidResponse"));
    if(parsed.attempt&&record.attempt!==parsed.attempt)throw new Error(tr("platformAttemptChanged"));
    if(draftCriteria.some(item=>item.data.repository_id===record.repository_id&&item.data.sha===record.sha&&item.data.run_id===record.run_id&&item.data.attempt===record.attempt))throw new Error(tr("platformCriterionDuplicate"));
    draftCriteria.push({repo:record.repo,observed:record,data:{criterion_id:"ci-"+(++draftSequence),kind:"ci_success",
      repository_id:record.repository_id,sha:record.sha,run_id:record.run_id,attempt:record.attempt}});
    $("platform-run-id").value="";
    renderDraftCriteria();toast(tr("platformCriterionAdded"));
  }
  async function createTask() {
    const title=$("platform-task-title").value.trim();
    if(!projectId||!title||!draftCriteria.length)throw new Error(tr("platformNoCriteria"));
    const result=await request(projectPath()+"/tasks","POST",{title,criteria:draftCriteria.map(row=>row.data)});
    if(!result.task_id||result.project_id!==projectId)throw new Error(tr("invalidResponse"));
    taskSelected(result.task_id);
    draftCriteria=[];draftSequence=0;$("platform-task-title").value="";$("platform-task-create-panel").open=false;
    pollUntil=Date.now()+180000;await reload(true);toast(tr("platformTaskCreated"));
  }
  async function syncCI() {
    if (!detail?.task||detail.task.task_id!==taskId)throw new Error(tr("platformSelectTaskHelp"));
    const result=await request(taskPath()+"/sync-ci","POST",{});
    syncSummary=result;pollUntil=Date.now()+180000;
    await reload(true);
    toast(tr("platformSyncStarted"));
  }
  function copyTaskReport() {
    if(!detail?.task)return;
    const view=evaluationView(),task=detail.task;
    const lines=[tr("acceptance")+" · "+taskLabel(task),tr("platformTaskRevision")+" "+task.task_revision,tr(view.key)];
    for(const criterion of array(task.criteria)) {
      const result=array(view.evaluation?.criteria).find(row=>row.criterion_id===criterion.criterion_id);
      const source=sourceForCriterion(criterion);
      lines.push("",tr("platformCISuccess")+" · "+criterion.criterion_id,source?.repo||String(criterion.repository_id),criterion.sha,
        tr("platformRun")+" "+criterion.run_id+" · "+tr("platformAttempt")+" "+criterion.attempt,tr(view.current&&result?conditionKeys[result.status]||"platformInsufficient":"platformNotEvaluated"));
      if(view.current&&array(result?.evidence_ids).length)lines.push(tr("platformEvidenceRefs")+" "+result.evidence_ids.join(", "));
    }
    copy(lines.join("\n"));
  }
  for (const id of projectSelects) $(id).addEventListener("change",()=>{
    projectSelected($(id).value);pollUntil=0;reload();
  });
  for (const id of taskSelects) $(id).addEventListener("change",()=>{
    taskSelected($(id).value);pollUntil=0;refreshDetail(true);
  });
  for (const id of ["platform-home-refresh","platform-projects-refresh","platform-tasks-refresh","platform-observe-refresh"]) $(id).addEventListener("click",()=>{pollUntil=Date.now()+180000;reload();});
  $("platform-github-repo").addEventListener("change",renderControls);
  $("platform-criterion-source").addEventListener("change",renderControls);
  $("platform-project-form").addEventListener("submit",event=>{event.preventDefault();perform("platform-project-create","projects",createProject);});
  $("platform-github-bind-form").addEventListener("submit",event=>{event.preventDefault();perform("platform-github-bind","projects",bindGithub);});
  $("platform-agent-source-form").addEventListener("submit",event=>{event.preventDefault();perform("platform-agent-create","projects",createAgent);});
  $("platform-add-criterion").addEventListener("click",()=>perform("platform-add-criterion","acceptance",addCriterion));
  $("platform-task-form").addEventListener("submit",event=>{event.preventDefault();perform("platform-task-create","acceptance",createTask);});
  $("platform-evaluate").addEventListener("click",()=>perform("platform-evaluate","acceptance",syncCI));
  $("platform-copy-task").addEventListener("click",copyTaskReport);
  $("platform-events-more").addEventListener("click",()=>{visibleEvents+=30;renderObservation();});
  window.addEventListener("forgedan:viewchange",event=>{
    clearPoll();
    if(event.detail.view!=="projects"&&sourceSetup){sourceSetup=null;renderSourceSetup();}
    if(!routeNames.has(event.detail.view))return;
    if(!connection||connection.status!=="ok"){render();return;}
    pollUntil=0;reload();
  });
  window.addEventListener("forgedan:connected",()=>{if(routeNames.has(currentView))reload();});
  window.addEventListener("forgedan:disconnected",()=>{
    ++requestEpoch;clearPoll();projects=[];sources=[];tasks=[];detail=null;sourceSetup=null;registeredRepos=[];
    initialized=false;loading=false;loadError=null;render();
  });
  window.addEventListener("forgedan:localechange",render);
  render();
  if(connection?.status==="ok"&&routeNames.has(currentView))reload();
}
