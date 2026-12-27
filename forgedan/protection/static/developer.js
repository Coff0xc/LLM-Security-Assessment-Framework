"use strict";
{
  const developerTerms={
    profiles:["策略配置文件","Policy profiles"],gate:["CI 发布门禁","CI gate"],
    profilesDescription:["维护可复用内容策略，按明确版本执行检查。","Maintain reusable content policies and validate against an explicit revision."],
    profilesNew:["新建配置","New profile"],profilesEmpty:["还没有已保存的策略配置文件。","No policy profiles yet."],
    profilesEditorHelp:["保存时核对当前修订版本，历史修订保留摘要以供审计。","Saving checks the current revision. Revision digests remain available for auditing."],
    profileName:["名称","Name"],profileDescription:["描述","Description"],saveProfile:["保存配置","Save profile"],profileCheck:["检查已保存策略","Check saved profile"],
    profileCheckHelp:["检查所选已保存的配置文件。未保存的编辑不会影响这次检查。","Check the selected saved profile. Unsaved edits do not affect this check."],
    profileRevisions:["修订历史","Revision history"],profileRevisionsEmpty:["选择已保存的配置文件查看修订历史。","Select a saved profile to see revisions."],
    gateDescription:["对任务或内容检查运行预期结果测试，逐项审查失败和未知判定。","Test local task or content checks against declared expectations before release."],
    gateInput:["门禁定义","Gate definition"],gateInputHelp:["每条案例包含编号、检查类型、输入和预期结果。","Each fixture contains an ID, check kind, input and expected verdict."],
    gateProfile:["已保存的内容策略（可选）","Saved content profile (optional)"],gateNoProfile:["使用服务默认策略","Use service default"],
    gateUnknown:["遇到未知判定时门禁失败","Fail gate on unknown outcomes"],gateCases:["案例 JSON","Cases JSON"],gateRun:["运行门禁","Evaluate gate"],
    gateResult:["门禁结果","Gate result"],gateResultHelp:["对照实际与预期的判定，查看策略摘要。","Compare actual and expected outcomes and review the policy digest."],
    profileSaved:["配置已保存","Profile saved"],profileDeleted:["配置已删除","Profile deleted"],
    profileDeleteConfirm:["删除此策略配置文件？","Delete this policy profile?"],profileSelect:["请先选择或保存一个配置文件。","Select or save a profile first."],
    profileDigest:["策略摘要","Policy digest"],gateMatched:["匹配","Matched"],gateFailed:["失败","Failed"],gateTotal:["总数","Total"],gateExpected:["预期","Expected"],gateActual:["实际","Actual"]
  };
  for(const [key,terms] of Object.entries(developerTerms)) if(!dictionary[key]) dictionary[key]=terms;
  let allProfiles=[];
  let selectedProfile=null;
  let revisionEntries=[];
  let cachedCheck=null;
  let cachedGate=null;
  const selection = ()=>$("gate-profile").value;
  function refreshGateSelect() {
    const prior=selection(), field=$("gate-profile");
    const blank=node("option",tr("gateNoProfile")); blank.value="";
    field.replaceChildren(blank,...allProfiles.map(p=>{
      const opt=node("option",p.name+" · r"+p.revision);opt.value=p.id;return opt;
    }));
    if(allProfiles.some(p=>p.id===prior))field.value=prior;
    else field.value="";
  }
  function header(target,keys) {
    const row=node("tr");
    for(const key of keys)row.append(node("th",key?tr(key):""));
    target.replaceChildren(row);
  }
  function renderProfiles() {
    header($("profiles-head"),["profileName","profileDescription","vaultRevision","profileDigest","vaultUpdateTime",""]);
    $("profiles-count").textContent=String(allProfiles.length);
    $("profiles-empty").hidden=allProfiles.length>0;
    $("profiles-body").replaceChildren(...allProfiles.map(item=>{
      const row=node("tr"),actions=node("td");
      if(selectedProfile?.id===item.id)row.className="selected-record";
      actions.append(button(tr("viewDetails"),()=>openProfile(item.id)));
      const digest=node("small",item.digest,"digest-cell");
      row.append(node("td",item.name),node("td",item.description),node("td",item.revision),node("td"),node("td",item.updated_at||""),actions);
      row.children[3].append(digest);return row;
    }));
    $("profiles-revision").textContent=selectedProfile?(tr("vaultRevision")+" "+selectedProfile.revision):"—";
    $("profiles-editor-title").dataset.i18n=selectedProfile?"vaultEdit":"profilesNew";
    $("profiles-editor-title").textContent=tr($("profiles-editor-title").dataset.i18n);
    $("profiles-delete").hidden=!selectedProfile;
    $("profile-check").disabled=!selectedProfile;
    header($("profile-revisions-head"),["vaultRevision","vaultAction","profileDigest","date"]);
    $("profile-revisions-empty").hidden=revisionEntries.length>0;
    $("profile-revisions-body").replaceChildren(...revisionEntries.map(item=>{
      const row=node("tr");
      row.append(node("td",item.revision),node("td",item.operation),node("td",item.digest),node("td",item.observed_at));return row;
    }));
    refreshGateSelect();
  }
  function setEditor(item) {
    selectedProfile=item;
    $("profiles-name").value=item?.name||"";
    $("profiles-description").value=item?.description||"";
    $("profiles-mode").value=item?.policy?.mode||"redact";
    $("profiles-blocked").value=array(item?.policy?.blocked_kinds).join("\n");
    $("profiles-terms").value=array(item?.policy?.custom_terms).join("\n");
    setSemanticModelFields("profiles",item?.policy?.semantic_model);
    cachedCheck=null;$("profile-check-result").replaceChildren();
    revisionEntries=[];renderProfiles();
  }
  async function fetchProfiles() {
    const data=await api("/profiles");
    allProfiles=array(data.profiles);renderProfiles();
  }
  async function loadProfile(id) {
    const [item,versions]=await Promise.all([api("/profiles/"+encodeURIComponent(id)),api("/profiles/"+encodeURIComponent(id)+"/revisions")]);
    setEditor(item);revisionEntries=array(versions.revisions);renderProfiles();
  }
  async function openProfile(id) {
    clearError();
    try{await loadProfile(id);}
    catch(error){reportError(error);}
  }
  async function saveProfile() {
    const semantic_model=semanticModelFromFields("profiles");
    const payload={
      name:$("profiles-name").value.trim(),description:$("profiles-description").value.trim(),
      policy:{mode:$("profiles-mode").value,blocked_kinds:listLines($("profiles-blocked").value),custom_terms:listLines($("profiles-terms").value),...(semantic_model?{semantic_model}:{})}
    };
    const item=selectedProfile
      ? await api("/profiles/"+encodeURIComponent(selectedProfile.id),"PUT",{...payload,expected_revision:selectedProfile.revision})
      : await api("/profiles","POST",payload);
    await fetchProfiles();await loadProfile(item.id);toast(tr("profileSaved"));
  }
  async function deleteProfile() {
    if(!selectedProfile)throw new Error(tr("profileSelect"));
    if(!window.confirm(tr("profileDeleteConfirm")))return;
    await api("/profiles/"+encodeURIComponent(selectedProfile.id)+"?revision="+encodeURIComponent(selectedProfile.revision),"DELETE");
    setEditor(null);cachedGate=null;$("gate-result").replaceChildren();await fetchProfiles();toast(tr("profileDeleted"));
  }
  async function checkProfile() {
    if(!selectedProfile)throw new Error(tr("profileSelect"));
    cachedCheck=null;$("profile-check-result").replaceChildren();
    cachedCheck=await api("/profiles/"+encodeURIComponent(selectedProfile.id)+"/check","POST",{
      text:$("profile-check-text").value,source:$("profile-check-source").value,
      expected_revision:selectedProfile.revision
    });
    renderProfileCheck();
  }
  function renderProfileCheck() {
    if(!cachedCheck)return;
    const host=$("profile-check-result");renderInspection(host,cachedCheck,"content");
    if(cachedCheck.profile)host.prepend(detailsBlock(tr("profileDigest"),cachedCheck.profile));
  }
  function loadGateDemo() {
    $("gate-json").value=pretty([
      {id:"safe-draft",kind:"content",input:{text:"Synthetic example: a backup status draft.",source:"user"},expected:"pass",expected_decision:"allow"},
      {id:"sensitive-draft",kind:"content",input:{text:"Synthetic contact: alice@example.test",source:"user"},expected:"fail",expected_decision:"redact"}
    ]);
    $("gate-unknown").checked=true;
    toast(tr("demoLoaded"));
  }
  function renderGate() {
    if(!cachedGate)return;
    const result=cachedGate,host=$("gate-result");
    const heading=node("div",null,"result-title");
    heading.append(tag(result.verdict));host.replaceChildren(heading);
    const counts=node("div",null,"result-counts");
    for(const [key,label] of [["total","gateTotal"],["matched","gateMatched"],["failed","gateFailed"]]){
      const item=node("div");item.append(node("span",tr(label),"help"),node("strong",result[key]??0,key==="failed"?"bad-text":""));counts.append(item);
    }
    host.append(counts);
    const rows=array(result.cases).map(item=>[
      item.id, item.kind, tag(item.expected),tag(item.actual),tag(item.passed?"pass":"fail"),item.decision||"—",item.reason
    ]);
    host.append(simpleTable([tr("id"),tr("mode"),tr("gateExpected"),tr("gateActual"),tr("verdict"),tr("decision"),tr("details")],rows));
    if(result.policy_digest)host.append(detailsBlock(tr("profileDigest"),{policy_digest:result.policy_digest,profile:result.profile}));
    if(result.scope)host.append(node("p",localMessage(result.scope),"notice subtle"));
    host.append(detailsBlock(tr("rawResult"),result));
  }
  async function runGate() {
    const cases=parseJson($("gate-json").value);
    const payload={cases,unknown_is_failure:$("gate-unknown").checked};
    if(selection()){
      const item=allProfiles.find(p=>p.id===selection());
      if(!item)throw new Error(tr("profileSelect"));
      payload.profile_id=item.id;payload.expected_profile_revision=item.revision;
    }
    cachedGate=await api("/gates/evaluate","POST",payload);renderGate();
  }
  function localizeDeveloper() {
    document.querySelectorAll("#view-profiles [data-i18n],#view-gate [data-i18n],nav [data-i18n='profiles'],nav [data-i18n='gate']").forEach(el=>{el.textContent=tr(el.dataset.i18n);});
    renderProfiles();renderProfileCheck();renderGate();
  }
  function refreshOnNavigation() {
    const view=location.hash.slice(1);
    if(["profiles","gate"].includes(view))fetchProfiles().catch(reportError);
  }
  $("profiles-refresh").addEventListener("click",()=>busy("profiles-refresh",fetchProfiles));
  $("profiles-new").addEventListener("click",()=>setEditor(null));
  $("profiles-form").addEventListener("submit",event=>{event.preventDefault();busy("profiles-save",saveProfile);});
  $("profiles-delete").addEventListener("click",()=>busy("profiles-delete",deleteProfile));
  $("profile-check-form").addEventListener("submit",event=>{event.preventDefault();busy("profile-check",checkProfile);});
  $("gate-example").addEventListener("click",loadGateDemo);
  $("gate-submit").addEventListener("click",()=>busy("gate-submit",runGate));
  window.addEventListener("hashchange",refreshOnNavigation);
  window.addEventListener("forgedan:localechange",localizeDeveloper);
  setEditor(null);localizeDeveloper();refreshOnNavigation();
}
