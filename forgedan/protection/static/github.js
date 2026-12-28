"use strict";
{
  const languages=["en","zh-CN","zh-TW","ja","ko","es","fr","de","pt-BR"];
  const phrases=[
    ["githubWorkspace","GitHub repository","GitHub 仓库","GitHub 儲存庫","GitHub リポジトリ","GitHub 저장소","Repositorio GitHub","Dépôt GitHub","GitHub-Repository","Repositório GitHub"],
    ["githubDescription","Connect an authorized repository revision to independently observed CI checks.","将已授权仓库版本与独立观测的 CI 检查关联。","將已授權儲存庫版本與獨立觀測的 CI 檢查關聯。","許可されたリビジョンを CI の観測記録に関連付けます。","승인된 저장소 리비전을 관측된 CI 검사와 연결합니다.","Vincule una revisión autorizada con comprobaciones de CI observadas.","Reliez une révision autorisée aux vérifications CI observées.","Verknüpfen Sie eine autorisierte Revision mit beobachteten CI-Prüfungen.","Vincule uma revisão autorizada às verificações de CI observadas."],
    ["githubConnection","GitHub connection","GitHub 连接","GitHub 連線","GitHub 接続","GitHub 연결","Conexión de GitHub","Connexion GitHub","GitHub-Verbindung","Conexão GitHub"],
    ["githubInspect","Inspect a revision","检查仓库版本","檢查儲存庫版本","リビジョンを確認","리비전 검사","Inspeccionar revisión","Examiner une révision","Revision prüfen","Inspecionar revisão"],
    ["githubPurpose","Select a commit, branch, or tag in an authorized repository.","在已授权仓库中选择提交、分支或标签。","在已授權儲存庫中選擇提交、分支或標籤。","許可されたリポジトリのコミット、ブランチ、タグを選択します。","승인된 저장소의 커밋, 브랜치 또는 태그를 선택합니다.","Elija un commit, rama o etiqueta en un repositorio autorizado.","Sélectionnez un commit, une branche ou un tag autorisé.","Wählen Sie einen Commit, Branch oder Tag im autorisierten Repository.","Selecione commit, branch ou tag em um repositório autorizado."],
    ["githubRepository","Repository (owner/repo)","仓库（owner/repo）","儲存庫（owner/repo）","リポジトリ (owner/repo)","저장소 (owner/repo)","Repositorio (owner/repo)","Dépôt (owner/repo)","Repository (owner/repo)","Repositório (owner/repo)"],
    ["githubRef","Revision (optional)","版本（可选）","版本（選用）","リビジョン (任意)","리비전 (선택)","Revisión (opcional)","Révision (facultatif)","Revision (optional)","Revisão (opcional)"],
    ["githubFetch","Fetch CI and commit evidence","获取 CI 和提交证据","取得 CI 和提交證據","CI とコミットの証拠を取得","CI 및 커밋 증거 가져오기","Obtener evidencia de CI y commit","Récupérer les preuves CI et commit","CI- und Commit-Nachweise abrufen","Obter evidências de CI e commit"],
    ["githubBoundary","Read-only GitHub metadata. No repository changes, workflow execution, or code execution.","只读 GitHub 元数据。不会修改仓库、运行工作流或执行仓库代码。","唯讀 GitHub 中繼資料。不會變更儲存庫、執行工作流程或程式碼。","GitHub のメタデータを読み取ります。リポジトリの変更、ワークフローやコードの実行は行いません。","GitHub 메타데이터를 읽습니다. 저장소 변경, 워크플로 또는 코드 실행은 하지 않습니다.","Metadatos de solo lectura. Sin cambios al repositorio ni ejecución de flujos o código.","Métadonnées en lecture seule. Aucun changement de dépôt ni exécution de flux ou de code.","GitHub-Metadaten im Lesemodus. Keine Änderungen, Workflow- oder Codeausführung.","Metadados somente leitura. Sem alterações, execução de fluxos ou código."],
    ["githubTaskEvidence","Use in task review","用于任务审查","用於任務審查","タスクレビューに使用","작업 검토에 사용","Usar en revisión de tarea","Utiliser dans la revue de tâche","In Aufgabenprüfung verwenden","Usar na revisão de tarefa"],
    ["githubObservationHelp","Import observations with their original source and time. Review task claims and freshness separately.","按原始来源和时间导入观测，另行核对任务声明和证据时效。","按原始來源和時間匯入觀測，另行核對任務聲明和證據時效。","観測の出典・時刻を保持し、タスクの主張と鮮度は別途確認します。","관측의 원래 출처와 시간을 유지하고 작업의 주장 및 최신성을 별도로 확인합니다.","Importe observaciones con su origen y hora. Revise las afirmaciones y la vigencia por separado.","Importez les observations avec leur source et heure. Vérifiez les affirmations et leur actualité séparément.","Importieren Sie Beobachtungen mit Quelle und Zeitpunkt. Prüfen Sie Aussagen und Aktualität gesondert.","Importe observações com fonte e horário originais. Revise as afirmações e a atualidade separadamente."],
    ["githubAllowSource","Explicitly trust github.com as a source for this task","明确将 github.com 设为本任务的可信来源","明確將 github.com 設為本次任務的可信來源","このタスクの信頼できる出典として github.com を明示的に許可","이 작업에서 github.com을 신뢰 출처로 명시적으로 허용","Confiar explícitamente en github.com para esta tarea","Autoriser explicitement github.com pour cette tâche","github.com für diese Aufgabe ausdrücklich als Quelle erlauben","Autorizar github.com explicitamente como fonte desta tarefa"],
    ["githubCopy","Copy observations","复制观测","複製觀測","観測をコピー","관측 복사","Copiar observaciones","Copier les observations","Beobachtungen kopieren","Copiar observações"],
    ["githubToTask","Add to task review","加入任务审查","加入任務審查","タスクレビューに追加","작업 검토에 추가","Añadir a la revisión","Ajouter à la revue","Zur Aufgabenprüfung hinzufügen","Adicionar à revisão"],
    ["githubEvidence","Repository evidence","仓库证据","儲存庫證據","リポジトリの証拠","저장소 증거","Evidencia del repositorio","Preuves du dépôt","Repository-Nachweise","Evidências do repositório"],
    ["githubEvidenceHelp","Review the resolved commit and missing observations.","核对实际提交与缺少的观测。","核對實際提交與缺少的觀測。","解決されたコミットと不足する観測を確認します。","확정된 커밋과 누락된 관측을 확인합니다.","Revise el commit resuelto y las observaciones faltantes.","Vérifiez le commit résolu et les observations manquantes.","Prüfen Sie den aufgelösten Commit und fehlende Beobachtungen.","Revise o commit resolvido e as observações ausentes."],
    ["githubActions","GitHub Actions","GitHub Actions","GitHub Actions","GitHub Actions","GitHub Actions","GitHub Actions","GitHub Actions","GitHub Actions","GitHub Actions"],
    ["githubChecks","Commit checks","提交检查","提交檢查","コミットチェック","커밋 검사","Comprobaciones del commit","Vérifications du commit","Commit-Prüfungen","Verificações do commit"],
    ["githubNoRuns","No observed runs.","没有观测到运行记录。","沒有觀測到執行記錄。","観測された実行はありません。","관측된 실행 기록 없음.","No hay ejecuciones observadas.","Aucune exécution observée.","Keine beobachteten Läufe.","Nenhuma execução observada."],
    ["sourceAssurance","Source assurance","源码验证","原始碼驗證","ソース保証","소스 검증","Verificación de código","Vérification du code","Quellcode-Nachweis","Verificação de código"],
    ["sourceDescription","Audit declared source rules in the configured local workspace and reproduce evidence.","审查已配置本地工作区的指定源码规则并复现证据。","審查已設定本機工作區的指定原始碼規則並重現證據。","設定済みローカル作業環境のルールを確認し、証拠を再現します。","설정된 로컬 작업 공간의 소스 규칙을 확인하고 증거를 재현합니다.","Audite reglas de código declaradas en el espacio local y reproduzca la evidencia.","Contrôlez les règles du code dans l’espace local configuré et reproduisez les preuves.","Prüfen Sie deklarierte Quellregeln im lokalen Arbeitsbereich und reproduzieren Sie Nachweise.","Audite regras declaradas no espaço local e reproduza as evidências."],
    ["sourceWorkspace","Configured source workspace","已配置的源码工作区","已設定的原始碼工作區","設定済みソース作業環境","설정된 소스 작업 공간","Espacio de código configurado","Espace de code configuré","Konfigurierter Quellarbeitsbereich","Espaço de código configurado"],
    ["sourceAudit","Run source assurance audit","运行源码验证","執行原始碼驗證","ソース保証監査を実行","소스 검증 실행","Ejecutar auditoría de código","Lancer la vérification du code","Quellcode-Prüfung starten","Executar auditoria de código"],
    ["sourceAuditHelp","Select the snapshot supported by the configured workspace.","选择已配置工作区支持的源码快照。","選擇已設定工作區支援的原始碼快照。","設定済み作業環境のスナップショットを選択します。","설정된 작업 공간의 스냅샷을 선택합니다.","Seleccione una instantánea compatible con el espacio configurado.","Choisissez un instantané pris en charge par l’espace configuré.","Wählen Sie einen unterstützten Snapshot des Arbeitsbereichs.","Selecione um instantâneo compatível com o espaço configurado."],
    ["sourceMode","Snapshot","快照","快照","スナップショット","스냅샷","Instantánea","Instantané","Snapshot","Instantâneo"],
    ["sourceCommit","Committed revision","已提交版本","已提交版本","コミット済みリビジョン","커밋된 리비전","Revisión confirmada","Révision commitée","Commit-Revision","Revisão de commit"],
    ["sourceWorkingTree","Working tree","工作区文件","工作樹檔案","作業ツリー","작업 트리","Árbol de trabajo","Arbre de travail","Arbeitsbaum","Árvore de trabalho"],
    ["sourceRevision","HEAD or full commit SHA","HEAD 或完整提交 SHA","HEAD 或完整提交 SHA","HEAD または完全なコミット SHA","HEAD 또는 전체 커밋 SHA","HEAD o SHA completo del commit","HEAD ou SHA complet du commit","HEAD oder vollständiger Commit-SHA","HEAD ou SHA completo do commit"],
    ["sourceRun","Audit snapshot","审查快照","審查快照","スナップショットを監査","스냅샷 검증","Auditar instantánea","Auditer l’instantané","Snapshot prüfen","Auditar instantâneo"],
    ["sourceBoundary","Declared local source rules and coverage only. Findings are bounded by the observed evidence.","仅检查声明的本地源码规则和覆盖范围，发现受已观测证据限定。","僅檢查聲明的本機原始碼規則和涵蓋範圍，發現受已觀測證據限定。","設定されたソースルールと観測範囲に限定した結果です。","선언된 로컬 소스 규칙과 관측 범위에 한정됩니다.","Resultados limitados a las reglas locales declaradas y la evidencia observada.","Résultats limités aux règles locales et aux preuves observées.","Ergebnisse sind auf deklarierte Quellregeln und beobachtete Nachweise begrenzt.","Resultados limitados às regras locais e às evidências observadas."],
    ["sourceLinked","Collect linked GitHub and source evidence","收集关联的 GitHub 与源码证据","收集關聯的 GitHub 與原始碼證據","GitHub とソースの関連証拠を収集","GitHub와 소스 연결 증거 수집","Recopilar evidencia vinculada de GitHub y código","Collecter les preuves liées GitHub et code","Verknüpfte GitHub- und Quellnachweise sammeln","Coletar evidência vinculada de GitHub e código"],
    ["sourceLinkedHelp","Retain local and GitHub observations in one report. A working tree may include uncommitted changes.","在同一报告中保存本地与 GitHub 观测，工作区可能包含未提交修改。","在同一報告中保留本機與 GitHub 觀測，工作樹可能包含未提交變更。","ローカルと GitHub の観測を同じ報告書に保存します。作業ツリーには未コミット変更がある場合があります。","로컬과 GitHub 관측을 하나의 보고서에 보관합니다. 작업 트리에는 미커밋 변경이 있을 수 있습니다.","Conserve observaciones locales y de GitHub en un informe; el árbol de trabajo puede tener cambios pendientes.","Conservez les observations locales et GitHub dans un rapport. L’arbre de travail peut contenir des changements non commités.","Speichern Sie lokale und GitHub-Beobachtungen gemeinsam. Der Arbeitsbaum kann nicht übernommene Änderungen enthalten.","Guarde observações locais e do GitHub em um relatório. A árvore de trabalho pode ter alterações não confirmadas."],
    ["sourceLinkedRun","Collect linked evidence","收集关联证据","收集關聯證據","関連証拠を収集","연결 증거 수집","Recopilar evidencia vinculada","Collecter les preuves liées","Verknüpfte Nachweise sammeln","Coletar evidência vinculada"],
    ["sourceReport","Source evidence report","源码证据报告","原始碼證據報告","ソース証拠レポート","소스 증거 보고서","Informe de evidencia de código","Rapport de preuves du code","Quellnachweisbericht","Relatório de evidência de código"],
    ["sourceReportHelp","Review rule outcomes, snapshot identity and evidence digests.","核对规则结果、快照标识与证据摘要。","核對規則結果、快照識別與證據摘要。","ルール結果、スナップショットの識別子とハッシュを確認します。","규칙 결과, 스냅샷 식별자 및 증거 해시를 검토합니다.","Revise resultados, identidad de la instantánea y hashes.","Vérifiez les résultats, l’identité et les empreintes.","Prüfen Sie Regelergebnisse, Snapshot-Identität und Hashwerte.","Revise resultados, identidade do snapshot e hashes."],
    ["sourceExport","Export JSON","导出 JSON","匯出 JSON","JSON を出力","JSON 내보내기","Exportar JSON","Exporter JSON","JSON exportieren","Exportar JSON"],
    ["sourceFindings","Source findings","源码发现","原始碼發現","ソースの検出結果","소스 발견 결과","Hallazgos de código","Constats sur le code","Quellcode-Befunde","Achados de código"],
    ["sourceNoFindings","No evidence rows in the declared checks.","已声明检查中没有证据行。","已聲明檢查中沒有證據列。","宣言されたチェックに証拠行がありません。","선언된 검사에 증거 행이 없습니다.","Sin filas de evidencia en las comprobaciones declaradas.","Aucune ligne de preuve dans les vérifications déclarées.","Keine Nachweiszeilen in den deklarierten Prüfungen.","Nenhuma linha de evidência nas verificações declaradas."],
    ["sourceInventory","Source inventory","源码清单","原始碼清單","ソースインベントリ","소스 인벤토리","Inventario de código","Inventaire du code","Quellinventar","Inventário de código"],
    ["sourceNoFiles","No inventoried files.","没有已清点文件。","沒有已盤點檔案。","インベントリ対象ファイルなし。","인벤토리 파일 없음.","No hay archivos inventariados.","Aucun fichier inventorié.","Keine inventarisierten Dateien.","Nenhum arquivo inventariado."],
    ["pagePrevious","Previous","上一页","上一頁","前へ","이전","Anterior","Précédent","Zurück","Anterior"],
    ["pageNext","Next","下一页","下一頁","次へ","다음","Siguiente","Suivant","Weiter","Próximo"],
    ["sourceVerify","Verify an exported report","验证已导出报告","驗證已匯出報告","出力したレポートを検証","내보낸 보고서 검증","Verificar informe exportado","Vérifier un rapport exporté","Exportierten Bericht verifizieren","Verificar relatório exportado"],
    ["sourceVerifyHelp","Load or paste a JSON report and compare it with the configured source.","加载或粘贴 JSON 报告，并与已配置源码核对。","載入或貼上 JSON 報告，並與已設定原始碼核對。","JSON レポートを読み込み、設定されたソースと比較します。","JSON 보고서를 불러오거나 붙여넣고 소스와 비교합니다.","Cargue o pegue un informe JSON y compárelo con el código configurado.","Chargez ou collez un rapport JSON et comparez-le au code configuré.","Laden Sie einen JSON-Bericht und vergleichen Sie ihn mit der konfigurierten Quelle.","Carregue ou cole um relatório JSON e compare com o código configurado."],
    ["sourceReportFile","Report JSON file","报告 JSON 文件","報告 JSON 檔案","レポート JSON ファイル","보고서 JSON 파일","Archivo JSON del informe","Fichier JSON du rapport","JSON-Berichtsdatei","Arquivo JSON do relatório"],
    ["sourceReportJson","Report JSON","报告 JSON","報告 JSON","レポート JSON","보고서 JSON","JSON del informe","JSON du rapport","Bericht-JSON","JSON do relatório"],
    ["sourceVerifyRun","Verify evidence","核验证据","核驗證據","証拠を検証","증거 검증","Verificar evidencia","Vérifier les preuves","Nachweise verifizieren","Verificar evidências"],
    ["sourceVerification","Verification result","验证结果","驗證結果","検証結果","검증 결과","Resultado de verificación","Résultat de vérification","Verifizierungsergebnis","Resultado da verificação"],
    ["sourceVerificationHelp","Review integrity, reproducibility and source drift.","核对完整性、可复现性与源码变化。","核對完整性、可重現性與原始碼變更。","完全性、再現性、ソースの変更を確認します。","무결성, 재현성, 소스 변경을 검토합니다.","Revise integridad, reproducibilidad y cambios del código.","Vérifiez intégrité, reproductibilité et dérive du code.","Prüfen Sie Integrität, Reproduzierbarkeit und Quelländerungen.","Revise integridade, reprodutibilidade e alterações do código."],
    ["sourceAvailable","Available","可用","可用","利用可能","사용 가능","Disponible","Disponible","Verfügbar","Disponível"],
    ["sourceUnavailable","Unavailable","不可用","無法使用","利用不可","사용 불가","No disponible","Indisponible","Nicht verfügbar","Indisponível"],
    ["sourceNotConfigured","Not configured","未配置","未設定","未設定","미설정","No configurado","Non configuré","Nicht konfiguriert","Não configurado"],
    ["sourceObserved","Observed","已观测","已觀測","観測済み","관측됨","Observado","Observé","Beobachtet","Observado"],
    ["sourceNotPresent","Not present","未发现","未發現","未検出","발견 없음","No presente","Non présent","Nicht vorhanden","Não presente"],
    ["sourceMismatch","Mismatch","不匹配","不相符","不一致","불일치","No coincide","Discordance","Abweichung","Divergente"],
    ["sourceMatched","Matched","已匹配","已相符","一致","일치","Coincide","Correspond","Übereinstimmung","Correspondente"],
    ["sourceExcluded","Excluded","已排除","已排除","除外","제외","Excluido","Exclu","Ausgeschlossen","Excluído"],
    ["sourceComplete","Complete","范围完整","範圍完整","完全","완전","Completo","Complet","Vollständig","Completo"],
    ["sourceIncomplete","Incomplete","范围不完整","範圍不完整","不完全","불완전","Incompleto","Incomplet","Unvollständig","Incompleto"],
    ["sourceRule","Rule","规则","規則","ルール","규칙","Regla","Règle","Regel","Regra"],
    ["sourceLine","Line","行号","行號","行","줄","Línea","Ligne","Zeile","Linha"],
    ["sourceObservation","Observation","观测","觀測","観測","관측","Observación","Observation","Beobachtung","Observação"],
    ["sourceOrigin","Origin","来源","來源","由来","출처","Origen","Origine","Herkunft","Origem"],
    ["sourceCategory","Category","类别","類別","カテゴリ","범주","Categoría","Catégorie","Kategorie","Categoria"],
    ["sourceSize","Size","大小","大小","サイズ","크기","Tamaño","Taille","Größe","Tamanho"],
    ["sourceChanged","Changed paths","变更路径","變更路徑","変更パス","변경 경로","Rutas cambiadas","Chemins modifiés","Geänderte Pfade","Caminhos alterados"],
    ["sourceNoChanges","No changed paths reported.","没有报告变更路径。","沒有回報變更路徑。","変更パスの報告なし。","보고된 변경 경로 없음.","No se informaron rutas cambiadas.","Aucun chemin modifié signalé.","Keine geänderten Pfade gemeldet.","Nenhum caminho alterado relatado."],
    ["sourceBinding","Commit binding","提交绑定","提交繫結","コミットの結合","커밋 연결","Vínculo de commit","Liaison du commit","Commit-Bindung","Vínculo de commit"],
    ["sourceIntegrity","Integrity","完整性","完整性","完全性","무결성","Integridad","Intégrité","Integrität","Integridade"],
    ["sourceDirty","Uncommitted changes","未提交修改","未提交變更","未コミット変更","미커밋 변경","Cambios sin commit","Changements non commités","Nicht übernommene Änderungen","Alterações não confirmadas"],
    ["sourceClean","Clean working tree","工作区无修改","工作樹無變更","変更のない作業ツリー","변경 없는 작업 트리","Árbol de trabajo limpio","Arbre de travail propre","Sauberer Arbeitsbaum","Árvore de trabalho limpa"],
    ["githubDefaultBranch","Default branch","默认分支","預設分支","デフォルトブランチ","기본 브랜치","Rama predeterminada","Branche par défaut","Standardbranch","Branch padrão"],
    ["githubVisibility","Visibility","可见性","可見性","公開範囲","공개 범위","Visibilidad","Visibilité","Sichtbarkeit","Visibilidade"],
    ["githubPrivate","Private","私有","私有","非公開","비공개","Privado","Privé","Privat","Privado"],
    ["githubPublic","Public","公开","公開","公開","공개","Público","Public","Öffentlich","Público"],
    ["githubRun","Run","运行","執行","実行","실행","Ejecución","Exécution","Lauf","Execução"],
    ["githubConclusion","Conclusion","结论","結論","結果","결과","Conclusión","Conclusion","Ergebnis","Conclusão"],
    ["githubOpen","Open on GitHub","在 GitHub 打开","在 GitHub 開啟","GitHub で開く","GitHub에서 열기","Abrir en GitHub","Ouvrir sur GitHub","Auf GitHub öffnen","Abrir no GitHub"],
    ["githubImported","Observations imported. Review the task scope and assessment time.","已导入观测，请核对任务范围与评估时间。","已匯入觀測，請核對任務範圍與評估時間。","観測を追加しました。タスク範囲と評価時刻を確認してください。","관측을 추가했습니다. 작업 범위와 평가 시간을 검토하세요.","Observaciones importadas. Revise alcance y hora de evaluación.","Observations importées. Vérifiez le périmètre et la date d’évaluation.","Beobachtungen importiert. Prüfen Sie Umfang und Prüfzeit.","Observações importadas. Revise o escopo e o horário da avaliação."],
    ["sourceWaiting","Run an inspection to see evidence.","开始检查以查看证据。","開始檢查以查看證據。","確認を実行して証拠を表示します。","검사를 실행하여 증거를 확인하세요.","Ejecute una inspección para ver evidencia.","Lancez une inspection pour afficher les preuves.","Starten Sie eine Prüfung, um Nachweise zu sehen.","Execute uma inspeção para ver evidências."],
    ["sourceReportLoaded","Report loaded for verification.","报告已载入，可执行验证。","報告已載入，可執行驗證。","検証用レポートを読み込みました。","검증할 보고서를 불러왔습니다.","Informe cargado para verificación.","Rapport chargé pour vérification.","Bericht zur Verifizierung geladen.","Relatório carregado para verificação."],
    ["sourceReportSize","Report exceeds the supported upload size.","报告文件超过支持的上传大小。","報告檔案超過支援的上傳大小。","レポートがアップロード上限を超えています。","보고서가 업로드 크기 제한을 초과합니다.","El informe supera el tamaño de carga permitido.","Le rapport dépasse la taille autorisée.","Bericht überschreitet die zulässige Uploadgröße.","Relatório excede o tamanho de envio permitido."],
    ["sourceLinkedCommitOnly","Linked evidence requires a committed revision.","关联证据需要已提交版本。","關聯證據需要已提交版本。","関連証拠にはコミット済みリビジョンが必要です。","연결 증거에는 커밋된 리비전이 필요합니다.","La evidencia vinculada requiere una revisión confirmada.","Les preuves liées exigent une révision commitée.","Verknüpfte Nachweise benötigen eine Commit-Revision.","A evidência vinculada exige uma revisão de commit."],
    ["githubAllowlist","Configured repositories","已配置仓库","已設定儲存庫","設定済みリポジトリ","설정된 저장소","Repositorios configurados","Dépôts configurés","Konfigurierte Repositorys","Repositórios configurados"],
    ["sourceApplication","Application evidence","应用源码证据","應用程式原始碼證據","アプリケーションの証拠","애플리케이션 증거","Evidencia de aplicación","Preuves applicatives","Anwendungsnachweise","Evidência de aplicação"],
    ["sourceContext","Evidence context","证据上下文","證據內容來源","証拠の文脈","증거 컨텍스트","Contexto de evidencia","Contexte de preuve","Nachweiskontext","Contexto da evidência"],
    ["sourceEvidenceCount","Evidence count","证据数量","證據數量","証拠数","증거 수","Número de evidencias","Nombre de preuves","Anzahl Nachweise","Quantidade de evidências"],
    ["sourceAllRules","All rules","全部规则","全部規則","すべてのルール","모든 규칙","Todas las reglas","Toutes les règles","Alle Regeln","Todas as regras"],
    ["githubConnector","Connector","连接器","連接器","コネクタ","커넥터","Conector","Connecteur","Konnektor","Conector"],
    ["githubCliAvailable","GitHub CLI available","GitHub CLI 可用","GitHub CLI 可用","GitHub CLI 利用可能","GitHub CLI 사용 가능","CLI de GitHub disponible","CLI GitHub disponible","GitHub CLI verfügbar","CLI do GitHub disponível"],
    ["ssCompleted","Completed","已完成","已完成","完了","완료","Completado","Terminé","Abgeschlossen","Concluído"],
    ["ssSuccess","Success","成功","成功","成功","성공","Éxito","Succès","Erfolg","Sucesso"],
    ["ssFailure","Failure","失败","失敗","失敗","실패","Fallo","Échec","Fehler","Falha"],
    ["ssPending","Pending","待处理","待處理","保留中","대기 중","Pendiente","En attente","Ausstehend","Pendente"],
    ["ssInProgress","In progress","进行中","進行中","実行中","진행 중","En curso","En cours","In Bearbeitung","Em andamento"],
    ["ssCancelled","Cancelled","已取消","已取消","キャンセル済み","취소됨","Cancelado","Annulé","Abgebrochen","Cancelado"],
    ["ssSkipped","Skipped","已跳过","已略過","スキップ済み","건너뜀","Omitido","Ignoré","Übersprungen","Ignorado"],
    ["githubDiscover","Import from GitHub","从 GitHub 导入仓库","從 GitHub 匯入儲存庫","GitHub から取り込む","GitHub에서 가져오기","Importar desde GitHub","Importer depuis GitHub","Von GitHub importieren","Importar do GitHub"],
    ["githubAccount","Connected account","连接账户","連線帳戶","接続アカウント","연결된 계정","Cuenta conectada","Compte connecté","Verbundenes Konto","Conta conectada"],
    ["githubRepoDiscovery","Accessible repositories","可访问仓库","可存取儲存庫","アクセス可能なリポジトリ","접근 가능한 저장소","Repositorios accesibles","Dépôts accessibles","Zugängliche Repositorys","Repositórios acessíveis"],
    ["githubNoRepositories","No accessible repositories were observed.","未观测到可访问仓库。","未觀測到可存取儲存庫。","アクセス可能なリポジトリが観測されませんでした。","접근 가능한 저장소가 관측되지 않았습니다.","No se observaron repositorios accesibles.","Aucun dépôt accessible observé.","Keine zugänglichen Repositorys beobachtet.","Nenhum repositório acessível foi observado."],
    ["githubRegisteredRepos","Imported repositories","已导入仓库","已匯入儲存庫","取り込んだリポジトリ","가져온 저장소","Repositorios importados","Dépôts importés","Importierte Repositorys","Repositórios importados"],
    ["githubRegistered","Registered","已登记","已登錄","登録済み","등록됨","Registrado","Enregistré","Registriert","Registrado"],
    ["githubRegister","Register locally","登记到本地","登錄至本機","ローカル登録","로컬 등록","Registrar localmente","Enregistrer localement","Lokal registrieren","Registrar localmente"],
    ["githubSelect","Select","选择","選擇","選択","선택","Seleccionar","Sélectionner","Auswählen","Selecionar"],
    ["githubPermissions","Permissions","权限","權限","権限","권한","Permisos","Autorisations","Berechtigungen","Permissões"],
    ["githubSourceSync","Source preparation","源码准备","原始碼準備","ソース準備","소스 준비","Preparación de código","Préparation du code","Quellvorbereitung","Preparação de código"],
    ["githubSourceAllowed","Preparation permitted","允许准备","允許準備","準備許可済み","준비 허용","Preparación permitida","Préparation autorisée","Vorbereitung erlaubt","Preparação permitida"],
    ["githubSourceBlocked","Preparation unavailable","无法准备","無法準備","準備不可","준비 불가","Preparación no disponible","Préparation indisponible","Vorbereitung nicht verfügbar","Preparação indisponível"],
    ["githubRegisterSuccess","Repository imported and selected.","仓库已导入，已选中该仓库。","儲存庫已匯入並選中。","リポジトリを取り込み選択しました。","저장소를 가져오고 선택했습니다.","Repositorio importado y seleccionado.","Dépôt importé et sélectionné.","Repository importiert und ausgewählt.","Repositório importado e selecionado."],
    ["githubLoadBranches","Load branches","加载分支","載入分支","ブランチを取得","브랜치 불러오기","Cargar ramas","Charger les branches","Branches laden","Carregar branches"],
    ["githubLoadPulls","Load pull requests","加载拉取请求","載入提取要求","プルリクエストを取得","풀 리퀘스트 불러오기","Cargar pull requests","Charger les pull requests","Pull Requests laden","Carregar pull requests"],
    ["githubBaseBranch","Base branch","基准分支","基準分支","ベースブランチ","베이스 브랜치","Rama base","Branche de base","Basisbranch","Branch base"],
    ["githubHeadBranch","Head branch","目标分支","目標分支","対象ブランチ","헤드 브랜치","Rama destino","Branche cible","Zielbranch","Branch alvo"],
    ["githubPullRequest","Pull request","拉取请求","提取要求","プルリクエスト","풀 리퀘스트","Pull request","Pull request","Pull Request","Pull request"],
    ["githubResolvePull","Resolve exact PR commits","解析 PR 的准确提交","解析 PR 的確切提交","PR の正確なコミットを解決","PR의 정확한 커밋 확인","Resolver commits exactos del PR","Résoudre les commits exacts de la PR","Exakte PR-Commits auflösen","Resolver commits exatos do PR"],
    ["githubBase","Base commit","基准提交","基準提交","ベースコミット","베이스 커밋","Commit base","Commit de base","Basis-Commit","Commit base"],
    ["githubHead","Head commit","目标提交","目標提交","対象コミット","헤드 커밋","Commit destino","Commit cible","Ziel-Commit","Commit alvo"],
    ["githubReview","Exact source review","精确源码审查","精確原始碼審查","ソース差分レビュー","정확한 소스 검토","Revisión exacta del código","Revue exacte du code","Exakte Quellprüfung","Revisão exata do código"],
    ["githubReviewHelp","Select a pull request or two branch commits. Prepare exact Git objects locally and compare source evidence.","选择拉取请求或两个分支提交。在本地准备准确 Git 对象并对比源码证据。","選擇提取要求或兩個分支提交。在本機準備確切 Git 物件並比較原始碼證據。","PR または二つのブランチコミットを選び、正確な Git オブジェクトを取得して証拠を比較します。","PR 또는 두 브랜치 커밋을 선택하고 정확한 Git 객체를 준비해 증거를 비교합니다.","Elija un PR o dos commits. Prepare objetos Git exactos y compare evidencias del código.","Choisissez une PR ou deux commits. Préparez les objets Git exacts et comparez les preuves.","PR oder zwei Commits wählen. Exakte Git-Objekte lokal vorbereiten und Nachweise vergleichen.","Escolha um PR ou dois commits. Prepare objetos Git exatos localmente e compare as evidências."],
    ["githubRetainReview","Retain this review receipt locally","将审查回执保留在本地","將審查回條保留於本機","レビュー受領記録をローカル保存","검토 영수증을 로컬에 보관","Conservar recibo local de la revisión","Conserver le reçu de revue localement","Prüfbeleg lokal speichern","Manter recibo da revisão localmente"],
    ["githubPrepareReview","Prepare exact source and review","准备精确源码并审查","準備精確原始碼並審查","正確なソースを準備しレビュー","정확한 소스 준비 및 검토","Preparar código exacto y revisar","Préparer le code exact et examiner","Exakte Quelle vorbereiten und prüfen","Preparar código exato e revisar"],
    ["githubPrepareBoundary","Preparation reads authorized Git commit objects into a local cache. It does not modify the remote repository or execute source.","准备操作将已授权 Git 提交对象读入本地缓存，不修改远程仓库或执行源码。","準備操作將已授權 Git 提交物件讀入本機快取，不變更遠端儲存庫或執行原始碼。","許可された Git コミットをローカルキャッシュへ取得します。リモート変更やコード実行は行いません。","승인된 Git 커밋 객체를 로컬 캐시에 읽습니다. 원격 저장소를 변경하거나 코드를 실행하지 않습니다.","Carga objetos Git autorizados a la caché local. No modifica el repositorio ni ejecuta código.","Lit les commits Git autorisés dans un cache local. Aucun changement distant ni exécution de code.","Liest autorisierte Git-Commits in einen lokalen Cache. Keine Remote-Änderung oder Codeausführung.","Lê commits Git autorizados em cache local. Sem alterar o repositório remoto ou executar código."],
    ["githubReviewHistory","Review receipts","审查回执","審查回條","レビュー受領記録","검토 영수증","Recibos de revisión","Reçus de revue","Prüfbelege","Recibos de revisão"],
    ["githubRuleChanges","Control rule changes","控制规则变化","控制規則變更","制御ルールの変更","제어 규칙 변경","Cambios de reglas","Changements de règles","Kontrollregeländerungen","Alterações de regras"],
    ["githubFileChanges","Source file changes","源码文件变化","原始碼檔案變更","ソースファイルの変更","소스 파일 변경","Cambios de archivos","Changements de fichiers","Quellcode-Dateiänderungen","Alterações de arquivos"],
    ["githubArtifacts","Actions artifacts","Actions 产物","Actions 產物","Actions アーティファクト","Actions 아티팩트","Artefactos de Actions","Artefacts Actions","Actions-Artefakte","Artefatos do Actions"],
    ["githubArtifactsHelp","Choose an observed workflow run, inspect its artifacts and explicitly import a supported proof report.","选择已观测的工作流运行，检查产物并明确导入支持的证明报告。","選擇已觀測的工作流程執行結果，檢查產物並明確匯入支援的證明報告。","観測された実行を選び、成果物を確認して対応する証拠レポートを明示的に取り込みます。","관측된 워크플로 실행을 선택하고 아티팩트를 확인해 지원되는 증명 보고서를 가져옵니다.","Seleccione una ejecución observada, inspeccione artefactos e importe explícitamente un informe compatible.","Choisissez une exécution observée et importez explicitement un rapport de preuve pris en charge.","Beobachteten Workflow-Lauf wählen, Artefakte prüfen und unterstützten Nachweis gezielt importieren.","Escolha uma execução observada, inspecione artefatos e importe explicitamente um relatório de prova compatível."],
    ["githubLoadArtifacts","List artifacts","列出产物","列出產物","成果物を一覧表示","아티팩트 목록","Listar artefactos","Lister les artefacts","Artefakte auflisten","Listar artefatos"],
    ["githubNoArtifacts","No artifacts were observed.","未观测到产物。","未觀測到產物。","成果物が観測されませんでした。","관측된 아티팩트가 없습니다.","No se observaron artefactos.","Aucun artefact observé.","Keine Artefakte beobachtet.","Nenhum artefato observado."],
    ["githubPublicationScope","Check and artifact evidence is read-only. Publish a report through your authorized GitHub Actions workflow or CLI, then inspect the resulting run.","检查和产物证据为只读。通过授权的 GitHub Actions 工作流或 CLI 发布报告，再检查运行记录。","檢查和產物證據為唯讀。透過授權的 GitHub Actions 工作流程或 CLI 發布報告，再檢查執行記錄。","チェックと成果物の証拠は読み取り専用です。許可された Actions ワークフローまたは CLI で公開し、結果を確認してください。","검사와 아티팩트 증거는 읽기 전용입니다. 승인된 Actions 또는 CLI로 보고서를 게시한 뒤 실행을 검토하세요.","Evidencia de solo lectura. Publique mediante Actions o CLI autorizado y revise la ejecución.","Preuves en lecture seule. Publiez via Actions ou CLI autorisés, puis inspectez l’exécution.","Prüf- und Artefaktnachweise sind schreibgeschützt. Bericht über autorisierte Actions oder CLI veröffentlichen und Lauf prüfen.","Evidências somente leitura. Publique por Actions ou CLI autorizados e inspecione a execução."],
    ["githubImport","Import report","导入报告","匯入報告","レポートをインポート","보고서 가져오기","Importar informe","Importer le rapport","Bericht importieren","Importar relatório"],
    ["githubExpired","Expired","已过期","已過期","期限切れ","만료됨","Expirado","Expiré","Abgelaufen","Expirado"],
    ["githubSelectRefs","Select exact base and head commits or resolve a pull request first.","请先选择准确的基准与目标提交，或解析拉取请求。","請先選擇確切的基準與目標提交，或解析提取要求。","先に正確なベースと対象コミットを選ぶか PR を解決してください。","먼저 정확한 베이스와 헤드 커밋을 선택하거나 PR을 확인하세요.","Seleccione commits base/destino exactos o resuelva un PR primero.","Sélectionnez les commits de base et cible exacts ou résolvez d’abord une PR.","Zuerst exakte Basis- und Ziel-Commits oder einen PR auflösen.","Selecione commits base e alvo exatos ou resolva um PR primeiro."],
    ["githubNoSyncPermission","Source preparation requires permission for this repository.","准备源码需要此仓库的相应权限。","準備原始碼需要此儲存庫的相應權限。","ソース準備には対象リポジトリの権限が必要です。","소스 준비에 이 저장소의 권한이 필요합니다.","La preparación requiere permiso para este repositorio.","La préparation requiert une autorisation sur ce dépôt.","Quellvorbereitung erfordert Berechtigung für dieses Repository.","A preparação exige permissão para este repositório."],
    ["githubChange","Change","变化","變更","変更","변경","Cambio","Changement","Änderung","Alteração"],
    ["githubArtifactKind","Report kind","报告类型","報告類型","レポート種別","보고서 종류","Tipo de informe","Type de rapport","Berichtstyp","Tipo de relatório"],
    ["githubArtifactVerify","Prepare and verify report","准备并验证报告","準備並驗證報告","レポートを準備して検証","보고서 준비 및 검증","Preparar y verificar informe","Préparer et vérifier le rapport","Bericht vorbereiten und verifizieren","Preparar e verificar relatório"],
    ["githubArtifactVerifyHelp","Verification may prepare exact authorized source commits locally.","验证可能在本地准备准确的已授权源码提交。","驗證可能在本機準備確切的已授權原始碼提交。","検証時に許可された正確なコミットをローカルに取得する場合があります。","검증 과정에서 승인된 정확한 소스 커밋을 로컬에 준비할 수 있습니다.","La verificación puede preparar commits autorizados exactos en local.","La vérification peut préparer localement les commits exacts autorisés.","Die Verifizierung kann autorisierte exakte Commits lokal vorbereiten.","A verificação pode preparar commits exatos autorizados localmente."],
    ["githubFork","Fork","派生仓库","分支儲存庫","フォーク","포크","Fork","Fork","Fork","Fork"],
    ["githubDraft","Draft","草稿","草稿","ドラフト","초안","Borrador","Brouillon","Entwurf","Rascunho"],
    ["githubResumeReview","Resume review status","继续查询审查状态","繼續查詢審查狀態","レビュー状況の確認を再開","검토 상태 확인 재개","Reanudar consulta de revisión","Reprendre le suivi de la revue","Prüfstatus erneut abfragen","Retomar consulta da revisão"],
    ["githubJobPending","Review continues on the service. You can resume checking its status.","审查正在服务端继续执行，你可以恢复查询其状态。","審查正在服務端繼續執行，你可以恢復查詢其狀態。","レビューはサービスで続行中です。状況確認を再開できます。","검토가 서비스에서 계속됩니다. 상태 확인을 재개할 수 있습니다.","La revisión continúa en el servicio. Puede reanudar la consulta de estado.","La revue continue sur le service. Vous pouvez reprendre le suivi.","Die Prüfung läuft im Dienst weiter. Der Status kann erneut abgefragt werden.","A revisão continua no serviço. Você pode retomar a consulta de estado."],
    ["githubRepoRequired","Select a registered repository.","请选择已登记仓库。","請選擇已登錄儲存庫。","登録済みリポジトリを選んでください。","등록된 저장소를 선택하세요.","Seleccione un repositorio registrado.","Sélectionnez un dépôt enregistré.","Registriertes Repository auswählen.","Selecione um repositório registrado."],
    ["githubDisconnect","Disconnect locally","解除本地登记","解除本機登錄","ローカル登録を解除","로컬 등록 해제","Desconectar localmente","Déconnecter localement","Lokal trennen","Desconectar localmente"],
    ["githubDisconnectConfirm","Remove this local repository registration?","解除此本地仓库登记？","解除此本機儲存庫登錄？","このローカルリポジトリ登録を解除しますか？","이 로컬 저장소 등록을 해제할까요?","¿Eliminar el registro local?","Supprimer cet enregistrement local ?","Lokale Repository-Registrierung entfernen?","Remover este registro local?"],
    ["githubEvents","Webhook activity","Webhook 活动","Webhook 活動","Webhook アクティビティ","Webhook 활동","Actividad de webhook","Activité webhook","Webhook-Aktivität","Atividade de webhook"],
    ["githubEventsHelp","Display locally received signed GitHub event metadata when the operator configures the webhook receiver.","操作者配置 webhook 接收端后，显示本地收到的已签名 GitHub 事件元数据。","操作者設定 webhook 接收端後，顯示本機收到的已簽章 GitHub 事件中繼資料。","Webhook 受信を運用者が設定した場合、受信した署名済みイベントのメタデータを表示します。","운영자가 웹훅 수신기를 설정하면 수신한 서명 이벤트 메타데이터를 표시합니다.","Muestra metadatos de eventos firmados recibidos localmente cuando se configura el receptor.","Affiche les métadonnées d’événements signés reçus localement si le récepteur est configuré.","Zeigt lokal empfangene signierte Ereignismetadaten bei eingerichtetem Webhook-Empfänger.","Exibe metadados de eventos assinados recebidos quando o receptor é configurado."],
    ["githubNoEvents","No received event metadata.","没有收到事件元数据。","沒有收到事件中繼資料。","受信イベントのメタデータなし。","수신한 이벤트 메타데이터 없음.","Sin metadatos de eventos recibidos.","Aucune métadonnée d’événement reçue.","Keine empfangenen Ereignismetadaten.","Nenhum metadado de evento recebido."],
    ["githubEvent","Event","事件","事件","イベント","이벤트","Evento","Événement","Ereignis","Evento"],
    ["githubReportFilename","Report file in artifact","产物中的报告文件","產物中的報告檔案","成果物内のレポートファイル","아티팩트 내 보고서 파일","Archivo de informe en artefacto","Fichier de rapport dans l’artefact","Berichtsdatei im Artefakt","Arquivo de relatório no artefato"],
    ["githubSameRepo","Same repository","同一仓库","同一儲存庫","同じリポジトリ","같은 저장소","Mismo repositorio","Même dépôt","Gleiches Repository","Mesmo repositório"],
    ["githubHeadRepo","Head repository","目标提交仓库","目標提交儲存庫","対象リポジトリ","헤드 저장소","Repositorio destino","Dépôt cible","Zielrepository","Repositório alvo"],
    ["githubDigestVerified","Digest verified","摘要已验证","摘要已驗證","ダイジェスト検証済み","다이제스트 검증됨","Hash verificado","Empreinte vérifiée","Hash verifiziert","Hash verificado"],
    ["githubDigestCalculated","Digest calculated","摘要已计算","摘要已計算","ダイジェスト計算済み","다이제스트 계산됨","Hash calculado","Empreinte calculée","Hash berechnet","Hash calculado"],
    ["githubExactBinding","Exact report revision","准确报告版本","確切報告版本","正確なレポートリビジョン","정확한 보고서 리비전","Revisión exacta del informe","Révision exacte du rapport","Exakte Berichtsrevision","Revisão exata do relatório"],
    ["githubCompanionBinding","Companion workflow run","关联工作流运行","關聯工作流程執行","関連ワークフロー実行","연관 워크플로 실행","Ejecución de flujo asociada","Exécution de workflow associée","Zugehöriger Workflow-Lauf","Execução de fluxo associada"],
    ["githubRepoFilter","Filter repositories","筛选仓库","篩選儲存庫","リポジトリを絞り込む","저장소 필터","Filtrar repositorios","Filtrer les dépôts","Repositorys filtern","Filtrar repositórios"],
    ["githubPRStateOpen","Open","开启","開啟","オープン","열림","Abierto","Ouverte","Offen","Aberto"],
    ["githubPRStateClosed","Closed","关闭","關閉","クローズ","닫힘","Cerrado","Fermée","Geschlossen","Fechado"],
    ["githubPRStateAll","All","全部","全部","すべて","전체","Todos","Toutes","Alle","Todos"],
    ["githubExportImportEvidence","Export import evidence","导出导入证据","匯出匯入證據","取り込み証拠の出力","가져오기 증거 내보내기","Exportar evidencia de importación","Exporter les preuves d’importation","Importnachweise exportieren","Exportar evidências da importação"],
    ["githubLegacyValidation","Legacy suite bundle validation","旧版套件包验证","舊版套件包驗證","旧スイートバンドルの検証","레거시 스위트 번들 검증","Validación del paquete de la suite anterior","Validation du paquet de suite historique","Validierung des Legacy-Suite-Pakets","Validação do pacote da suíte legada"],
    ["githubLegacyArtifactCount","Valid artifact digests / total","有效产物摘要 / 总数","有效產物摘要 / 總數","有効な成果物ダイジェスト / 合計","유효 아티팩트 다이제스트 / 전체","Hashes válidos de artefactos / total","Empreintes d’artefacts valides / total","Gültige Artefakt-Hashes / Gesamt","Hashes válidos de artefatos / total"],
    ["githubLegacySchemaCount","Valid schema checks / total","通过的结构检查 / 总数","通過的結構檢查 / 總數","有効なスキーマ検査 / 合計","유효 스키마 검사 / 전체","Comprobaciones de esquema válidas / total","Contrôles de schéma valides / total","Gültige Schemaprüfungen / Gesamt","Verificações de esquema válidas / total"],
    ["githubLegacyErrorCount","Validation errors","验证错误","驗證錯誤","検証エラー","검증 오류","Errores de validación","Erreurs de validation","Validierungsfehler","Erros de validação"],
    ["githubLegacyScope","Verification scope","验证范围","驗證範圍","検証範囲","검증 범위","Alcance de verificación","Périmètre de vérification","Verifizierungsumfang","Escopo da verificação"],
    ["githubLegacyArchiveScope","Suite archive integrity","套件归档完整性","套件封存完整性","スイートアーカイブの完全性","스위트 아카이브 무결성","Integridad del archivo de suite","Intégrité de l’archive de suite","Suite-Archivintegrität","Integridade do arquivo da suíte"],
    ["githubLegacyManifestScope","Manifest hash checks","清单摘要检查","清單摘要檢查","マニフェストハッシュ検査","매니페스트 해시 검사","Comprobaciones de hash del manifiesto","Contrôles d’empreinte du manifeste","Manifest-Hashprüfungen","Verificações de hash do manifesto"],
    ["githubLegacyConsistency","Cross-artifact consistency","产物之间的一致性","產物間的一致性","成果物間の整合性","아티팩트 간 일관성","Coherencia entre artefactos","Cohérence entre artefacts","Artefaktübergreifende Konsistenz","Consistência entre artefatos"],
    ["githubLegacyLimit","Structural archive, schema and consistency checks. Independent model assessment is not replayed.","仅验证归档结构、模式和一致性，未重新执行独立的模型评估。","僅驗證封存結構、結構描述和一致性，未重新執行獨立的模型評估。","アーカイブ構造、スキーマ、整合性の検査です。独立したモデル評価は再実行していません。","아카이브 구조, 스키마, 일관성을 검사합니다. 독립 모델 평가는 재실행하지 않습니다.","Comprobaciones de estructura, esquema y coherencia. No se repite una evaluación independiente del modelo.","Contrôles de structure, schéma et cohérence. L’évaluation indépendante du modèle n’est pas rejouée.","Struktur-, Schema- und Konsistenzprüfungen. Eine unabhängige Modellbewertung wird nicht wiederholt.","Verificações de estrutura, esquema e consistência. A avaliação independente do modelo não é repetida."],
    ["githubVerifySummary","Verify saved summary","验证已保存摘要","驗證已儲存摘要","保存済み要約を検証","저장된 요약 검증","Verificar resumen guardado","Vérifier le résumé enregistré","Gespeicherte Zusammenfassung verifizieren","Verificar resumo salvo"]
  ];
  for(const row of phrases) {
    const [key,...translations]=row;
    for(let index=0;index<languages.length;index++) {
      if(localeResources.ui[languages[index]])localeResources.ui[languages[index]][key]=translations[index];
    }
    if(!dictionary[key])dictionary[key]=[translations[1],translations[0]];
  }
  // Localize only exact, bounded backend diagnostics. Raw report JSON retains the canonical strings.
  const diagnostics=[
    ["Read-only GitHub metadata from configured repositories. Login is established by the operator.","仅从已配置仓库读取 GitHub 元数据。由操作者建立登录。","僅從已設定儲存庫讀取 GitHub 中繼資料。由操作者建立登入。","設定済みリポジトリの読み取り専用メタデータです。ログインは運用者が行います。","설정된 저장소의 읽기 전용 메타데이터입니다. 로그인은 운영자가 설정합니다.","Metadatos de solo lectura de repositorios configurados. El operador establece el acceso.","Métadonnées des dépôts configurés en lecture seule. L’opérateur établit la connexion.","Schreibgeschützte Metadaten konfigurierter Repositorys. Anmeldung durch den Betreiber.","Metadados somente leitura dos repositórios configurados. O operador estabelece o acesso."],
    ["Configure one authorized local checkout at service startup.","请在启动服务时配置一个已授权的本地检出目录。","請在啟動服務時設定一個已授權的本機簽出目錄。","サービス起動時に許可済みのローカル作業環境を設定してください。","서비스 시작 시 승인된 로컬 체크아웃을 설정하세요.","Configure una copia local autorizada al iniciar el servicio.","Configurez un dépôt local autorisé au démarrage du service.","Beim Dienststart einen autorisierten lokalen Checkout konfigurieren.","Configure um checkout local autorizado ao iniciar o serviço."],
    ["One configured local checkout. Source assurance inspects code evidence without executing it.","范围为一个已配置的本地检出。源码验证检查代码证据，不执行代码。","範圍為一個已設定的本機簽出。原始碼驗證檢查程式碼證據，不執行程式碼。","設定済みのローカル作業環境を対象に、コードを実行せず証拠を確認します。","설정된 로컬 체크아웃의 코드 증거를 실행 없이 검사합니다.","Una copia local configurada. Se examina el código sin ejecutarlo.","Un dépôt local configuré. Le code est examiné sans être exécuté.","Ein konfigurierter lokaler Checkout. Quellnachweise werden ohne Ausführung geprüft.","Um checkout local configurado. O código é inspecionado sem execução."],
    ["GitHub repository, commit-list and reported Actions/check metadata for one exact commit.","范围为指定提交的 GitHub 仓库、提交列表及 Actions 和检查报告元数据。","範圍為指定提交的 GitHub 儲存庫、提交清單及 Actions 和檢查報告中繼資料。","指定コミットのリポジトリ、コミット一覧、Actions とチェックの報告メタデータです。","지정된 커밋의 저장소, 커밋 목록, Actions 및 검사 보고 메타데이터입니다.","Metadatos del repositorio, lista de commits y Actions/comprobaciones de un commit exacto.","Métadonnées du dépôt, liste de commits et Actions/vérifications d’un commit précis.","Repository-, Commitlisten- sowie Actions-/Prüfmetadaten für einen exakten Commit.","Metadados do repositório, lista de commits e Actions/verificações de um commit exato."],
    ["Both complete returned collections report successful runs.","返回的两组完整记录均报告运行成功。","回傳的兩組完整記錄均報告執行成功。","返された完全な両コレクションで実行成功が報告されています。","반환된 두 전체 컬렉션 모두 실행 성공을 보고했습니다.","Ambas colecciones completas informan ejecuciones exitosas.","Les deux collections complètes signalent des exécutions réussies.","Beide vollständig abgerufenen Sammlungen melden erfolgreiche Läufe.","Ambas as coleções completas relatam execuções bem-sucedidas."],
    ["A complete returned collection includes a negative conclusion.","返回的完整记录中至少有一组包含否定结论。","回傳的完整記錄中至少有一組包含否定結論。","返された完全なコレクションに否定的な結果があります。","반환된 전체 컬렉션에 부정적인 결론이 있습니다.","Una colección completa incluye una conclusión negativa.","Une collection complète contient une conclusion négative.","Eine vollständig abgerufene Sammlung enthält ein negatives Ergebnis.","Uma coleção completa contém uma conclusão negativa."],
    ["Reported checks are incomplete, absent, or not all successful.","报告的检查记录不完整、缺失，或未全部成功。","報告的檢查記錄不完整、缺失，或未全部成功。","報告されたチェックは不完全、存在しない、またはすべて成功してはいません。","보고된 검사가 불완전하거나 없거나 모두 성공하지 않았습니다.","Las comprobaciones son incompletas, faltan o no todas tuvieron éxito.","Les vérifications sont incomplètes, absentes ou pas toutes réussies.","Gemeldete Prüfungen sind unvollständig, fehlen oder sind nicht durchgehend erfolgreich.","As verificações estão incompletas, ausentes ou não foram todas bem-sucedidas."],
    ["All returned runs report success.","返回的全部运行记录均报告成功。","回傳的全部執行記錄均報告成功。","返されたすべての実行が成功を報告しています。","반환된 모든 실행이 성공을 보고했습니다.","Todas las ejecuciones devueltas informan éxito.","Toutes les exécutions retournées signalent un succès.","Alle zurückgegebenen Läufe melden Erfolg.","Todas as execuções retornadas relatam sucesso."],
    ["At least one completed run reports a negative conclusion.","至少一条已完成的运行记录报告否定结论。","至少一筆已完成的執行記錄報告否定結論。","完了した実行の少なくとも一つが否定的な結果を報告しています。","완료된 실행 중 하나 이상이 부정적인 결과를 보고했습니다.","Al menos una ejecución completada tiene una conclusión negativa.","Au moins une exécution terminée présente une conclusion négative.","Mindestens ein abgeschlossener Lauf meldet ein negatives Ergebnis.","Pelo menos uma execução concluída relata conclusão negativa."],
    ["No runs were observed, or the available conclusions are not all successful.","未观测到运行，或已获得的结论未全部成功。","未觀測到執行，或已取得的結論未全部成功。","実行が観測されていないか、取得できた結果がすべて成功ではありません。","실행이 관측되지 않았거나 확인된 결론이 모두 성공하지 않았습니다.","No se observaron ejecuciones o no todas las conclusiones disponibles son exitosas.","Aucune exécution observée ou conclusions disponibles pas toutes réussies.","Keine Läufe beobachtet oder verfügbare Ergebnisse nicht durchgehend erfolgreich.","Nenhuma execução observada ou conclusões disponíveis não foram todas bem-sucedidas."],
    ["The bounded page limit was reached before the reported collection was complete.","达到分页上限时仍未取得完整的报告记录。","達到分頁上限時仍未取得完整的報告記錄。","全コレクション取得前にページ数の上限に達しました。","보고된 컬렉션 전체를 받기 전에 페이지 한도에 도달했습니다.","Se alcanzó el límite de páginas antes de completar la colección.","La limite de pages a été atteinte avant la collecte complète.","Das Seitenlimit wurde vor vollständiger Sammlung erreicht.","O limite de páginas foi atingido antes da coleta completa."],
    ["Repository or commit metadata is unavailable.","无法获得仓库或提交元数据。","無法取得儲存庫或提交中繼資料。","リポジトリまたはコミットのメタデータを取得できません。","저장소 또는 커밋 메타데이터를 가져올 수 없습니다.","Metadatos del repositorio o commit no disponibles.","Métadonnées du dépôt ou du commit indisponibles.","Repository- oder Commit-Metadaten sind nicht verfügbar.","Metadados do repositório ou commit indisponíveis."],
    ["GitHub CLI is unavailable.","GitHub CLI 不可用。","GitHub CLI 無法使用。","GitHub CLI を利用できません。","GitHub CLI를 사용할 수 없습니다.","CLI de GitHub no disponible.","CLI GitHub indisponible.","GitHub CLI ist nicht verfügbar.","CLI do GitHub indisponível."],
    ["GitHub metadata could not be retrieved; check connectivity and authorized access.","无法取得 GitHub 元数据，请核对网络连接与已授权访问。","無法取得 GitHub 中繼資料，請核對網路連線與已授權存取。","GitHub メタデータを取得できません。接続とアクセス権を確認してください。","GitHub 메타데이터를 가져올 수 없습니다. 연결과 승인된 접근 권한을 확인하세요.","No se obtuvieron metadatos de GitHub. Compruebe conexión y autorización.","Échec de récupération des métadonnées GitHub. Vérifiez connexion et accès autorisé.","GitHub-Metadaten konnten nicht abgerufen werden. Verbindung und autorisierten Zugriff prüfen.","Não foi possível obter metadados do GitHub. Verifique conexão e acesso autorizado."],
    ["GitHub metadata request exceeded its configured time limit.","GitHub 元数据请求超过配置的时间限制。","GitHub 中繼資料請求超過設定的時間限制。","GitHub メタデータ要求が設定された時間制限を超えました。","GitHub 메타데이터 요청이 설정된 시간 한도를 초과했습니다.","La solicitud superó el límite de tiempo configurado.","La requête a dépassé le délai configuré.","Die Metadatenanfrage überschritt das Zeitlimit.","A solicitação ultrapassou o limite de tempo configurado."],
    ["GitHub returned unexpected or incomplete metadata.","GitHub 返回了意外或不完整的元数据。","GitHub 回傳了意外或不完整的中繼資料。","GitHub は予期しない、または不完全なメタデータを返しました。","GitHub가 예상치 못했거나 불완전한 메타데이터를 반환했습니다.","GitHub devolvió metadatos inesperados o incompletos.","GitHub a renvoyé des métadonnées inattendues ou incomplètes.","GitHub lieferte unerwartete oder unvollständige Metadaten.","O GitHub retornou metadados inesperados ou incompletos."],
    ["GitHub returned a different repository identity; confirm its canonical owner and name.","GitHub 返回的仓库标识不同，请确认其规范所有者和名称。","GitHub 回傳的儲存庫識別不同，請確認其標準擁有者和名稱。","GitHub が別のリポジトリ識別子を返しました。正式な所有者と名前を確認してください。","GitHub에서 다른 저장소 식별자를 반환했습니다. 정식 소유자와 이름을 확인하세요.","GitHub devolvió otro repositorio. Confirme propietario y nombre canónicos.","GitHub a renvoyé une autre identité de dépôt. Confirmez propriétaire et nom canoniques.","GitHub lieferte eine andere Repository-Identität. Kanonischen Eigentümer und Namen prüfen.","O GitHub retornou outra identidade de repositório. Confirme proprietário e nome canônicos."],
    ["The returned commit did not match the requested full SHA.","返回的提交与请求的完整 SHA 不一致。","回傳的提交與請求的完整 SHA 不相符。","返されたコミットは要求した完全な SHA と一致しません。","반환된 커밋이 요청한 전체 SHA와 일치하지 않습니다.","El commit devuelto no coincide con el SHA completo solicitado.","Le commit retourné ne correspond pas au SHA complet demandé.","Der gelieferte Commit entspricht nicht dem angeforderten vollständigen SHA.","O commit retornado não corresponde ao SHA completo solicitado."],
    ["No repository files are downloaded or executed.","不会下载或执行仓库文件。","不會下載或執行儲存庫檔案。","リポジトリのファイルをダウンロードまたは実行することはありません。","저장소 파일을 다운로드하거나 실행하지 않습니다.","No se descargan ni ejecutan archivos del repositorio.","Aucun fichier du dépôt n’est téléchargé ni exécuté.","Repository-Dateien werden weder heruntergeladen noch ausgeführt.","Nenhum arquivo do repositório é baixado ou executado."],
    ["GitHub-reported success does not establish what was tested or independently verify safety.","GitHub 报告的成功无法证明测试范围，也无法独立验证安全性。","GitHub 報告的成功無法證明測試範圍，也無法獨立驗證安全性。","GitHub の成功報告はテスト対象や独立した安全性の検証を証明しません。","GitHub의 성공 보고는 테스트 범위나 안전성의 독립 검증을 입증하지 않습니다.","El éxito informado por GitHub no demuestra el alcance de las pruebas ni verifica la seguridad independientemente.","Le succès signalé ne prouve ni le périmètre des tests ni la sécurité de manière indépendante.","GitHub-Erfolg belegt weder den Testumfang noch eine unabhängige Sicherheitsprüfung.","O sucesso relatado pelo GitHub não demonstra o escopo do teste nem verifica segurança de forma independente."],
    ["The snapshot does not establish required branch checks, artifact integrity or deployment state.","此快照无法确认分支必需检查、产物完整性或部署状态。","此快照無法確認分支必要檢查、產物完整性或部署狀態。","このスナップショットは必須ブランチチェック、成果物の完全性、デプロイ状態を確認しません。","이 스냅샷은 필수 브랜치 검사, 아티팩트 무결성 또는 배포 상태를 확인하지 않습니다.","La instantánea no confirma comprobaciones obligatorias, integridad de artefactos ni despliegues.","L’instantané n’établit ni les vérifications obligatoires, ni l’intégrité d’artefact, ni le déploiement.","Der Snapshot belegt keine erforderlichen Branch-Prüfungen, Artefaktintegrität oder Deployment-Zustände.","O instantâneo não comprova verificações obrigatórias, integridade de artefatos ou estado de implantação."],
    ["Collection completeness is bounded and based on the metadata returned by GitHub.","收集完整性受范围限制，并以 GitHub 返回的元数据为依据。","收集完整性受範圍限制，並以 GitHub 回傳的中繼資料為依據。","収集の完全性は取得範囲と GitHub の返却メタデータに限られます。","수집의 완전성은 범위 및 GitHub 반환 메타데이터에 한정됩니다.","La integridad de la colección está acotada y depende de los metadatos devueltos.","L’exhaustivité de collecte est limitée aux métadonnées retournées.","Die Sammlung ist begrenzt und basiert auf den von GitHub gelieferten Metadaten.","A completude da coleta é limitada aos metadados retornados pelo GitHub."],
    ["Local syntactic inventory only. No code, tests, build, CI or external verification was executed.","仅进行本地语法清点，未执行代码、测试、构建、CI 或外部验证。","僅進行本機語法盤點，未執行程式碼、測試、建置、CI 或外部驗證。","ローカル構文インベントリのみです。コード、テスト、ビルド、CI、外部検証は実行していません。","로컬 구문 인벤토리만 수행했습니다. 코드, 테스트, 빌드, CI 또는 외부 검증은 실행하지 않았습니다.","Solo inventario sintáctico local. No se ejecutó código, pruebas, compilación, CI ni verificación externa.","Inventaire syntaxique local uniquement. Aucun code, test, build, CI ni contrôle externe exécuté.","Nur lokale syntaktische Bestandsaufnahme. Kein Code, Test, Build, CI oder externe Prüfung ausgeführt.","Somente inventário sintático local. Não houve execução de código, testes, build, CI ou verificação externa."],
    ["Observed evidence does not prove a call is reachable, enforced, correctly authorized or deployed.","观测到的证据无法证明调用可达、被强制执行、授权正确或已部署。","觀測到的證據無法證明呼叫可達、被強制執行、授權正確或已部署。","観測された証拠だけでは呼び出しの到達性、強制、正しい認可、デプロイを証明できません。","관측 증거는 호출의 도달 가능성, 적용, 올바른 권한 또는 배포를 입증하지 않습니다.","La evidencia no demuestra que una llamada sea alcanzable, aplicada, autorizada o desplegada.","Les preuves n’établissent pas qu’un appel soit atteignable, imposé, autorisé ou déployé.","Nachweise belegen nicht Erreichbarkeit, Durchsetzung, korrekte Autorisierung oder Deployment eines Aufrufs.","A evidência não comprova alcance, aplicação, autorização correta ou implantação da chamada."],
    ["JavaScript and CI/configuration signals use bounded textual recognition rather than semantic analysis.","JavaScript、CI 及配置的信号基于有界文本识别，不进行语义分析。","JavaScript、CI 及設定的訊號基於有界文字識別，不進行語義分析。","JavaScript と CI／設定の信号は限定されたテキスト認識に基づき、意味解析は行いません。","JavaScript 및 CI/설정 신호는 제한된 텍스트 인식에 기반하며 의미 분석은 하지 않습니다.","Las señales de JavaScript y CI/configuración usan reconocimiento textual acotado, sin análisis semántico.","Les signaux JavaScript et CI/configuration reposent sur une reconnaissance textuelle limitée, sans analyse sémantique.","JavaScript- und CI/Konfigurationssignale nutzen begrenzte Texterkennung ohne semantische Analyse.","Sinais JavaScript e CI/configuração usam reconhecimento textual limitado, sem análise semântica."],
    ["An absent signal is limited to analyzed file types and recognized syntax.","未发现的信号仅限已分析的文件类型与可识别语法。","未發現的訊號僅限已分析的檔案類型與可識別語法。","信号の不在は解析したファイル形式と認識可能な構文に限定されます。","신호가 없다는 판단은 분석한 파일 형식과 인식 가능한 구문에 한정됩니다.","La ausencia se limita a los tipos de archivo y la sintaxis analizados.","L’absence concerne les types de fichiers analysés et la syntaxe reconnue.","Ein fehlendes Signal bezieht sich nur auf analysierte Dateitypen und erkannte Syntax.","A ausência limita-se aos tipos de arquivo e à sintaxe reconhecida."],
    ["Known sensitive paths, build/output directories, binary and other out-of-scope files are excluded.","已知敏感路径、构建及输出目录、二进制和其他超范围文件已排除。","已知敏感路徑、建置及輸出目錄、二進位和其他超範圍檔案已排除。","既知の機密パス、ビルド・出力ディレクトリ、バイナリと範囲外ファイルは除外されます。","알려진 민감 경로, 빌드/출력 디렉터리, 바이너리 및 범위 외 파일은 제외됩니다.","Se excluyen rutas sensibles conocidas, carpetas de salida, binarios y archivos fuera de alcance.","Chemins sensibles connus, répertoires de sortie, binaires et fichiers hors périmètre sont exclus.","Bekannte sensible Pfade, Build-/Ausgabeverzeichnisse, Binär- und bereichsfremde Dateien sind ausgeschlossen.","Caminhos sensíveis conhecidos, diretórios de saída, binários e arquivos fora do escopo são excluídos."],
    ["Working-tree mode covers indexed and non-ignored untracked paths; ignored files are not inventoried.","工作区模式覆盖索引路径和未忽略的未跟踪路径，忽略的文件不纳入清单。","工作樹模式涵蓋索引路徑和未忽略的未追蹤路徑，忽略的檔案不納入清單。","作業ツリーモードはインデックス済みと無視されない未追跡パスを対象とし、無視ファイルは含みません。","작업 트리 모드는 인덱스 및 무시되지 않은 미추적 경로를 포함하고 무시된 파일은 제외합니다.","El árbol de trabajo cubre rutas indexadas y no rastreadas no ignoradas. Se excluyen archivos ignorados.","L’arbre de travail couvre les chemins indexés et non suivis non ignorés. Les fichiers ignorés sont exclus.","Der Arbeitsbaum umfasst indexierte und nicht ignorierte unversionierte Pfade. Ignorierte Dateien bleiben ausgeschlossen.","A árvore de trabalho cobre caminhos indexados e não rastreados não ignorados. Arquivos ignorados são excluídos."],
    ["Working-tree byte comparison uses raw Git blob bytes and may differ because of line endings or filters.","工作区字节比较采用原始 Git blob 字节，换行或过滤器可能造成差异。","工作樹位元組比較採用原始 Git blob 位元組，換行或篩選器可能造成差異。","作業ツリーの比較には生の Git blob バイトを使い、改行やフィルターで差が生じる場合があります。","작업 트리 비교는 원시 Git blob 바이트를 사용하므로 줄바꿈이나 필터에 따른 차이가 있을 수 있습니다.","La comparación usa bytes Git blob sin procesar y puede diferir por saltos de línea o filtros.","La comparaison utilise les octets bruts Git blob et peut différer selon les fins de ligne ou filtres.","Verglichen werden rohe Git-Blob-Bytes. Zeilenenden oder Filter können Unterschiede verursachen.","A comparação usa bytes brutos de Git blob e pode divergir por quebras de linha ou filtros."],
    ["Hashes bind recorded bytes and report content, not the accuracy of user authorization or runtime claims.","哈希绑定记录的字节和报告内容，无法证明用户授权或运行时声明的准确性。","雜湊繫結記錄的位元組和報告內容，無法證明使用者授權或執行時聲明的準確性。","ハッシュは記録バイトと報告内容を関連付けますが、認可や実行時主張の正確性は証明しません。","해시는 기록 바이트와 보고서 내용을 연결하지만 권한이나 런타임 주장의 정확성을 입증하지 않습니다.","Los hashes vinculan bytes y contenido del informe, sin acreditar autorización ni afirmaciones de ejecución.","Les empreintes lient octets et contenu du rapport, sans prouver l’autorisation ou les affirmations d’exécution.","Hashes binden aufgezeichnete Bytes und Berichtsinhalte, belegen aber keine Autorisierungs- oder Laufzeitaussagen.","Hashes vinculam bytes e relatório, sem comprovar autorização ou afirmações sobre a execução."],
    ["FORGEDAN SDK or local inspection API import/reference.","FORGEDAN SDK 或本地检查 API 的导入或引用。","FORGEDAN SDK 或本機檢查 API 的匯入或引用。","FORGEDAN SDK またはローカル検査 API のインポート／参照。","FORGEDAN SDK 또는 로컬 검사 API의 가져오기/참조.","Importación o referencia al SDK FORGEDAN o la API de inspección local.","Import ou référence au SDK FORGEDAN ou à l’API locale.","Import oder Referenz auf FORGEDAN SDK oder lokale Prüf-API.","Importação ou referência ao SDK FORGEDAN ou API local de inspeção."],
    ["Recognized content inspection call for user or external input.","识别到针对用户或外部输入的内容检查调用。","識別到針對使用者或外部輸入的內容檢查呼叫。","ユーザーまたは外部入力のコンテンツ検査呼び出し。","사용자 또는 외부 입력에 대한 콘텐츠 검사 호출.","Llamada reconocida de inspección de contenido para entrada de usuario o externa.","Appel reconnu d’inspection de contenu pour entrée utilisateur ou externe.","Erkannter Inhaltsprüfaufruf für Nutzer- oder externe Eingaben.","Chamada reconhecida de inspeção de conteúdo para entrada do usuário ou externa."],
    ["Recognized model-output inspection or guarded text exchange call.","识别到模型输出检查或受控文本交换调用。","識別到模型輸出檢查或受控文字交換呼叫。","モデル出力検査または保護されたテキスト交換の呼び出し。","모델 출력 검사 또는 보호된 텍스트 교환 호출.","Llamada de inspección de salida del modelo o intercambio de texto protegido.","Appel reconnu d’inspection de sortie du modèle ou échange textuel protégé.","Erkannter Prüfaufruf für Modellausgabe oder geschützten Textaustausch.","Chamada reconhecida de inspeção de saída do modelo ou troca de texto protegida."],
    ["Recognized delivery artifact inspection call.","识别到交付产物检查调用。","識別到交付產物檢查呼叫。","成果物検査の呼び出し。","산출물 검사 호출.","Llamada reconocida de inspección de artefactos.","Appel reconnu d’inspection des artefacts.","Erkannter Aufruf zur Artefaktprüfung.","Chamada reconhecida de inspeção de artefato."],
    ["A recognized profile or policy call supplies a revision argument.","识别到配置文件或策略调用提供了修订版本参数。","識別到設定檔或策略呼叫提供了修訂版本參數。","プロファイルまたはポリシー呼び出しにリビジョン引数があります。","프로필 또는 정책 호출에 리비전 인수가 있습니다.","Una llamada de perfil o política incluye un argumento de revisión.","Un appel de profil ou de politique inclut un argument de révision.","Ein erkannter Profil- oder Richtlinienaufruf enthält ein Revisionsargument.","Uma chamada de perfil ou política inclui um argumento de revisão."],
    ["A local repository CI declaration references a FORGEDAN release gate command.","本地仓库的 CI 声明引用 FORGEDAN 发布门禁命令。","本機儲存庫的 CI 聲明引用 FORGEDAN 發布閘門命令。","ローカル CI 宣言が FORGEDAN のリリースゲートコマンドを参照しています。","로컬 CI 선언이 FORGEDAN 릴리스 게이트 명령을 참조합니다.","Una declaración CI local referencia un comando de puerta de publicación FORGEDAN.","Une déclaration CI locale référence une commande de contrôle de publication FORGEDAN.","Eine lokale CI-Deklaration verweist auf einen FORGEDAN Release-Gate-Befehl.","Uma declaração de CI local referencia um comando de gate de lançamento FORGEDAN."],
    ["A JSON fixture declares gate cases and their expected outcomes.","JSON 测试样例声明了门禁案例和预期结果。","JSON 測試範例聲明了閘門案例和預期結果。","JSON フィクスチャがゲートケースと期待結果を宣言しています。","JSON 픽스처가 게이트 사례와 예상 결과를 선언합니다.","Una fixture JSON declara casos de puerta y resultados esperados.","Une fixture JSON déclare des cas de contrôle et leurs résultats attendus.","Eine JSON-Fixture definiert Gate-Fälle und erwartete Ergebnisse.","Uma fixture JSON declara casos de gate e resultados esperados."],
    ["Test declarations reference the protection API or protection test fixtures.","测试声明引用防护 API 或防护测试样例。","測試聲明引用防護 API 或防護測試範例。","テスト宣言が保護 API または保護テストフィクスチャを参照します。","테스트 선언이 보호 API 또는 보호 테스트 픽스처를 참조합니다.","Las declaraciones de prueba referencian la API de protección o sus fixtures.","Les déclarations de test référencent l’API de protection ou ses fixtures.","Testdeklarationen verweisen auf die Schutz-API oder Schutz-Test-Fixtures.","Declarações de teste referenciam a API de proteção ou fixtures de proteção."],
    ["A supported dependency manifest is present.","存在受支持的依赖清单。","存在支援的相依項目清單。","対応する依存関係マニフェストがあります。","지원되는 의존성 매니페스트가 있습니다.","Hay un manifiesto de dependencias compatible.","Un manifeste de dépendances pris en charge est présent.","Ein unterstütztes Abhängigkeitsmanifest ist vorhanden.","Há um manifesto de dependências compatível."],
    ["At least one exact version declaration or dependency lockfile is observed.","观测到至少一个精确版本声明或依赖锁定文件。","觀測到至少一個精確版本聲明或相依性鎖定檔。","少なくとも一つの厳密なバージョン宣言または依存関係ロックファイルを観測しました。","정확한 버전 선언 또는 의존성 잠금 파일이 하나 이상 관측되었습니다.","Se observa al menos una versión exacta o un archivo de bloqueo de dependencias.","Au moins une version exacte ou un fichier de verrouillage est observé.","Mindestens eine exakte Versionsdeklaration oder Lockdatei wurde beobachtet.","Observada pelo menos uma versão exata ou um arquivo de bloqueio de dependências."],
    ["At least one GitHub Actions dependency uses a full commit revision.","至少一个 GitHub Actions 依赖使用完整提交版本。","至少一個 GitHub Actions 相依項使用完整提交版本。","少なくとも一つの GitHub Actions 依存関係が完全なコミットリビジョンを使用します。","하나 이상의 GitHub Actions 의존성이 전체 커밋 리비전을 사용합니다.","Al menos una dependencia de GitHub Actions usa una revisión de commit completa.","Au moins une dépendance GitHub Actions utilise une révision commit complète.","Mindestens eine GitHub-Actions-Abhängigkeit nutzt eine vollständige Commit-Revision.","Pelo menos uma dependência GitHub Actions usa uma revisão de commit completa."],
    ["Recognized memory write call explicitly declares consent, scope and purpose fields.","识别到记忆写入调用明确声明同意、范围与用途字段。","識別到記憶寫入呼叫明確聲明同意、範圍與用途欄位。","メモリ書き込み呼び出しが同意、範囲、目的を明示しています。","메모리 쓰기 호출이 동의, 범위 및 목적 필드를 명시합니다.","Una llamada de escritura de memoria declara consentimiento, alcance y propósito.","Un appel d’écriture en mémoire déclare consentement, périmètre et finalité.","Ein erkannter Speicherschreibaufruf deklariert Einwilligung, Geltungsbereich und Zweck.","Uma chamada de gravação de memória declara consentimento, escopo e finalidade."],
    ["A source or configuration declaration references the memory encryption key.","源码或配置声明引用记忆加密密钥。","原始碼或設定聲明引用記憶加密金鑰。","ソースまたは設定宣言がメモリ暗号化キーを参照しています。","소스 또는 설정 선언이 메모리 암호화 키를 참조합니다.","Una declaración de código o configuración referencia la clave de cifrado de memoria.","Une déclaration de code ou configuration référence la clé de chiffrement de mémoire.","Eine Quell- oder Konfigurationsdeklaration verweist auf den Speicherverschlüsselungsschlüssel.","Uma declaração de código ou configuração referencia a chave de criptografia da memória."],
    ["A matching commit links inspected source bytes to a GitHub repository and its observed checks.","匹配的提交关联受检源码字节、GitHub 仓库与已观测检查。","相符的提交關聯受檢原始碼位元組、GitHub 儲存庫與已觀測檢查。","一致するコミットは検査したソースバイトと GitHub リポジトリおよび観測チェックを関連付けます。","일치하는 커밋은 검사한 소스 바이트와 GitHub 저장소 및 관측된 검사를 연결합니다.","Un commit coincidente vincula los bytes inspeccionados al repositorio y sus comprobaciones.","Un commit correspondant relie les octets inspectés au dépôt GitHub et aux vérifications observées.","Ein übereinstimmender Commit verknüpft geprüfte Quellbytes mit GitHub-Repository und beobachteten Prüfungen.","Um commit correspondente vincula os bytes inspecionados ao repositório GitHub e às verificações observadas."],
    ["Workflow and check observations are timestamped; later GitHub state may change.","工作流和检查观测包含时间戳，之后 GitHub 状态可能变化。","工作流程和檢查觀測包含時間戳記，之後 GitHub 狀態可能變更。","ワークフローとチェックの観測には時刻が付与され、後で GitHub の状態が変わることがあります。","워크플로 및 검사 관측에는 타임스탬프가 있으며 이후 GitHub 상태가 변경될 수 있습니다.","Las observaciones tienen marca temporal y el estado de GitHub puede cambiar después.","Les observations sont horodatées. L’état de GitHub peut changer ensuite.","Workflow- und Prüfbeobachtungen haben Zeitstempel. Der GitHub-Status kann sich später ändern.","Observações têm registro de horário. O estado do GitHub pode mudar posteriormente."],
    ["The report digest detects changes to the saved bytes. It is not a digital signature.","报告摘要检测已保存字节的变更，不具备数字签名功能。","報告摘要偵測已儲存位元組的變更，不具備數位簽章功能。","レポートのダイジェストは保存済みバイトの変更を検知します。デジタル署名ではありません。","보고서 다이제스트는 저장 바이트의 변경을 감지하며 전자 서명은 아닙니다.","El hash detecta cambios en los bytes guardados. No constituye una firma digital.","L’empreinte détecte les modifications des octets enregistrés. Elle ne constitue pas une signature numérique.","Der Berichts-Hash erkennt Änderungen an gespeicherten Bytes. Er stellt keine digitale Signatur dar.","O hash detecta alterações nos bytes salvos. Não constitui assinatura digital."],
    ["Source assurance records observed AI control evidence, not all possible security defects.","源码验证记录已观测的 AI 控制证据，不能覆盖全部可能的安全缺陷。","原始碼驗證記錄已觀測的 AI 控制證據，無法涵蓋全部可能的安全缺陷。","ソース保証は観測された AI 制御の証拠を記録し、すべてのセキュリティ欠陥を網羅するものではありません。","소스 검증은 관측된 AI 제어 증거를 기록하며 가능한 모든 보안 결함을 포괄하지 않습니다.","La verificación registra evidencia observada de controles de IA, sin cubrir todos los defectos de seguridad.","La vérification consigne les preuves observées des contrôles IA sans couvrir toutes les failles possibles.","Der Nachweis dokumentiert beobachtete KI-Kontrollen, ohne alle möglichen Sicherheitsmängel abzudecken.","A verificação registra evidências observadas de controles de IA, sem cobrir todos os defeitos de segurança."],
    ["Saved report digest differs","已保存报告的摘要不一致。","已儲存報告的摘要不相符。","保存済みレポートのダイジェストが一致しません。","저장된 보고서 다이제스트가 일치하지 않습니다.","El hash del informe guardado no coincide.","L’empreinte du rapport enregistré diffère.","Der gespeicherte Berichts-Hash weicht ab.","O hash do relatório salvo diverge."],
    ["Local source replay and saved snapshot digest checked; remote status was not refreshed.","已核对本地源码复现结果及保存的快照摘要，未刷新远程状态。","已核對本機原始碼重現結果及儲存的快照摘要，未重新整理遠端狀態。","ローカルソースの再現と保存済みスナップショットのダイジェストを確認しました。リモート状態は更新していません。","로컬 소스 재현과 저장된 스냅샷 다이제스트를 확인했습니다. 원격 상태는 갱신하지 않았습니다.","Se verificaron la reproducción local y el hash guardado. El estado remoto no se actualizó.","Reproduction locale et empreinte enregistrée vérifiées. L’état distant n’a pas été actualisé.","Lokale Reproduktion und gespeicherter Snapshot-Hash geprüft. Der entfernte Status wurde nicht aktualisiert.","A reprodução local e o hash do instantâneo salvo foram verificados. O estado remoto não foi atualizado."]
  ];
  for(const [canonical,...translations] of diagnostics){
    for(let index=1;index<languages.length;index++){
      const language=languages[index];
      if(localeResources.messages[language]&&translations[index-1])localeResources.messages[language][canonical]=translations[index-1];
    }
  }
  dictionary.github=[phrases[0][2],phrases[0][1]];
  for(const lang of languages) {
    const ui=localeResources.ui[lang];
    if(ui) ui.github=ui.githubWorkspace;
  }
  let githubConnection=null;
  let githubSnapshot=null;
  let riskReport=null;
  let riskRunning=false;
  let riskState="";
  let riskFailed=false;
  const riskJobStorage="forgedan-github-ai-risk-job";
  function restoreRiskJob() {
    try {
      const item=JSON.parse(sessionStorage.getItem(riskJobStorage)||"null");
      if(!item||typeof item.id!=="string"||!/^[0-9a-f-]{36}$/.test(item.id)||
         typeof item.repo!=="string"||!item.repo.includes("/")||typeof item.ref!=="string")return null;
      return item;
    }catch(_){return null;}
  }
  let riskJob=restoreRiskJob();
  function rememberRiskJob(value) {
    riskJob=value;
    try {
      if(value)sessionStorage.setItem(riskJobStorage,JSON.stringify(value));
      else sessionStorage.removeItem(riskJobStorage);
    }catch(_){}
  }
  let sourceConnection=null;
  let sourceReport=null;
  let verification=null;
  let githubAccount=null;
  let discoveredRepos=null;
  let pickerLoading=false;
  let pickerError="";
  let mutatingRepository="";
  let repositoryPage=0;
  let repoContext="";
  let branchCollection=null;
  let pullCollection=null;
  let resolvedPull=null;
  let reviewResult=null;
  let reviewVerification=null;
  let reviewHistory=null;
  const reviewJobStorage="forgedan-github-review-job";
  function restoreReviewJob() {
    try {
      const value=sessionStorage.getItem(reviewJobStorage);
      return typeof value==="string"&&/^[0-9a-f-]{36}$/.test(value)?value:null;
    }catch(_){return null;}
  }
  let reviewJobId=restoreReviewJob();
  let reviewJobState=null;
  let reviewRunning=false;
  let fileChangePage=0;
  let artifactCollection=null;
  let importedArtifact=null;
  let artifactVerification=null;
  let artifactRepo=null;
  let artifactRunId=null;
  let selectedArtifact=null;
  let eventInbox=null;
  let inventoryPage=0;
  let findingsPage=0;
  const inventoryPageSize=40;
  const findingsPageSize=25;
  const repositoryPageSize=15;
  const fileChangePageSize=20;
  function rememberReviewJob(value) {
    reviewJobId=value;
    try{if(value)sessionStorage.setItem(reviewJobStorage,value);else sessionStorage.removeItem(reviewJobStorage);}catch(_){}
  }
  const maxReportBytes=4*1024*1024;
  const statusNames={observed:"sourceObserved",not_present:"sourceNotPresent",excluded:"sourceExcluded",known:"sourceObserved",matched:"sourceMatched",mismatch:"sourceMismatch",completed:"ssCompleted",success:"ssSuccess",failure:"ssFailure",queued:"ssPending",pending:"ssPending",in_progress:"ssInProgress",cancelled:"ssCancelled",skipped:"ssSkipped"};
  function statusBadge(value) {
    const status=typeof value==="string"?value:"unknown";
    const style={observed:"pass",known:"neutral",matched:"pass",mismatch:"fail",not_present:"neutral",excluded:"neutral",unknown:"unknown",pass:"pass",fail:"fail",success:"pass",failure:"fail",cancelled:"unknown",skipped:"unknown",neutral:"neutral"}[status]||"neutral";
    return node("span",tr(statusNames[status]||status),"tag "+style);
  }
  function boolBadge(value) {
    return statusBadge(value===true?"pass":value===false?"fail":"unknown");
  }
  function completeness(value) {
    return node("span",tr(value===true?"sourceComplete":value===false?"sourceIncomplete":"unknown"),"tag "+(value===true?"pass":"unknown"));
  }
  function safeGithubLink(raw,label) {
    const text=label||tr("githubOpen");
    if(typeof raw!=="string")return node("span","—");
    try {
      const url=new URL(raw);
      if(url.protocol!=="https:"||url.hostname!=="github.com"||url.port||url.username||url.password)return node("span","—");
      const anchor=node("a",text,"text-link run-link");
      anchor.href=url.href;anchor.target="_blank";anchor.rel="noopener noreferrer";
      return anchor;
    }catch(_){return node("span","—");}
  }
  function propertyList(entries,compact=false) {
    const list=node("dl",null,compact?"evidence-facts":"connection-properties");
    for(const [label,value] of entries) {
      const cell=node("div",null,compact?"evidence-fact":"connection-property");
      const dd=node("dd"); if(value instanceof Node)dd.append(value);
      else dd.textContent=value===null||value===undefined||value===""?"—":String(value);
      cell.append(node("dt",label),dd);list.append(cell);
    }
    return list;
  }
  function fillConnectionProperties(host,entries) {
    host.replaceChildren(...entries.map(([label,value])=>{
      const dl=node("dl",null,"connection-property"),dd=node("dd");
      if(value instanceof Node)dd.append(value);
      else dd.textContent=value===null||value===undefined||value===""?"—":String(value);
      dl.append(node("dt",label),dd);return dl;
    }));
  }
  function connectionBadge(el,connection) {
    const configured=connection?.configured===true,available=connection?.available===true;
    el.className="tag "+(configured&&available?"pass":"unknown");
    el.textContent=tr(!connection?"unknown":!configured?"sourceNotConfigured":available?"sourceAvailable":"sourceUnavailable");
  }
  function headingRow(container,labels) {
    const row=node("tr"); labels.forEach(label=>row.append(node("th",label)));
    container.replaceChildren(row);
  }
  function tableRow(values) {
    const row=node("tr");
    for(const value of values) {
      const cell=node("td");
      if(value instanceof Node)cell.append(value);
      else cell.textContent=value===null||value===undefined||value===""?"—":String(value);
      row.append(cell);
    }
    return row;
  }
  function emptyPanel(host) {
    const div=node("div",null,"empty-state");
    div.append(node("span","⌁","empty-symbol"),node("p",tr("sourceWaiting")));
    host.replaceChildren(div);
  }
  function limitations(host,values,collapse=false) {
    if(!array(values).length)return;
    const div=node("div",null,"notice subtle"),list=node("ul");
    div.append(node("strong",tr("limitations")));
    for(const value of values)list.append(node("li",localMessage(value)));
    div.append(list);
    if(collapse) {
      const detail=node("details",null,"result-detail");
      detail.append(node("summary",tr("limitations")+" ("+formatNumber(values.length)+")"),div);
      host.append(detail);
    }else host.append(div);
  }
  function renderGithubConnection() {
    connectionBadge($("github-status"),githubConnection);
    if(githubConnection?.configured&&githubConnection.available)$("github-status").textContent=tr("githubCliAvailable");
    $("github-scope").textContent=localMessage(githubConnection?.scope||"");
    fillConnectionProperties($("github-connection-data"),[
      [tr("githubConnector"),githubConnection?.mode],
      [tr("githubRepository"),githubConnection?.repository],
      [tr("githubAllowlist"),array(githubConnection?.repositories).join(", ")],
    ]);
    renderRepoSelector();
    updateGithubControls();
  }
  async function refreshGithub() {
    githubConnection=await api("/github/status");
    if(riskJob&&registeredRepo(riskJob.repo)) {
      $("github-repository").value=riskJob.repo;
      $("github-ref").value=riskJob.ref;
    } else {
      if(riskJob&&!riskRunning)rememberRiskJob(null);
      if(!$("github-repository").value||!registeredRepo())$("github-repository").value=githubConnection.repository||registeredNames()[0]||"";
    }
    if(!$("source-linked-repository").value&&githubConnection.repository)$("source-linked-repository").value=githubConnection.repository;
    if(!repoContext)repoContext=$("github-repository").value.trim();
    if(riskReport&&riskReport.repo.toLowerCase()!==repoValue().toLowerCase()){riskReport=null;riskState="";renderRiskReview();}
    renderGithubConnection();renderSourceConnection();renderDiscovery();
  }
  function registeredNames() {
    const names=array(githubConnection?.repositories).map(item=>typeof item==="string"?item:item?.full_name).filter(Boolean);
    if(githubConnection?.repository&&!names.includes(githubConnection.repository))names.unshift(githubConnection.repository);
    return names;
  }
  function repoValue() { return $("github-repository").value.trim(); }
  function registeredRepo(name=repoValue()) {
    return registeredNames().some(value=>value.toLowerCase()===name.toLowerCase());
  }
  function selectedRepoMetadata() {
    return array(discoveredRepos?.repositories).find(item=>item.full_name?.toLowerCase()===repoValue().toLowerCase());
  }
  function sourcePreparationPermitted() {
    return registeredRepo()&&selectedRepoMetadata()?.source_sync_allowed!==false;
  }
  function renderRepoSelector() {
    const select=$("github-registered-repo"),chosen=repoValue();
    const blank=node("option","—");blank.value="";
    select.replaceChildren(blank,...registeredNames().map(name=>{
      const option=node("option",name);option.value=name;return option;
    }));
    const match=registeredNames().find(name=>name.toLowerCase()===chosen.toLowerCase());
    select.value=match||"";
    $("github-selected-name").textContent=match||"—";
    $("github-selection-help").textContent=tr(match?"operatorGithubNext":"githubRepoRequired");
  }
  function clearRepoContext() {
    branchCollection=null;pullCollection=null;resolvedPull=null;githubSnapshot=null;
    if(!riskRunning&&!riskJob){riskReport=null;riskFailed=false;riskState="";}
    renderRiskReview();
    artifactCollection=null;importedArtifact=null;artifactVerification=null;artifactRepo=null;artifactRunId=null;
    selectedArtifact=null;eventInbox=null;renderWebhookEvents();
    if(!reviewRunning&&!reviewJobId) {
      reviewResult=null;reviewVerification=null;
    }
    $("github-ref").value="";
    $("github-allow-source").checked=false;
    renderBranches();renderPulls();renderGithubResult();renderReview();renderArtifacts();renderArtifactImport();
  }
  function chooseRepository(value) {
    const next=value.trim();
    if((riskRunning||riskJob)&&next.toLowerCase()!==repoContext.toLowerCase())return;
    if(next.toLowerCase()!==repoContext.toLowerCase()) {
      repoContext=next;
      $("github-repository").value=next;
      clearRepoContext();
    } else $("github-repository").value=next;
    renderRepoSelector();updateGithubControls();
  }
  function updateGithubControls() {
    const allowed=registeredRepo()&&githubConnection?.available===true;
    for(const id of ["github-inspect","github-load-branches","github-load-pulls"])$(id).disabled=!allowed;
    const pending=riskRunning||Boolean(riskJob);
    $("github-risk-run").disabled=!allowed||!sourcePreparationPermitted()||pending;
    $("github-risk-permission").hidden=!registeredRepo()||sourcePreparationPermitted();
    $("github-registered-repo").disabled=pending;
    $("github-ref").disabled=pending;
    $("github-discover").disabled=pending;
    $("github-import-home").disabled=pending;
    $("github-load-branches").disabled=!allowed||pending;
    $("github-load-pulls").disabled=!allowed||pending;
    $("github-base-branch").disabled=pending;
    $("github-head-branch").disabled=pending;
    $("github-pull-select").disabled=pending;
    $("github-pull-state").disabled=pending;
    $("github-risk-resume").disabled=riskRunning;
    $("github-risk-resume-row").hidden=!riskJob||riskRunning;
    $("github-load-pull").disabled=!allowed||pending||!$("github-pull-select").value;
    $("github-artifacts-load").disabled=!allowed||!$("github-run-select").value;
    renderReviewSelection();
  }
  function ensureRegistered() {
    if(!registeredRepo())throw new Error(tr("githubRepoRequired"));
    return repoValue();
  }
  function collectionScope(collection,count) {
    if(!collection)return "";
    const total=typeof collection.total_count==="number"?formatNumber(count)+" / "+formatNumber(collection.total_count):formatNumber(count);
    return [total,tr(collection.complete===true?"sourceComplete":"sourceIncomplete"),localMessage(collection.reason||"")].filter(Boolean).join(" · ");
  }
  function permissionsCell(item) {
    const wrap=node("div",null,"github-permissions");
    const permissions=item?.permissions||{};
    for(const name of ["admin","maintain","push","pull","triage"])if(permissions[name]===true)wrap.append(node("span",name,"tag neutral"));
    if(!wrap.childNodes.length)wrap.append(node("span","—"));
    return wrap;
  }
  function renderDiscovery() {
    const panel=$("github-discovery-panel");
    const working=pickerLoading||Boolean(mutatingRepository);
    panel.setAttribute("aria-busy",String(working));
    $("github-picker-loading").hidden=!working;
    $("github-picker-loading").textContent=tr(mutatingRepository?"busy":"operatorGithubLoading");
    $("github-picker-error").hidden=!pickerError;
    $("github-picker-error").textContent=pickerError;
    $("github-picker-refresh").disabled=working;
    $("github-picker-close").disabled=Boolean(mutatingRepository);
    const content=$("github-picker-content");
    content.hidden=!githubAccount&&!discoveredRepos;
    if(content.hidden)return;

    const identity=githubAccount,account=identity?.account;
    const authenticated=identity?.status==="known";
    const badge=$("github-account-status");
    badge.className="tag "+(authenticated?"pass":"unknown");
    badge.textContent=tr(authenticated?"sourceAvailable":"unknown");
    $("github-account-data").replaceChildren(
      node("span",tr("githubAccount"),"help"),
      account?safeGithubLink(account.html_url,account.login):node("strong",identity?.mode||"—")
    );
    $("github-picker-login").hidden=authenticated;

    const allRepos=array(discoveredRepos?.repositories);
    const query=$("github-repo-filter").value.trim().toLowerCase();
    const repos=allRepos.filter(item=>!query||item.full_name?.toLowerCase().includes(query));
    $("github-discovery-scope").textContent=collectionScope(discoveredRepos,allRepos.length)+(query?" · "+formatNumber(repos.length):"");
    const state=$("github-discovery-state");
    state.className="tag "+(discoveredRepos?.complete===true?"pass":"unknown");
    state.textContent=tr(discoveredRepos?.complete===true?"sourceComplete":"sourceIncomplete");
    const count=Math.max(1,Math.ceil(repos.length/repositoryPageSize));
    repositoryPage=Math.max(0,Math.min(count-1,repositoryPage));
    const selected=repos.slice(repositoryPage*repositoryPageSize,(repositoryPage+1)*repositoryPageSize);
    $("github-repositories-body").replaceChildren(...selected.map(item=>{
      const row=node("article",null,"github-picker-repository");
      const info=node("div",null,"github-picker-repo-info");
      const name=safeGithubLink(item.html_url,item.full_name);
      const badges=node("div",null,"github-picker-badges");
      const registered=item.registered===true||registeredRepo(item.full_name||"");
      const visibility=typeof item.private==="boolean"?tr(item.private?"githubPrivate":"githubPublic"):item.visibility;
      if(visibility)badges.append(node("span",visibility,"tag neutral"));
      if(registered)badges.append(node("span",tr("githubRegistered"),"tag pass"));
      const details=node("details",null,"github-picker-permissions");
      details.append(node("summary",tr("githubPermissions")),permissionsCell(item));
      if(registered&&typeof item.source_sync_allowed==="boolean") {
        details.append(node("span",tr(item.source_sync_allowed?"githubSourceAllowed":"githubSourceBlocked"),"tag "+(item.source_sync_allowed?"pass":"unknown")));
      }
      info.append(name,badges,details);
      const actions=node("div",null,"github-picker-repo-actions");
      const analyze=button(tr(registered?"repoRiskAnalyzeSelected":"repoRiskImport"),()=>registered?selectAndAnalyze(item.full_name):registerDiscovered(item,true),"button primary small");
      analyze.disabled=working||!authenticated||riskRunning||Boolean(riskJob)||(registered&&item.source_sync_allowed===false);
      if(mutatingRepository===item.full_name.toLowerCase())analyze.dataset.busy="true";
      const select=button(tr(registered?"githubSelect":"repoRiskImportOnly"),()=>registered?selectFromPicker(item.full_name):registerDiscovered(item,false),"button secondary small");
      select.disabled=working||!authenticated||riskRunning||Boolean(riskJob);
      actions.append(analyze,select);
      if(registered&&item.full_name.toLowerCase()!==String(githubConnection?.repository||"").toLowerCase()) {
        const disconnect=button(tr("githubDisconnect"),()=>disconnectDiscovered(item),"button quiet small");
        disconnect.disabled=working;
        actions.append(disconnect);
      }
      row.append(info,actions);
      return row;
    }));
    $("github-repositories-page").textContent=formatNumber(repositoryPage+1)+" / "+formatNumber(count);
    $("github-repositories-prev").disabled=working||repositoryPage===0;
    $("github-repositories-next").disabled=working||repositoryPage>=count-1;
    $("github-repositories-empty").hidden=repos.length>0;
    $("github-repo-filter").disabled=working;
  }
  async function discoverGithub() {
    const results=await Promise.all([api("/github/account"),api("/github/repositories")]);
    githubAccount=results[0];discoveredRepos=results[1];repositoryPage=0;
    renderDiscovery();updateGithubControls();
  }
  async function openRepositoryPicker() {
    if(!$("github-discovery-panel").open)$("github-discovery-panel").showModal();
    if(pickerLoading||mutatingRepository)return;
    pickerError="";pickerLoading=true;githubAccount=null;discoveredRepos=null;
    $("github-repo-filter").value="";
    renderDiscovery();
    try {
      await discoverGithub();
    } catch(error) {
      pickerError=localMessage(error.message);
    } finally {
      pickerLoading=false;
      renderDiscovery();
      if($("github-discovery-panel").open&&githubAccount)$("github-repo-filter").focus();
    }
  }
  function selectFromPicker(name) {
    chooseRepository(name);
    $("github-discovery-panel").close();
    $("github-registered-repo").focus();
  }
  function startRiskFromSelection() {
    if(currentView!=="github")navTo("github");
    if(!sourcePreparationPermitted()) {
      renderRiskReview();
      toast(tr("repoRiskBlocked"));
      return;
    }
    busy("github-risk-run",runRiskReview).finally(updateGithubControls);
  }
  function selectAndAnalyze(name) {
    selectFromPicker(name);
    $("github-ref").value="";
    startRiskFromSelection();
  }
  async function registerDiscovered(item,analyze=false) {
    if(mutatingRepository||pickerLoading)return;
    const finish=beginOperation();
    mutatingRepository=item.full_name.toLowerCase();pickerError="";
    renderDiscovery();
    try {
      const registration=await api("/github/repositories","POST",{repo:item.full_name});
      item.registered=registration.registered===true;
      item.source_sync_allowed=registration.source_sync_allowed;
      await refreshGithub();
      selectFromPicker(item.full_name);
      if(analyze)startRiskFromSelection();
      else toast(tr("githubRegisterSuccess"));
    } catch(error) {
      pickerError=localMessage(error.message);
    } finally {
      finish();mutatingRepository="";renderDiscovery();
    }
  }
  async function disconnectDiscovered(item) {
    if(mutatingRepository||pickerLoading||!window.confirm(tr("githubDisconnectConfirm")))return;
    const finish=beginOperation();
    mutatingRepository=item.full_name.toLowerCase();pickerError="";
    renderDiscovery();
    try {
      const slug=item.full_name.split("/").map(encodeURIComponent).join("/");
      await api("/github/repositories/"+slug,"DELETE");
      await refreshGithub();await discoverGithub();
      if(repoValue().toLowerCase()===item.full_name.toLowerCase()&&!registeredRepo())chooseRepository(registeredNames()[0]||"");
    } catch(error) {
      pickerError=localMessage(error.message);
    } finally {
      finish();mutatingRepository="";renderDiscovery();
    }
  }
  function populateSelect(id,items,value,label) {
    const select=$(id),current=select.value;
    const blank=node("option","—");blank.value="";
    select.replaceChildren(blank,...items.map(item=>{
      const option=node("option",label(item));option.value=String(value(item));return option;
    }));
    if(items.some(item=>String(value(item))===current))select.value=current;
  }
  function renderBranches() {
    const items=array(branchCollection?.branches);
    $("github-branch-panel").hidden=!branchCollection;
    for(const id of ["github-base-branch","github-head-branch"])populateSelect(id,items,item=>item.name,item=>item.name+" · "+String(item.sha||"").slice(0,12));
    $("github-branches-scope").textContent=collectionScope(branchCollection,items.length);
  }
  async function loadBranches() {
    const repo=ensureRegistered();
    const result=await api("/github/branches?repo="+encodeURIComponent(repo));
    if(repo!==repoValue())return;
    branchCollection=result;renderBranches();
    const defaultBranch=selectedRepoMetadata()?.default_branch||githubSnapshot?.repository?.default_branch;
    if(defaultBranch&&array(result.branches).some(item=>item.name===defaultBranch)&&!$("github-base-branch").value)$("github-base-branch").value=defaultBranch;
    updateGithubControls();
  }
  function renderPulls() {
    const items=array(pullCollection?.pull_requests);
    $("github-pull-panel").hidden=!pullCollection;
    populateSelect("github-pull-select",items,item=>item.number,item=>"#"+item.number+" · "+(item.title||item.head?.ref||""));
    $("github-pulls-scope").textContent=collectionScope(pullCollection,items.length);
    const host=$("github-pull-details");host.replaceChildren();
    if(resolvedPull) {
      const pull=resolvedPull;
      host.append(propertyList([
        [tr("githubPullRequest"),safeGithubLink(pull.html_url,"#"+pull.number)],
        [tr("state"),pull.state+(pull.draft?" · "+tr("githubDraft"):"")],
        [tr("githubBase"),node("code",(pull.base?.repository?.full_name||"")+" · "+(pull.base?.sha||"—"),"hash-text")],
        [tr("githubHead"),node("code",(pull.head?.repository?.full_name||"")+" · "+(pull.head?.sha||"—"),"hash-text")],
        [tr("githubFork"),typeof pull.fork==="boolean"?node("span",tr(pull.fork?"githubFork":"githubSameRepo"),"tag neutral"):statusBadge("unknown")],
        [tr("date"),formatDate(pull.updated_at)]
      ],true));
    }
  }
  async function loadPullRequests() {
    const repo=ensureRegistered();
    const result=await api("/github/pulls?repo="+encodeURIComponent(repo)+"&state="+encodeURIComponent($("github-pull-state").value));
    if(repo!==repoValue())return;
    pullCollection=result;resolvedPull=null;renderPulls();updateGithubControls();
  }
  async function resolvePull() {
    const repo=ensureRegistered(),number=$("github-pull-select").value;
    if(!number)throw new Error(tr("githubSelectRefs"));
    const result=await api("/github/pull?repo="+encodeURIComponent(repo)+"&number="+encodeURIComponent(number));
    if(repo!==repoValue()||number!==$("github-pull-select").value)return;
    resolvedPull=result.pull_request||null;
    if(!resolvedPull)throw new Error(localMessage(result.reason||tr("githubSelectRefs")));
    $("github-base-branch").value="";$("github-head-branch").value="";
    if(resolvedPull.head?.sha){$("github-ref").value=resolvedPull.head.sha;invalidateRiskReport();}
    renderPulls();updateGithubControls();
  }
  function selectBranches() {
    resolvedPull=null;$("github-pull-select").value="";
    const head=array(branchCollection?.branches).find(item=>item.name===$("github-head-branch").value);
    if(head?.sha){$("github-ref").value=head.sha;invalidateRiskReport();}
    renderPulls();updateGithubControls();
  }
  function renderRuns(kind,collection) {
    const prefix="github-"+kind;
    const panel=$(kind==="actions"?"github-ci-panel":"github-check-panel");
    panel.hidden=false;
    const state=$(prefix+"-state");
    state.className="tag "+(collection?.complete===true?"pass":"unknown");
    state.textContent=tr(collection?.complete===true?"sourceComplete":"sourceIncomplete");
    const total=collection?.total_count;
    const rows=array(collection?.runs);
    $(prefix+"-scope").textContent=[typeof total==="number"?formatNumber(rows.length)+" / "+formatNumber(total):formatNumber(rows.length),localMessage(collection?.reason||"")].filter(Boolean).join(" · ");
    headingRow($(prefix+"-head"),[tr("githubRun"),"SHA",tr("state"),tr("githubConclusion"),tr("date"),""]);
    $(prefix+"-body").replaceChildren(...rows.map(run=>tableRow([
      run.name,node("code",run.head_sha||"—","hash-text"),statusBadge(run.status),statusBadge(run.conclusion),formatDate(run.updated_at||run.completed_at||run.created_at||run.started_at),
      safeGithubLink(run.html_url)
    ])));
    $(prefix+"-empty").hidden=rows.length>0;
  }
  function renderGithubResult() {
    const host=$("github-result");
    if(!githubSnapshot) {
      emptyPanel(host);$("github-ci-panel").hidden=true;$("github-check-panel").hidden=true;
      $("github-export").hidden=true;renderRunPicker();return;
    }
    const snapshot=githubSnapshot,repo=snapshot.repository,commit=snapshot.commit;
    const title=node("div",null,"result-title");
    title.append(statusBadge(snapshot.verdict),node("h3",repo?.full_name||snapshot.requested_repo||tr("githubEvidence")));
    host.replaceChildren(title);
    const explanation=snapshot.verdict==="fail"?"operatorGithubFail":snapshot.verdict==="pass"?"operatorGithubPass":"operatorGithubUnknown";
    host.append(node("p",tr(explanation),"notice "+(snapshot.verdict==="pass"?"subtle":"warn")));
    const negativeConclusions=new Set(["failure","cancelled","timed_out","action_required","startup_failure","stale"]);
    const issues=node("section",null,"github-operator-issues");
    for(const [key,collection] of [["githubActions",snapshot.actions],["githubChecks",snapshot.checks]]) {
      const negatives=array(collection?.runs).filter(run=>run.status==="completed"&&negativeConclusions.has(run.conclusion));
      if(!negatives.length)continue;
      const section=node("div",null,"github-operator-issue-group");
      section.append(node("h4",tr(key)+" ("+formatNumber(negatives.length)+")"));
      for(const run of negatives.slice(0,4)) {
        const row=node("div",null,"github-operator-issue");
        row.append(safeGithubLink(run.html_url,run.name),statusBadge(run.conclusion));
        section.append(row);
      }
      issues.append(section);
    }
    if(issues.childNodes.length) {
      issues.prepend(node("h3",tr("operatorGithubIssues")));
      host.append(issues);
    }
    if(snapshot.reason)host.append(node("p",localMessage(snapshot.reason),"help"));
    host.append(propertyList([
      [tr("githubRepository"),repo?.full_name?safeGithubLink(repo.html_url,repo.full_name):null],
      [tr("githubDefaultBranch"),repo?.default_branch],
      [tr("githubVisibility"),typeof repo?.private==="boolean"?tr(repo.private?"githubPrivate":"githubPublic"):null],
      [tr("githubRef"),snapshot.resolved_ref||snapshot.requested_ref],
      ["SHA",commit?.sha?safeGithubLink(commit.html_url,commit.sha):null],
      [tr("observedAt"),formatDate(commit?.observed_at||snapshot.observed_at)],
    ],true));
    if(snapshot.scope)host.append(node("p",localMessage(snapshot.scope),"help"));
    limitations(host,snapshot.limitations);
    host.append(detailsBlock(tr("rawResult"),snapshot));
    renderRuns("actions",snapshot.actions);
    renderRuns("checks",snapshot.checks);
    $("github-export").hidden=!array(snapshot.observations).length;
    renderRunPicker();
  }
  async function inspectGithub() {
    const repo=ensureRegistered(),ref=$("github-ref").value.trim();
    const result=await api("/github/inspect","POST",ref?{repo,ref}:{repo});
    if(repo!==repoValue())return;
    githubSnapshot=result;artifactCollection=null;importedArtifact=null;artifactVerification=null;artifactRunId=null;selectedArtifact=null;
    $("github-allow-source").checked=false;
    renderGithubResult();renderArtifacts();renderArtifactImport();
  }
  const riskStatusKeys={needs_review:"repoRiskNeedsReview",unknown:"repoRiskUnknown",observed:"repoRiskObserved"};
  const riskPriorityKeys={high:"repoRiskHigh",medium:"repoRiskMedium",low:"repoRiskLow"};
  const riskAreaKeys={data:"repoRiskAreaData",task:"repoRiskAreaTask",authorization:"repoRiskAreaAuth",workflow:"repoRiskAreaWorkflow"};
  function riskStatusKey(value) { return riskStatusKeys[value]||riskStatusKeys.unknown; }
  function riskTitle(check) {
    const key="repoRiskCheck_"+check.id;
    return tr(key)===key?check.title||tr("unknown"):tr(key);
  }
  function riskSuggestion(check) {
    const key="repoRiskAdvice_"+check.id;
    return tr(key)===key?localMessage(check.recommendation||""):tr(key);
  }
  function riskExplanation(check) {
    return tr(check.status==="observed"?"repoRiskObservedHelp":check.status==="needs_review"?"repoRiskNeedsReviewHelp":"repoRiskUnknownHelp");
  }
  function riskStatusTag(status) {
    const style=status==="observed"?"pass":"unknown";
    return node("span",tr(riskStatusKey(status)),"tag "+style);
  }
  function riskEvidenceLink(report,evidence) {
    const path=typeof evidence.path==="string"?evidence.path:"";
    const line=Number.isSafeInteger(evidence.line)&&evidence.line>0?evidence.line:null;
    const label=path+(line?":"+formatNumber(line):"");
    const repo=typeof report.repo==="string"?report.repo.split("/"):[];
    if(repo.length!==2||repo.some(part=>!part||part==="."||part==="..")||
       !/^[a-f0-9]{40}$/.test(report.commit_sha||"")||
       !path||path.split("/").some(part=>!part||part==="."||part===".."))return node("span",label||"—","source-file-path");
    const url="https://github.com/"+repo.map(encodeURIComponent).join("/")+"/blob/"+report.commit_sha+"/"+path.split("/").map(encodeURIComponent).join("/")+(line?"#L"+line:"");
    return safeGithubLink(url,label);
  }
  function riskCheckCard(report,check) {
    const card=node("article",null,"repo-risk-check");
    card.dataset.status=check.status;
    const title=node("div",null,"repo-risk-check-head");
    title.append(node("h3",riskTitle(check)),riskStatusTag(check.status));
    card.append(title);
    const labels=node("div",null,"repo-risk-labels");
    labels.append(node("span",tr(riskAreaKeys[check.area]||"unknown")));
    if(check.status!=="observed")labels.append(node("span",tr("repoRiskPriority")+" · "+tr(riskPriorityKeys[check.priority]||"unknown")));
    card.append(labels,node("p",riskExplanation(check),"repo-risk-explanation"));
    if(riskSuggestion(check)) {
      const action=node("div",null,"repo-risk-suggestion");
      action.append(node("strong",tr("repoRiskWhatToDo")),node("p",riskSuggestion(check)));
      card.append(action);
    }
    const evidence=array(check.evidence);
    if(evidence.length) {
      const locations=node("div",null,"repo-risk-locations");
      locations.append(node("strong",tr("repoRiskEvidence")));
      const list=node("ul");
      for(const item of evidence.slice(0,5)) {
        const row=node("li");row.append(riskEvidenceLink(report,item));list.append(row);
      }
      locations.append(list);
      if(check.status!=="observed")locations.append(node("p",tr("repoRiskReviewLocations"),"help"));
      if(Number.isSafeInteger(check.evidence_count)&&check.evidence_count>5)locations.append(node("p",tr("repoRiskEvidenceCount")+" "+formatNumber(check.evidence_count),"help"));
      card.append(locations);
    } else if(check.status!=="observed")card.append(node("p",tr("repoRiskNoEvidence"),"help"));
    const detail=node("details",null,"result-detail");
    detail.append(node("summary",tr("repoRiskTechnical")));
    const context=node("div",null,"repo-risk-technical");
    if(check.explanation)context.append(node("p",localMessage(check.explanation)));
    if(check.recommendation)context.append(node("p",localMessage(check.recommendation)));
    if(evidence.length) {
      const list=node("ul");
      for(const item of evidence) {
        const row=node("li");row.append(riskEvidenceLink(report,item));
        if(item.observation||item.context)row.append(node("p",localMessage(item.observation||item.context)));
        list.append(row);
      }
      context.append(list);
    }
    detail.append(context);
    card.append(detail);
    return card;
  }
  function orderedRiskChecks(report) {
    const statuses={needs_review:0,unknown:1,observed:2},priority={high:0,medium:1,low:2};
    return [...array(report.checks)].sort((a,b)=>(statuses[a.status]??3)-(statuses[b.status]??3)||
      (priority[a.priority]??3)-(priority[b.priority]??3));
  }
  function renderRiskReview() {
    const host=$("github-risk-result"),badge=$("github-risk-state");
    $("github-risk-copy").disabled=!riskReport;
    if(riskRunning||riskJob) {
      badge.className="tag unknown";
      badge.textContent=tr(riskState==="running"?"repoRiskRunning":riskRunning?"repoRiskQueued":"repoRiskWaiting");
      const pending=node("div",null,"repo-risk-pending empty-state");
      pending.append(node("span","⌁","repo-risk-pulse"),node("strong",badge.textContent),node("p",tr("repoRiskWaitHelp")));
      host.replaceChildren(pending);
      return;
    }
    if(!riskReport) {
      badge.className=riskFailed?"tag fail":"tag neutral";
      badge.textContent=riskFailed?tr("repoRiskError"):"—";
      emptyResult(host,riskFailed?"repoRiskError":"repoRiskIdle",riskFailed?"repoRiskErrorHelp":"repoRiskIdleHelp","⌁");
      return;
    }
    const report=riskReport,coverage=report.coverage||{},summary=report.summary||{};
    badge.className="tag "+(report.status==="observed"&&coverage.complete?"neutral":"unknown");
    badge.textContent=tr(report.status==="observed"&&coverage.complete?"repoRiskReportReady":"repoRiskReportPartial");
    host.replaceChildren();
    const intro=node("div",null,"repo-risk-result-intro");
    intro.append(node("strong",report.repo||"—"),node("p",tr("repoRiskReviewBoundary"),"help"));
    const countWrap=node("div",null,"repo-risk-counts");
    for(const key of ["needs_review","unknown","observed"]) {
      const count=node("div",null,"repo-risk-count");
      count.dataset.status=key;
      count.append(node("strong",Number.isSafeInteger(summary[key])?summary[key]:"—"),node("span",tr(riskStatusKey(key))));
      countWrap.append(count);
    }
    intro.append(countWrap);
    host.append(intro);
    const scope=node("div",null,"repo-risk-scope");
    scope.append(node("strong",tr("repoRiskScopeTitle")));
    scope.append(propertyList([
      [tr("githubRef"),report.ref],
      [tr("repoRiskCommit"),report.commit_sha?node("code",report.commit_sha,"hash-text"):"—"],
      [tr("repoRiskFilesInspected"),coverage.inspected_files],
      [tr("repoRiskFilesUnknown"),coverage.unknown_files],
      [tr("repoRiskFilesExcluded"),coverage.excluded_files],
    ],true));
    if(!coverage.complete||report.status==="unknown")scope.append(node("p",tr("repoRiskCoverageUnknown"),"notice warn"));
    if(report.reason) {
      const reason=String(report.reason);
      const key=reason==="source_audit_incomplete"?"repoRiskCoverageUnknown":
        /(?:metadata|cli_unavailable|commit_changed|malformed_response|time_limit)/.test(reason)?"repoRiskReasonMetadata":
        /(?:exact_commit|fetch_)/.test(reason)?"repoRiskReasonFetch":
        /(?:cache_|git_|source_audit)/.test(reason)?"repoRiskReasonLocal":"repoRiskCoverageUnknown";
      scope.append(node("p",tr(key),"help"),detailsBlock(tr("repoRiskTechnical"),report.reason));
    }
    host.append(scope);
    const checks=orderedRiskChecks(report);
    const focus=checks.filter(check=>check.status!=="observed");
    if(focus.length) {
      host.append(node("h3",tr("repoRiskNext")),node("div",null,"repo-risk-check-list"));
      host.lastElementChild.append(...focus.map(check=>riskCheckCard(report,check)));
    }else host.append(node("p",tr("repoRiskNoReview"),"notice subtle"));
    const observed=checks.filter(check=>check.status==="observed");
    if(observed.length) {
      const detail=node("details",null,"result-detail repo-risk-observed");
      const list=node("div",null,"repo-risk-check-list");
      detail.append(node("summary",tr("repoRiskObserved")+" · "+formatNumber(observed.length)),list);
      list.append(...observed.map(check=>riskCheckCard(report,check)));
      host.append(detail);
    }
    const next=node("div",null,"repo-risk-next-action");
    const link=node("a",tr("operatorProtection"),"button primary");link.href="#integration";
    next.append(node("div",tr("repoRiskConnectNext")),link);
    host.append(next);
    limitations(host,report.limitations,true);
    const technical=detailsBlock(tr("rawResult"),report);
    host.append(technical,button(tr("sourceExport"),()=>downloadJson(report,"forgedan-ai-safety-review"),"button secondary small"));
  }
  function copyRiskReview() {
    if(!riskReport)return;
    const report=riskReport,scope=report.coverage||{},counts=report.summary||{};
    const lines=[tr("repoRiskTitle")+" · "+report.repo,report.ref||"—",tr("repoRiskCommit")+" "+(report.commit_sha||"—"),
      tr("repoRiskReviewBoundary"),
      [tr("repoRiskNeedsReview")+" "+formatNumber(counts.needs_review??"—"),tr("repoRiskUnknown")+" "+formatNumber(counts.unknown??"—"),tr("repoRiskObserved")+" "+formatNumber(counts.observed??"—")].join(" · "),
      [tr("repoRiskFilesInspected")+" "+formatNumber(scope.inspected_files??"—"),tr("repoRiskFilesUnknown")+" "+formatNumber(scope.unknown_files??"—"),tr("repoRiskFilesExcluded")+" "+formatNumber(scope.excluded_files??"—")].join(" · ")];
    if(!scope.complete||report.status==="unknown")lines.push(tr("repoRiskCoverageUnknown"));
    for(const check of orderedRiskChecks(report)) {
      lines.push("",riskTitle(check)+" · "+tr(riskStatusKey(check.status)),riskExplanation(check),
        tr("repoRiskWhatToDo")+" "+riskSuggestion(check));
      if(array(check.evidence).length)lines.push(tr("repoRiskEvidence")+" "+check.evidence.map(item=>item.path+(item.line?":"+item.line:"")).join("; "));
    }
    copy(lines.join("\n"));
  }
  function acceptRiskReport(result,repo) {
    const valid=result?.kind==="github_ai_safety_review"&&result.schema_version===1&&
      typeof result.repo==="string"&&result.repo.toLowerCase()===repo.toLowerCase()&&
      ["observed","unknown"].includes(result.status)&&
      (result.commit_sha===null||/^[0-9a-f]{40}$/.test(result.commit_sha||""))&&
      (result.status!=="observed"||Boolean(result.commit_sha))&&
      result.coverage&&typeof result.coverage.complete==="boolean"&&
      ["inspected_files","unknown_files","excluded_files"].every(key=>Number.isSafeInteger(result.coverage[key])&&result.coverage[key]>=0)&&
      result.summary&&Array.isArray(result.checks)&&
      result.checks.every(check=>check&&typeof check.id==="string"&&Object.hasOwn(riskStatusKeys,check.status)&&Array.isArray(check.evidence))&&
      Object.keys(riskStatusKeys).every(key=>result.summary[key]===result.checks.filter(check=>check.status===key).length);
    if(!valid){rememberRiskJob(null);throw new Error(tr("repoRiskError"));}
    riskReport=result;rememberRiskJob(null);riskState="completed";riskFailed=false;
    renderRiskReview();
  }
  async function pollRiskReview(item) {
    const deadline=Date.now()+180000;
    while(Date.now()<deadline) {
      const job=await api("/github/jobs/"+encodeURIComponent(item.id));
      riskState=job.status;
      if(job.status==="completed") {acceptRiskReport(job.result,item.repo);return;}
      if(job.status==="failed") {
        rememberRiskJob(null);riskFailed=true;
        throw new Error(localMessage(job.error||tr("repoRiskError")));
      }
      if(!["queued","running"].includes(job.status))throw new Error(tr("repoRiskError"));
      renderRiskReview();
      await new Promise(resolve=>window.setTimeout(resolve,1000));
    }
    toast(tr("repoRiskWaiting"));
  }
  async function runRiskReview(resume=false) {
    if(riskRunning||(riskJob&&!resume))return;
    const repo=ensureRegistered(),ref=$("github-ref").value.trim();
    if(!resume&&!sourcePreparationPermitted())throw new Error(tr("repoRiskBlocked"));
    riskRunning=true;riskFailed=false;riskReport=null;riskState="queued";renderRiskReview();updateGithubControls();
    try {
      if(resume&&riskJob)await pollRiskReview(riskJob);
      else {
        const response=await api("/github/ai-safety-review","POST",ref?{repo,ref,async:true}:{repo,async:true});
        if(typeof response.job_id==="string"){
          const item={id:response.job_id,repo,ref};rememberRiskJob(item);
          await pollRiskReview(item);
        }else acceptRiskReport(response,repo);
      }
    }catch(error) {
      if(/(?:job not found|expired)/i.test(error?.message||""))rememberRiskJob(null);
      riskFailed=!riskJob;
      throw error;
    }finally {
      riskRunning=false;renderRiskReview();updateGithubControls();
      if(currentView==="github"&&riskReport) $("repo-risk-title").scrollIntoView({block:"nearest"});
    }
  }
  function invalidateRiskReport() {
    if(!riskRunning&&!riskJob&&riskReport){riskReport=null;riskState="";renderRiskReview();}
  }
  function reviewSelection() {
    if(!registeredRepo())return null;
    const repo=repoValue();
    if(resolvedPull?.base?.sha&&resolvedPull?.head?.sha)return {repo,pull_number:resolvedPull.number,base_sha:resolvedPull.base.sha,head_sha:resolvedPull.head.sha,base_repo:resolvedPull.base.repository?.full_name,head_repo:resolvedPull.head.repository?.full_name};
    const branches=array(branchCollection?.branches);
    const base=branches.find(item=>item.name===$("github-base-branch").value);
    const head=branches.find(item=>item.name===$("github-head-branch").value);
    return base?.sha&&head?.sha?{repo,base_sha:base.sha,head_sha:head.sha,base_repo:repo,head_repo:repo}:null;
  }
  function renderReviewSelection() {
    const selected=reviewSelection(),host=$("github-review-selection");
    host.replaceChildren();
    if(selected) {
      host.append(propertyList([
        [tr("githubBase"),node("code",selected.base_sha,"hash-text")],
        [tr("githubHead"),node("code",selected.head_sha,"hash-text")],
        [tr("githubRepository"),selected.base_repo||selected.repo],
        [tr("githubHeadRepo"),selected.head_repo||selected.repo]
      ],true));
    } else host.append(node("p",tr("githubSelectRefs"),"help"));
    if(registeredRepo()&&!sourcePreparationPermitted())host.append(node("p",tr("githubNoSyncPermission"),"notice warn"));
    $("github-run-review").disabled=!selected||!sourcePreparationPermitted()||reviewRunning||Boolean(reviewJobId);
    $("github-review-resume").hidden=!reviewJobId||reviewRunning;
  }
  function jobBadge() {
    const state=$("github-review-state");
    const value=reviewJobState||reviewResult?.report?.status;
    state.className="tag "+(["completed","observed"].includes(value)?"pass":["failed","mismatch"].includes(value)?"fail":"unknown");
    state.dataset.jobStatus = value || "";
    const statuses={queued:"ssPending",running:"ssInProgress",completed:"ssCompleted",failed:"ssFailure"};
    state.textContent=value?tr(statuses[value]||statusNames[value]||value):"—";
  }
  function renderReview() {
    jobBadge();renderReviewSelection();
    const host=$("github-review-result"),report=reviewResult?.report;
    host.replaceChildren();
    $("github-review-export").disabled=!report;
    $("github-review-verify").disabled=!report;
    $("github-review-changes").hidden=!report;
    if(!report) {
      if(reviewJobId)host.append(node("p",tr("githubJobPending"),"notice subtle"));
      else emptyPanel(host);
      return;
    }
    const title=node("div",null,"result-title");
    title.append(statusBadge(report.status),node("h3",report.repo||reviewResult.repo||tr("githubReview")));
    host.append(title,propertyList([
      [tr("githubBase"),node("code",report.base_sha||"—","hash-text")],
      [tr("githubHead"),node("code",report.head_sha||"—","hash-text")],
      [tr("coverage"),completeness(report.coverage?.complete)],
      [tr("githubFileChanges"),formatNumber(array(report.file_changes).length)],
      [tr("githubRuleChanges"),formatNumber(array(report.rule_changes).filter(item=>item.change!=="unchanged").length)],
      ["report_sha256",node("code",report.report_sha256||"—","hash-text")]
    ],true));
    if(report.revisions)host.append(detailsBlock(tr("sourceReport"),report.revisions));
    if(reviewResult.pull_request?.html_url)host.append(safeGithubLink(reviewResult.pull_request.html_url,tr("githubPullRequest")+" #"+reviewResult.pull_request.number));
    limitations(host,report.limitations,true);
    if(reviewJobId)host.append(node("p",tr("githubJobPending"),"notice subtle"));
    renderReviewChanges(report);
  }
  function ruleStatusPair(before,after) {
    const line=node("div",null,"inline-actions");
    line.append(statusBadge(before),node("span","→"),statusBadge(after));return line;
  }
  function renderReviewChanges(report) {
    const rules=array(report.rule_changes),files=array(report.file_changes);
    const ordered=[...rules].sort((a,b)=>Number(a.change==="unchanged")-Number(b.change==="unchanged"));
    headingRow($("github-rule-changes-head"),[tr("sourceRule"),tr("githubChange"),tr("state"),tr("sourceApplication"),tr("sourceEvidenceCount")]);
    $("github-rule-changes-body").replaceChildren(...ordered.map(item=>tableRow([
      item.id,item.change,ruleStatusPair(item.before_status,item.after_status),
      item.before_application_status||item.after_application_status?ruleStatusPair(item.before_application_status,item.after_application_status):"—",
      formatNumber(item.before_evidence_count??0)+" → "+formatNumber(item.after_evidence_count??0)
    ])));
    $("github-rule-change-count").textContent=formatNumber(ordered.filter(item=>item.change!=="unchanged").length)+" / "+formatNumber(ordered.length);
    $("github-rule-changes-empty").hidden=ordered.length>0;
    const pages=Math.max(1,Math.ceil(files.length/fileChangePageSize));
    fileChangePage=Math.max(0,Math.min(pages-1,fileChangePage));
    headingRow($("github-file-changes-head"),[tr("path"),tr("githubChange"),"Base SHA-256","Head SHA-256"]);
    $("github-file-changes-body").replaceChildren(...files.slice(fileChangePage*fileChangePageSize,(fileChangePage+1)*fileChangePageSize).map(item=>tableRow([
      node("span",item.path||"—","source-file-path"),item.change,digestCell(item.before_sha256),digestCell(item.after_sha256)
    ])));
    $("github-file-change-count").textContent=formatNumber(files.length);
    $("github-file-changes-empty").hidden=files.length>0;
    $("github-file-changes-page").textContent=formatNumber(fileChangePage+1)+" / "+formatNumber(pages);
    $("github-file-changes-prev").disabled=fileChangePage===0;$("github-file-changes-next").disabled=fileChangePage>=pages-1;
  }
  function setReviewResult(result) {
    if(!result?.report)throw new Error(tr("formError"));
    reviewResult=result;reviewVerification=null;fileChangePage=0;rememberReviewJob(null);reviewJobState="completed";
    renderReview();renderGithubVerification($("github-review-verification"),null);
  }
  async function pollReview(jobId) {
    reviewRunning=true;rememberReviewJob(jobId);reviewJobState="queued";renderReview();
    try {
      const deadline=Date.now()+180000;
      while(Date.now()<deadline) {
        const job=await api("/github/jobs/"+encodeURIComponent(jobId));
        reviewJobState=job.status;
        if(job.status==="completed") { setReviewResult(job.result);return; }
        if(job.status==="failed") {
          rememberReviewJob(null);throw new Error(localMessage(job.error||tr("fail")));
        }
        renderReview();
        await new Promise(resolve=>window.setTimeout(resolve,1000));
      }
      toast(tr("githubJobPending"));
    }catch(error){
      if(/Review job not found|expired/i.test(error?.message||""))rememberReviewJob(null);
      throw error;
    }finally{reviewRunning=false;renderReview();}
  }
  async function runReview() {
    if(reviewRunning||reviewJobId)return;
    const selected=reviewSelection();
    if(!selected)throw new Error(tr("githubSelectRefs"));
    if(!sourcePreparationPermitted())throw new Error(tr("githubNoSyncPermission"));
    reviewRunning=true;reviewResult=null;reviewVerification=null;reviewJobState="queued";renderReview();
    try {
      const payload={repo:selected.repo,prepare:true,retain:$("github-review-retain").checked,async:true};
      if(selected.pull_number)payload.pull_number=selected.pull_number;
      else {payload.base_sha=selected.base_sha;payload.head_sha=selected.head_sha;}
      const result=await api("/github/review","POST",payload);
      if(result.job_id)await pollReview(result.job_id);else setReviewResult(result);
    }catch(error){
      if(!reviewJobId)reviewJobState="failed";
      throw error;
    }finally{reviewRunning=false;renderReview();}
  }
  async function resumeReview() {
    if(reviewJobId&&!reviewRunning)await pollReview(reviewJobId);
  }
  async function verifyReview() {
    if(!reviewResult?.report)return;
    reviewVerification=await api("/github/review/verify","POST",{report:reviewResult.report});
    renderGithubVerification($("github-review-verification"),reviewVerification);
  }
  function renderReviewHistory() {
    const panel=$("github-reviews-panel");panel.hidden=!reviewHistory;
    if(panel.hidden)return;
    const rows=array(reviewHistory.reviews);
    headingRow($("github-reviews-head"),[tr("githubRepository"),tr("githubBase"),tr("githubHead"),tr("state"),tr("date"),""]);
    $("github-reviews-body").replaceChildren(...rows.map(item=>{
      const actions=node("div",null,"inline-actions");
      actions.append(button(tr("viewDetails"),()=>openSavedReview(item.id)),button(tr("deleteRecord"),()=>deleteSavedReview(item.id),"button danger small"));
      return tableRow([item.repo,digestCell(item.base_sha),digestCell(item.head_sha),statusBadge(item.status),formatDate(item.created_at),actions]);
    }));
    $("github-reviews-empty").hidden=rows.length>0;
  }
  async function getReviewHistory() {
    reviewHistory=await api("/github/reviews");renderReviewHistory();
  }
  async function openSavedReview(id) {
    clearError();
    if(reviewRunning||reviewJobId){toast(tr("githubJobPending"));return;}
    try{setReviewResult(await api("/github/reviews/"+encodeURIComponent(id)));}
    catch(error){reportError(error);}
  }
  async function deleteSavedReview(id) {
    if(!window.confirm(tr("deleteConfirm")))return;
    clearError();
    try{await api("/github/reviews/"+encodeURIComponent(id),"DELETE");await getReviewHistory();}
    catch(error){reportError(error);}
  }
  function renderRunPicker() {
    const runs=array(githubSnapshot?.actions?.runs);
    populateSelect("github-run-select",runs,item=>item.id,item=>item.name+" · #"+item.id+" · "+tr(statusNames[item.conclusion]||item.conclusion||"unknown"));
    $("github-artifacts-load").disabled=!$("github-run-select").value||!registeredRepo();
  }
  function selectedActionRun() {
    const value=$("github-run-select").value;
    return array(githubSnapshot?.actions?.runs).find(item=>String(item.id)===value);
  }
  async function loadArtifacts() {
    const repo=ensureRegistered(),run=selectedActionRun();
    if(!run)return;
    const result=await api("/github/artifacts?repo="+encodeURIComponent(repo)+"&run_id="+encodeURIComponent(String(run.id)));
    if(repo!==repoValue()||String(run.id)!==$("github-run-select").value)return;
    artifactCollection=result;artifactRepo=repo;artifactRunId=run.id;importedArtifact=null;artifactVerification=null;renderArtifacts();renderArtifactImport();
  }
  function renderArtifacts() {
    const container=$("github-artifacts-list");
    container.hidden=!artifactCollection;
    const status=$("github-artifact-state");
    status.className="tag "+(artifactCollection?.complete===true?"pass":"unknown");
    status.textContent=artifactCollection?tr(artifactCollection.complete===true?"sourceComplete":"sourceIncomplete"):"—";
    if(!artifactCollection){$("github-artifacts-scope").textContent="";return;}
    const rows=array(artifactCollection.artifacts);
    $("github-artifacts-scope").textContent=collectionScope(artifactCollection,rows.length);
    headingRow($("github-artifacts-head"),[tr("profileName"),tr("sourceSize"),tr("state"),"SHA-256",tr("date"),""]);
    $("github-artifacts-body").replaceChildren(...rows.map(item=>{
      const actions=node("div",null,"inline-actions");
      if(item.html_url)actions.append(safeGithubLink(item.html_url));
      if(item.expired!==true)actions.append(button(tr("githubImport"),()=>importArtifact(item),"button secondary small"));
      return tableRow([item.name,readableSize(item.size_in_bytes),node("span",tr(item.expired?"githubExpired":"sourceAvailable"),"tag "+(item.expired?"unknown":"neutral")),digestCell(item.digest),formatDate(item.created_at),actions]);
    }));
    $("github-artifacts-empty").hidden=rows.length>0;
  }
  async function importArtifact(artifact,reportName) {
    clearError();
    try {
      if(!artifactRepo||!Number.isSafeInteger(artifactRunId)||!Number.isSafeInteger(artifact.id))throw new Error(tr("formError"));
      const payload={repo:artifactRepo,run_id:artifactRunId,artifact_id:artifact.id};
      if(artifactCollection?.run?.head_sha)payload.expected_sha=artifactCollection.run.head_sha;
      if(reportName)payload.report_name=reportName;
      const result=await api("/github/artifact/import","POST",payload);
      if(artifactRepo!==payload.repo||artifactRunId!==payload.run_id)return;
      selectedArtifact=artifact;importedArtifact=result;
      artifactVerification=null;renderArtifactImport();
    }catch(error){reportError(error);}
  }
  function renderArtifactImport() {
    const host=$("github-import-result");
    host.replaceChildren();host.className=importedArtifact?"github-artifact-report":"";
    $("github-import-export").disabled=!importedArtifact?.report;
    $("github-import-export-envelope").disabled=!importedArtifact;
    $("github-import-verify").disabled=!importedArtifact?.report;
    const legacy=importedArtifact?.report_kind==="legacy_suite";
    $("github-import-verify-help").hidden=legacy;
    $("github-import-verify").dataset.i18n=legacy?"githubVerifySummary":"githubArtifactVerify";
    if(!$("github-import-verify").dataset.busy)$("github-import-verify").textContent=tr($("github-import-verify").dataset.i18n);
    const names=array(importedArtifact?.available_reports);
    $("github-report-choice").hidden=names.length<2&&!(!importedArtifact?.report&&names.length>0);
    populateSelect("github-report-choice-select",names,value=>value,value=>value);
    if(names.includes(importedArtifact?.report_filename))$("github-report-choice-select").value=importedArtifact.report_filename;
    $("github-report-choice-import").disabled=!selectedArtifact||!names.length;
    if(importedArtifact) {
      const item=importedArtifact,title=node("div",null,"result-title");
      title.append(statusBadge(item.status),node("h3",item.artifact?.name||tr("githubImport")));
      host.append(title,propertyList([
        [tr("githubArtifactKind"),item.report_kind],
        [tr("githubReportFilename"),item.report_filename],
        [tr("githubRun"),item.run?.id],
        [tr("githubHead"),node("code",item.run?.head_sha||"—","hash-text")],
        [tr("sourceBinding"),item.commit_binding==="exact_report_revision"?tr("githubExactBinding"):item.commit_binding==="artifact_run_companion"?tr("githubCompanionBinding"):item.commit_binding],
        [tr("sourceIntegrity"),item.report_integrity==="digest_verified"?node("span",tr("githubDigestVerified"),"tag pass"):item.report_integrity==="digest_calculated"?node("span",tr("githubDigestCalculated"),"tag neutral"):item.report_integrity],
        ["report_sha256",node("code",item.report_sha256||"—","hash-text")],
        ["archive_sha256",node("code",item.archive_sha256||"—","hash-text")],
        ["archive_digest_verified",boolBadge(item.archive_digest_verified)]
      ],true));
      if(item.reason)host.append(node("p",localMessage(item.reason),"notice subtle"));
      if(item.report_kind==="legacy_suite"&&item.report&&typeof item.report==="object") {
        const report=item.report,panel=node("section",null,"source-verification-summary");
        const heading=node("div",null,"result-title");heading.append(node("h3",tr("githubLegacyValidation")),boolBadge(report.valid));
        const countPair=(valid,total)=>typeof valid==="number"&&typeof total==="number"
          ?formatNumber(valid)+" / "+formatNumber(total):"—";
        panel.append(heading,propertyList([
          [tr("githubLegacyArtifactCount"),countPair(report.valid_artifact_count,report.artifact_count)],
          [tr("githubLegacySchemaCount"),countPair(report.valid_schema_count,report.schema_validation_count)],
          [tr("githubLegacyErrorCount"),typeof report.error_count==="number"?formatNumber(report.error_count):"—"],
          [tr("githubLegacyConsistency"),boolBadge(report.cross_artifact_consistency?.valid)],
          ["suite_archive_sha256",node("code",report.archive_sha256||"—","hash-text")],
          ["manifest_sha256",node("code",report.manifest_sha256||"—","hash-text")]
        ],true));
        if(typeof report.verification_scope==="string")panel.append(node("p",tr("githubLegacyScope")+" · "+tr({suite_archive:"githubLegacyArchiveScope",manifest_hashes:"githubLegacyManifestScope"}[report.verification_scope]||report.verification_scope),"notice subtle"));
        else if(report.verification_scope!==undefined)panel.append(detailsBlock(tr("githubLegacyScope"),report.verification_scope));
        panel.append(node("p",tr("githubLegacyLimit"),"notice subtle"));
        host.append(panel);
      }
      limitations(host,item.limitations,true);
    }
    renderGithubVerification($("github-import-verification"),artifactVerification);
  }
  async function verifyImportedArtifact() {
    if(!importedArtifact?.report||!artifactRepo)return;
    artifactVerification=await api("/github/artifact/verify","POST",{repo:artifactRepo,report:importedArtifact.report,prepare:importedArtifact.report_kind!=="legacy_suite"});
    renderArtifactImport();
  }
  function renderGithubVerification(host,result) {
    host.replaceChildren();if(!result)return;
    const title=node("div",null,"result-title");
    title.append(statusBadge(result.status),node("h3",tr("sourceVerification")));host.append(title);
    if(result.integrity!==undefined)host.append(propertyList([[tr("sourceIntegrity"),statusBadge(result.integrity)]],true));
    if(typeof result.matches==="boolean")host.append(propertyList([[tr("sourceMatched"),boolBadge(result.matches)]],true));
    if(result.reason)host.append(node("p",localMessage(result.reason),"notice subtle"));
    host.append(detailsBlock(tr("rawResult"),result));
  }
  function downloadJson(report,prefix) {
    if(!report)return;
    const data=JSON.stringify(report)+"\n",url=URL.createObjectURL(new Blob([data],{type:"application/json"}));
    const link=node("a");link.href=url;link.download=prefix+"-"+String(report.report_sha256||"report").slice(0,12)+".json";
    document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function refreshWebhookEvents() {
    const repo=ensureRegistered();
    const result=await api("/github/events?repo="+encodeURIComponent(repo));
    if(repo!==repoValue())return;
    eventInbox=result;renderWebhookEvents();
  }
  function renderWebhookEvents() {
    const state=$("github-events-state");
    state.className="tag "+(eventInbox?.configured===true?"pass":"neutral");
    state.textContent=tr(eventInbox===null?"noValue":eventInbox.configured?"sourceAvailable":"sourceNotConfigured");
    const rows=array(eventInbox?.events);
    headingRow($("github-events-head"),[tr("githubEvent"),tr("githubChange"),"SHA",tr("state"),tr("date"),""]);
    $("github-events-body").replaceChildren(...rows.map(item=>tableRow([
      item.event,item.action,digestCell(item.sha),statusBadge(item.status),formatDate(item.observed_at),safeGithubLink(item.html_url)
    ])));
    $("github-events-empty").hidden=rows.length>0;
  }
  function importGithubObservations() {
    clearError();
    try {
      const observations=array(githubSnapshot?.observations);
      if(!observations.length)return;
      const destination=$("evidence-rows");
      let taskPolicy;
      if($("github-allow-source").checked) {
        taskPolicy=parseJson($("task-policy").value);
        if(!taskPolicy||typeof taskPolicy!=="object"||!Array.isArray(taskPolicy.allowed_sources))throw new Error(tr("formError"));
        taskPolicy.allowed_sources=[...new Set([...taskPolicy.allowed_sources,"github.com"])];
      }
      const existing=new Map([...destination.querySelectorAll('[data-field="id"]')].map(el=>[el.value,el.closest(".row-card")]));
      for(const observation of observations) {
        if(!observation||typeof observation.id!=="string")continue;
        const item={};
        for(const key of ["id","subject","field","value","source","observed_at"])item[key]=observation[key];
        const previous=existing.get(observation.id);
        addEditorRow(destination,"evidence",item);
        if(previous)previous.remove();
        existing.set(observation.id,destination.lastElementChild);
      }
      if(taskPolicy)$("task-policy").value=pretty(taskPolicy);
      destination.closest("details").open=true;
      navTo("task");toast(tr("githubImported"));
    }catch(error){reportError(error);}
  }
  function renderSourceConnection() {
    connectionBadge($("source-status"),sourceConnection);
    $("source-scope").textContent=localMessage(sourceConnection?.scope||"");
    fillConnectionProperties($("source-workspace-data"),[
      [tr("sourceWorkspace"),sourceConnection?.workspace],
      [tr("githubRepository"),sourceConnection?.repository],
      ["HEAD",node("code",sourceConnection?.head||"—","hash-text")],
      [tr("sourceWorkingTree"),tr(sourceConnection?.dirty===true?"sourceDirty":sourceConnection?.dirty===false?"sourceClean":"unknown")]
    ]);
    const ready=sourceConnection?.configured===true&&sourceConnection?.available===true;
    $("source-audit").disabled=!ready;
    const canLink=ready&&githubConnection?.configured===true&&githubConnection.available===true&&$("source-mode").value==="commit";
    $("source-linked").disabled=!canLink;
    $("source-linked-restriction").hidden=$("source-mode").value==="commit";
    $("source-revision-row").hidden=$("source-mode").value!=="commit";
  }
  async function refreshSource() {
    const results=await Promise.all([api("/source/status"),api("/github/status")]);
    sourceConnection=results[0];githubConnection=results[1];
    if(!$("source-linked-repository").value) $("source-linked-repository").value=sourceConnection.repository||githubConnection.repository||"";
    if(!$("github-repository").value) $("github-repository").value=githubConnection.repository||"";
    renderSourceConnection();renderGithubConnection();
  }
  function sourcePayload() {
    if($("source-mode").value==="working_tree")return {};
    const revision=$("source-revision").value.trim()||"HEAD";
    if(!/^(HEAD|[a-fA-F0-9]{40}|[a-fA-F0-9]{64})$/.test(revision))throw new Error(tr("sourceRevision"));
    return {revision};
  }
  function reportSource(report) { return report?.source?.inventory ? report.source : report; }
  function digestCell(value) {
    if(typeof value!=="string"||!value)return "—";
    const digest=button(value.length>16?value.slice(0,16)+"…":value,()=>copy(value),"button quiet small digest-button");
    digest.title=value;digest.setAttribute("aria-label",tr("copy")+" "+value);
    return digest;
  }
  function fileLine(path,line) {
    if(!path)return "—";
    return node("span",path+(Number.isInteger(line)?":"+line:""),"source-file-path");
  }
  function observationCell(rule,item) {
    const description=node("div");
    description.append(node("span",localMessage(rule.summary||"")));
    if(item?.observation)description.append(node("code",item.observation,"source-observation-code"));
    return description;
  }
  function renderSourceRules(rules) {
    $("source-findings-panel").hidden=false;
    headingRow($("source-findings-head"),[tr("sourceRule"),tr("state"),tr("sourceApplication"),tr("coverage"),tr("path")+" / "+tr("sourceLine"),"SHA-256",tr("sourceContext"),tr("sourceObservation")]);
    const rows=[];
    const filter=$("source-findings-filter").value;
    const selected=array(rules).filter(rule=>filter==="all"||rule.status===filter);
    for(const rule of selected) {
      const evidence=array(rule.evidence);
      if(evidence.length) {
        for(const item of evidence) rows.push([rule,item]);
      } else rows.push([rule,null]);
    }
    const count=Math.max(1,Math.ceil(rows.length/findingsPageSize));
    findingsPage=Math.max(0,Math.min(count-1,findingsPage));
    const subset=rows.slice(findingsPage*findingsPageSize,(findingsPage+1)*findingsPageSize);
    $("source-findings-body").replaceChildren(...subset.map(([rule,item])=>tableRow([
      rule.id,statusBadge(rule.status),rule.application_status?statusBadge(rule.application_status):"—",
      completeness(rule.coverage_complete),fileLine(item?.path,item?.line),digestCell(item?.sha256),
      item?.context,observationCell(rule,item)
    ])));
    $("source-finding-count").textContent=formatNumber(selected.length)+" / "+formatNumber(array(rules).length);
    $("source-findings-page").textContent=formatNumber(findingsPage+1)+" / "+formatNumber(count);
    $("source-findings-previous").disabled=findingsPage===0;
    $("source-findings-next").disabled=findingsPage>=count-1;
    $("source-findings-empty").hidden=rows.length>0;
  }
  function readableSize(bytes) {
    if(typeof bytes!=="number"||!Number.isFinite(bytes))return "—";
    return bytes<1024?formatNumber(bytes)+" B":formatNumber(bytes/1024,{maximumFractionDigits:1})+" KiB";
  }
  function renderSourceInventory(inventory) {
    $("source-inventory-panel").hidden=!inventory;
    if(!inventory)return;
    const entries=array(inventory.entries);
    const pageCount=Math.max(1,Math.ceil(entries.length/inventoryPageSize));
    inventoryPage=Math.max(0,Math.min(pageCount-1,inventoryPage));
    const subset=entries.slice(inventoryPage*inventoryPageSize,(inventoryPage+1)*inventoryPageSize);
    headingRow($("source-inventory-head"),[tr("path"),tr("sourceOrigin"),tr("sourceCategory"),tr("state"),tr("sourceSize"),"SHA-256"]);
    $("source-inventory-body").replaceChildren(...subset.map(item=>tableRow([
      node("span",item.path||"—","source-file-path"),item.origin,item.category,statusBadge(item.status),readableSize(item.size_bytes),digestCell(item.sha256)
    ])));
    $("source-inventory-count").textContent=formatNumber(entries.length);
    $("source-inventory-page").textContent=formatNumber(inventoryPage+1)+" / "+formatNumber(pageCount);
    $("source-inventory-previous").disabled=inventoryPage===0;
    $("source-inventory-next").disabled=inventoryPage>=pageCount-1;
    $("source-inventory-empty").hidden=entries.length>0;
  }
  function renderBinding(binding) {
    const div=node("section",null,"source-verification-summary");
    const header=node("div",null,"result-title");
    header.append(node("h3",tr("sourceBinding")),statusBadge(binding?.status));
    div.append(header,propertyList([
      [tr("sourceCommit"),node("code",binding?.local_revision||"—","hash-text")],
      ["GitHub SHA",node("code",binding?.remote_sha||"—","hash-text")],
      [tr("githubRepository"),binding?.repository],
      [tr("sourceWorkspace"),binding?.local_repository]
    ],true));
    return div;
  }
  function renderSourceReport() {
    const host=$("source-result");
    $("source-download").disabled=!sourceReport;
    if(!sourceReport) {
      emptyPanel(host);$("source-findings-panel").hidden=true;$("source-inventory-panel").hidden=true;return;
    }
    const report=reportSource(sourceReport),inventory=report.inventory;
    const title=node("div",null,"result-title");
    title.append(completeness(inventory?.complete),node("h3",tr(report.mode==="working_tree"?"sourceWorkingTree":"sourceCommit")));
    host.replaceChildren(title);
    host.append(propertyList([
      ["HEAD",node("code",report.base_commit||"—","hash-text")],
      [tr("githubRef"),node("code",report.revision||"—","hash-text")],
      [tr("sourceInventory"),formatNumber(array(inventory?.entries).length)],
      [tr("sourceRule"),formatNumber(array(report.rules).length)],
      ["manifest_sha256",node("code",report.manifest_sha256||"—","hash-text")],
      ["report_sha256",node("code",report.report_sha256||"—","hash-text")]
    ],true));
    if(sourceReport.binding) {
      host.append(renderBinding(sourceReport.binding));
      host.append(propertyList([["linked_report_sha256",node("code",sourceReport.report_sha256||"—","hash-text")],[tr("githubEvidence"),statusBadge(sourceReport.github?.verdict)]],true));
    }
    if(inventory?.counts)host.append(detailsBlock(tr("coverage"),{
      counts:inventory.counts,complete:inventory.complete,
      working_tree_vs_index:inventory.working_tree_vs_index,index_vs_head:inventory.index_vs_head
    }));
    if(report.mode==="working_tree")host.append(propertyList([
      ["working_tree_vs_index",inventory?.working_tree_vs_index],
      ["index_vs_head",inventory?.index_vs_head]
    ],true));
    if(report.rules)host.append(detailsBlock(tr("sourceRule"),array(report.rules).map(rule=>({
      id:rule.id,status:rule.status,application_status:rule.application_status,coverage_complete:rule.coverage_complete,
      evidence_count:rule.evidence_count,evidence_truncated:rule.evidence_truncated,contexts:rule.contexts
    }))));
    limitations(host,report.limitations,true);
    if(sourceReport.binding)limitations(host,sourceReport.limitations,true);
    renderSourceRules(report.rules);
    renderSourceInventory(inventory);
  }
  async function auditSource() {
    sourceReport=await api("/source/audit","POST",sourcePayload());
    inventoryPage=0;findingsPage=0;renderSourceReport();
  }
  async function collectLinked() {
    if($("source-mode").value!=="commit")throw new Error(tr("sourceCommit"));
    const repository=$("source-linked-repository").value.trim();
    if(!repository)throw new Error(tr("formError"));
    sourceReport=await api("/assurance/collect","POST",{repo:repository,...sourcePayload()});
    if(sourceReport.github){githubSnapshot=sourceReport.github;renderGithubResult();}
    inventoryPage=0;findingsPage=0;renderSourceReport();
  }
  function downloadReport() {
    if(!sourceReport)return;
    // Compact export keeps the saved bytes within the bounded verification request.
    const data=JSON.stringify(sourceReport)+"\n";
    const url=URL.createObjectURL(new Blob([data],{type:"application/json"}));
    const link=node("a");link.href=url;
    link.download=(sourceReport.binding?"forgedan-linked-assurance-":"forgedan-source-assurance-")+
      String(sourceReport.report_sha256||"report").slice(0,12)+".json";
    document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function loadReportFile() {
    clearError();
    try {
      const file=$("source-report-file").files?.[0];if(!file)return;
      if(file.size>maxReportBytes-128*1024)throw new Error(tr("sourceReportSize"));
      const data=await file.text();parseJson(data);
      $("source-report-json").value=data;toast(tr("sourceReportLoaded"));
    }catch(error){reportError(error);}
  }
  function renderVerification() {
    const host=$("source-verify-result");
    if(!verification){emptyPanel(host);return;}
    const result=verification,source=result.source||result;
    const title=node("div",null,"result-title");title.append(statusBadge(result.status),node("h3",tr("sourceVerification")));
    host.replaceChildren(title);
    if(result.reason)host.append(node("p",localMessage(result.reason),"notice subtle"));
    if(result.integrity!==undefined) host.append(propertyList([[tr("sourceIntegrity"),statusBadge(result.integrity)]],true));
    if(source.matches!==undefined||source.manifest_matches!==undefined||source.report_matches!==undefined)host.append(propertyList([
      [tr("sourceMatched"),boolBadge(source.matches)],
      ["manifest_sha256",boolBadge(source.manifest_matches)],
      ["report_sha256",boolBadge(source.report_matches)]
    ],true));
    if(result.binding)host.append(renderBinding(result.binding));
    if(Array.isArray(source.changed_paths)) {
      host.append(node("h3",tr("sourceChanged")));
      if(source.changed_paths.length) {
        const list=node("ul");
        for(const path of source.changed_paths)list.append(node("li",typeof path==="string"?path:pretty(path),"source-file-path"));
        host.append(list);
      }else host.append(node("p",tr("sourceNoChanges"),"help"));
    }
    host.append(detailsBlock(tr("rawResult"),result));
  }
  async function verifySource() {
    const report=parseJson($("source-report-json").value);
    if(new TextEncoder().encode(JSON.stringify({report})).length>maxReportBytes)throw new Error(tr("sourceReportSize"));
    const linked=Boolean(report&&typeof report==="object"&&report.github&&report.binding&&report.source);
    const review=report?.kind==="github_commit_comparison";
    verification=await api(review?"/github/review/verify":linked?"/assurance/verify":"/source/verify","POST",{report});
    renderVerification();
  }
  function appendIntegrationEndpoints() {
    const body=$("api-body");
    if(!body)return;
    const existing=new Set([...body.querySelectorAll("tr")].map(row=>row.children[1]?.textContent));
    for(const [method,path,label] of [
      ["GET","/api/v1/github/status","githubConnection"],["POST","/api/v1/github/inspect","githubInspect"],
      ["GET","/api/v1/github/account","githubAccount"],["GET / POST","/api/v1/github/repositories","githubRepoDiscovery"],
      ["GET","/api/v1/github/branches","githubLoadBranches"],["GET","/api/v1/github/pulls","githubLoadPulls"],["GET","/api/v1/github/pull","githubResolvePull"],
      ["POST","/api/v1/github/ai-safety-review","repoRiskRun"],["POST","/api/v1/github/review","githubPrepareReview"],["GET","/api/v1/github/jobs/{id}","githubResumeReview"],["POST","/api/v1/github/review/verify","sourceVerifyRun"],["GET","/api/v1/github/reviews","githubReviewHistory"],
      ["GET","/api/v1/github/artifacts","githubLoadArtifacts"],["POST","/api/v1/github/artifact/import","githubImport"],["POST","/api/v1/github/artifact/verify","githubArtifactVerify"],["GET","/api/v1/github/events","githubEvents"],
      ["GET","/api/v1/source/status","sourceWorkspace"],["POST","/api/v1/source/audit","sourceAudit"],["POST","/api/v1/source/verify","sourceVerify"],
      ["POST","/api/v1/assurance/collect","sourceLinked"],["POST","/api/v1/assurance/verify","sourceVerification"]
    ])if(!existing.has(path))body.append(tableRow([method,path,tr(label)]));
  }
  function localizeNewViews() {
    document.querySelectorAll('#view-github [data-i18n],#view-source [data-i18n],#github-discovery-panel [data-i18n],[data-i18n="githubDiscover"],[data-i18n="githubWorkspace"],[data-i18n="sourceAssurance"]').forEach(el=>{el.textContent=tr(el.dataset.busy?"busy":el.dataset.i18n);});
    if(currentView==="github")$("breadcrumb").textContent=tr("operatorGithub");
    if(currentView==="source")$("breadcrumb").textContent=tr("sourceAssurance");
    renderGithubConnection();renderGithubResult();renderRiskReview();renderDiscovery();renderBranches();renderPulls();renderReview();renderReviewHistory();
    renderGithubVerification($("github-review-verification"),reviewVerification);renderArtifacts();renderArtifactImport();renderWebhookEvents();
    renderSourceConnection();renderSourceReport();renderVerification();
    appendIntegrationEndpoints();
  }
  function assuranceNavigation() {
    const view=location.hash.slice(1);
    if(view==="github"){$("breadcrumb").textContent=tr("operatorGithub");refreshGithub().then(renderRiskReview).catch(reportError);}
    if(view==="source"){$("breadcrumb").textContent=tr("sourceAssurance");refreshSource().catch(reportError);}
  }
  $("github-refresh").addEventListener("click",()=>busy("github-refresh",refreshGithub).finally(updateGithubControls));
  $("github-discover").addEventListener("click",openRepositoryPicker);
  $("github-import-home").addEventListener("click",()=>{navTo("github");openRepositoryPicker();});
  $("github-picker-refresh").addEventListener("click",openRepositoryPicker);
  $("github-picker-close").addEventListener("click",()=>$("github-discovery-panel").close());
  $("github-discovery-panel").addEventListener("cancel",event=>{if(mutatingRepository)event.preventDefault();});
  $("github-discovery-panel").addEventListener("close",()=>{
    if(currentView==="github"&&!document.activeElement.closest("#view-github"))$("github-discover").focus();
  });
  $("github-registered-repo").addEventListener("change",()=>chooseRepository($("github-registered-repo").value));
  $("github-load-branches").addEventListener("click",()=>busy("github-load-branches",loadBranches).finally(updateGithubControls));
  $("github-load-pulls").addEventListener("click",()=>busy("github-load-pulls",loadPullRequests).finally(updateGithubControls));
  $("github-base-branch").addEventListener("change",selectBranches);
  $("github-head-branch").addEventListener("change",selectBranches);
  $("github-pull-select").addEventListener("change",()=>{resolvedPull=null;$("github-base-branch").value="";$("github-head-branch").value="";renderPulls();updateGithubControls();});
  $("github-pull-state").addEventListener("change",()=>busy("github-load-pulls",loadPullRequests).finally(updateGithubControls));
  $("github-load-pull").addEventListener("click",()=>busy("github-load-pull",resolvePull).finally(updateGithubControls));
  $("github-repositories-prev").addEventListener("click",()=>{repositoryPage--;renderDiscovery();});
  $("github-repositories-next").addEventListener("click",()=>{repositoryPage++;renderDiscovery();});
  $("github-repo-filter").addEventListener("input",()=>{repositoryPage=0;renderDiscovery();});
  $("github-form").addEventListener("submit",event=>{event.preventDefault();busy("github-risk-run",runRiskReview).finally(updateGithubControls);});
  $("github-inspect").addEventListener("click",()=>busy("github-inspect",async()=>{await inspectGithub();$("github-ci-evidence").open=true;}).finally(updateGithubControls));
  $("github-risk-resume").addEventListener("click",()=>busy("github-risk-resume",()=>runRiskReview(true)).finally(updateGithubControls));
  $("github-risk-copy").addEventListener("click",copyRiskReview);
  $("github-risk-forget").addEventListener("click",()=>{
    if(!riskRunning&&riskJob&&window.confirm(tr("repoRiskForgetHelp"))) {
      rememberRiskJob(null);riskState="";riskFailed=false;renderRiskReview();updateGithubControls();
    }
  });
  $("github-ref").addEventListener("input",invalidateRiskReport);
  $("github-copy").addEventListener("click",()=>copy(pretty(array(githubSnapshot?.observations))));
  $("github-add-task").addEventListener("click",importGithubObservations);
  $("github-review-form").addEventListener("submit",event=>{event.preventDefault();busy("github-run-review",runReview).finally(updateGithubControls);});
  $("github-review-resume").addEventListener("click",()=>busy("github-review-resume",resumeReview).finally(updateGithubControls));
  $("github-review-export").addEventListener("click",()=>downloadJson(reviewResult?.report,"forgedan-github-review"));
  $("github-review-verify").addEventListener("click",()=>busy("github-review-verify",verifyReview));
  $("github-reviews-refresh").addEventListener("click",()=>busy("github-reviews-refresh",getReviewHistory));
  $("github-file-changes-prev").addEventListener("click",()=>{fileChangePage--;renderReviewChanges(reviewResult.report);});
  $("github-file-changes-next").addEventListener("click",()=>{fileChangePage++;renderReviewChanges(reviewResult.report);});
  $("github-run-select").addEventListener("change",()=>{artifactCollection=null;importedArtifact=null;artifactVerification=null;selectedArtifact=null;renderArtifacts();renderArtifactImport();updateGithubControls();});
  $("github-artifacts-load").addEventListener("click",()=>busy("github-artifacts-load",loadArtifacts).finally(updateGithubControls));
  $("github-report-choice-import").addEventListener("click",()=>{const name=$("github-report-choice-select").value;if(selectedArtifact&&name)importArtifact(selectedArtifact,name);});
  $("github-import-export").addEventListener("click",()=>downloadJson(importedArtifact?.report,"forgedan-actions-report"));
  $("github-import-export-envelope").addEventListener("click",()=>downloadJson(importedArtifact,"forgedan-actions-import-evidence"));
  $("github-import-verify").addEventListener("click",()=>busy("github-import-verify",verifyImportedArtifact));
  $("github-events-refresh").addEventListener("click",()=>busy("github-events-refresh",refreshWebhookEvents));
  document.querySelectorAll("[data-scroll-target]").forEach(element=>element.addEventListener("click",()=>{
    let target=$(element.dataset.scrollTarget);
    if(target?.hidden&&element.dataset.scrollTarget==="github-ci-panel")target=$("github-inspect-panel");
    if(target&&!target.hidden) {
      const details=target.closest("#github-advanced,#github-ci-evidence");
      if(details)details.open=true;
      target.scrollIntoView({block:"start",behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});
    }
  }));
  $("source-refresh").addEventListener("click",()=>busy("source-refresh",refreshSource));
  $("source-mode").addEventListener("change",renderSourceConnection);
  $("source-audit-form").addEventListener("submit",event=>{event.preventDefault();busy("source-audit",auditSource);});
  $("source-linked").addEventListener("click",()=>busy("source-linked",collectLinked));
  $("source-download").addEventListener("click",downloadReport);
  $("source-report-file").addEventListener("change",loadReportFile);
  $("source-verify-form").addEventListener("submit",event=>{event.preventDefault();busy("source-verify",verifySource);});
  $("source-inventory-previous").addEventListener("click",()=>{inventoryPage--;renderSourceInventory(reportSource(sourceReport)?.inventory);});
  $("source-inventory-next").addEventListener("click",()=>{inventoryPage++;renderSourceInventory(reportSource(sourceReport)?.inventory);});
  $("source-findings-filter").addEventListener("change",()=>{findingsPage=0;renderSourceRules(reportSource(sourceReport)?.rules);});
  $("source-findings-previous").addEventListener("click",()=>{findingsPage--;renderSourceRules(reportSource(sourceReport)?.rules);});
  $("source-findings-next").addEventListener("click",()=>{findingsPage++;renderSourceRules(reportSource(sourceReport)?.rules);});
  window.addEventListener("forgedan:localechange",localizeNewViews);
  window.addEventListener("hashchange",assuranceNavigation);
  localizeNewViews();assuranceNavigation();
}
