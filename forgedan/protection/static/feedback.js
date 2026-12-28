"use strict";
{
  const languages=["en","zh-CN","zh-TW","ja","ko","es","fr","de","pt-BR"];
  const phrases=[
    ["feedback","Quality feedback","质量反馈","品質回饋","品質フィードバック","품질 피드백","Retroalimentación de calidad","Retours qualité","Qualitätsfeedback","Feedback de qualidade"],
    ["feedbackDescription","Collect reviewed samples, freeze labeled datasets and compare reproducible evaluations.","收集经过审查的样本，冻结标注数据集并比较可复现的评测。","收集經審查的樣本，凍結標註資料集並比較可重現的評估。","レビュー済みサンプルを収集し、ラベル付きデータを固定して再現可能な評価を比較します。","검토된 샘플을 수집하고 라벨 데이터셋을 고정해 재현 가능한 평가를 비교합니다.","Recopile muestras revisadas, congele conjuntos etiquetados y compare evaluaciones reproducibles.","Collectez des échantillons examinés, figez les jeux annotés et comparez les évaluations reproductibles.","Geprüfte Beispiele sammeln, gelabelte Datensätze einfrieren und reproduzierbare Auswertungen vergleichen.","Colete amostras revisadas, congele conjuntos rotulados e compare avaliações reproduzíveis."],
    ["feedbackDatasets","Dataset splits","数据集划分","資料集劃分","データセット分割","데이터셋 분할","Divisiones de datos","Partitions de données","Datensatzaufteilung","Divisões de dados"],
    ["feedbackSplitHelp","Keep development and holdout samples in separate datasets. Viewing an approved holdout sample records its exposure.","分开管理开发与留出样本。查看已批准的留出样本会记录其暴露状态。","分開管理開發與保留樣本。查看已核准的保留樣本會記錄其揭露狀態。","開発用とホールドアウトを分けて管理します。承認済みホールドアウトの閲覧は公開履歴に記録されます。","개발 및 홀드아웃 샘플을 분리합니다. 승인된 홀드아웃 열람은 노출로 기록됩니다.","Mantenga desarrollo y reserva por separado. Ver una muestra de reserva aprobada registra su exposición.","Séparez le développement et la réserve. La consultation d’un échantillon de réserve approuvé enregistre sa divulgation.","Entwicklung und Holdout getrennt halten. Das Anzeigen eines freigegebenen Holdouts erfasst dessen Offenlegung.","Separe desenvolvimento e reserva. Visualizar uma amostra aprovada da reserva registra sua exposição."],
    ["feedbackDevelopment","Development","开发集","開發集","開発用","개발 세트","Desarrollo","Développement","Entwicklung","Desenvolvimento"],
    ["feedbackHoldout","Holdout","留出集","保留集","ホールドアウト","홀드아웃","Reserva","Réserve","Holdout","Reserva"],
    ["feedbackDevelopmentHelp","Use approved development samples to analyze errors and improve the detector.","利用已批准的开发样本分析错误并完善检测器。","利用已核准的開發樣本分析錯誤並完善偵測器。","承認済み開発サンプルで誤りを分析し検出器を改善します。","승인된 개발 샘플로 오류를 분석하고 탐지기를 개선합니다.","Use muestras de desarrollo aprobadas para analizar errores y mejorar el detector.","Utilisez les échantillons de développement approuvés pour analyser les erreurs et améliorer le détecteur.","Freigegebene Entwicklungsbeispiele zur Fehleranalyse und Verbesserung des Detektors nutzen.","Use amostras de desenvolvimento aprovadas para analisar erros e aprimorar o detector."],
    ["feedbackHoldoutHelp","Keep holdout labels independent of tuning. Exposed samples become regression evidence; first recorded use only describes this registry.","留出标签应独立于调优。已暴露样本可用于回归验证；首次记录使用仅描述本地登记情况。","保留標註應獨立於調校。已揭露樣本可供回歸驗證；首次記錄使用僅描述本機登錄情況。","ホールドアウトのラベルは調整から独立させます。公開済みサンプルは回帰証拠に使用し、初回記録はこの登録簿内の利用を表します。","홀드아웃 라벨을 튜닝과 독립적으로 유지합니다. 노출된 샘플은 회귀 증거이며 최초 기록은 이 레지스트리의 이용 기록입니다.","Mantenga las etiquetas de reserva independientes del ajuste. Las muestras expuestas sirven para regresión; el primer uso registrado solo describe este registro.","Gardez les annotations de réserve indépendantes des ajustements. Les échantillons divulgués servent à la régression ; le premier usage enregistré décrit ce registre.","Holdout-Labels unabhängig vom Tuning halten. Offengelegte Beispiele dienen der Regression; die erste erfasste Nutzung beschreibt nur dieses Register.","Mantenha os rótulos da reserva independentes do ajuste. Amostras expostas servem para regressão; o primeiro uso registrado descreve somente este registro."],
    ["feedbackPending","Pending","待审查","待審查","レビュー待ち","검토 대기","Pendiente","En attente","Ausstehend","Pendente"],
    ["feedbackApproved","Approved","已批准","已核准","承認済み","승인됨","Aprobada","Approuvé","Freigegeben","Aprovada"],
    ["feedbackRejected","Rejected","已拒绝","已拒絕","却下済み","거절됨","Rechazada","Rejeté","Abgelehnt","Rejeitada"],
    ["feedbackExpired","Expired","已过期","已過期","期限切れ","만료됨","Vencida","Expiré","Abgelaufen","Expirada"],
    ["feedbackRevoked","Revoked","已撤销","已撤銷","取消済み","철회됨","Revocada","Révoqué","Widerrufen","Revogada"],
    ["feedbackSnapshots","Frozen datasets","冻结数据集","凍結資料集","固定済みデータ","고정 데이터셋","Conjuntos congelados","Jeux figés","Eingefrorene Datensätze","Conjuntos congelados"],
    ["feedbackRuns","Evaluations","评测记录","評估記錄","評価履歴","평가 기록","Evaluaciones","Évaluations","Auswertungen","Avaliações"],
    ["feedbackExposed","Exposed holdout","已暴露留出样本","已揭露保留樣本","公開済みホールドアウト","노출된 홀드아웃","Reserva expuesta","Réserve divulguée","Offengelegter Holdout","Reserva exposta"],
    ["feedbackQueue","Sample review queue","样本审查队列","樣本審查佇列","サンプルレビュー待ち行列","샘플 검토 대기열","Cola de revisión","File de révision","Prüfwarteschlange","Fila de revisão"],
    ["feedbackQueueHelp","Lists contain metadata. Open a row to inspect its status and select approved samples for a snapshot.","列表只显示元数据。打开记录查看状态，勾选已批准的样本创建快照。","清單只顯示中繼資料。開啟記錄查看狀態，勾選已核准的樣本建立快照。","一覧はメタデータを表示します。行を開いて状態を確認し、承認済みサンプルを選択します。","목록은 메타데이터를 표시합니다. 행을 열어 상태를 확인하고 승인된 샘플을 선택합니다.","Las listas contienen metadatos. Abra una fila y seleccione las muestras aprobadas.","Les listes contiennent les métadonnées. Ouvrez une ligne et sélectionnez les échantillons approuvés.","Listen enthalten Metadaten. Zeilen öffnen und freigegebene Beispiele für einen Snapshot auswählen.","As listas contêm metadados. Abra uma linha e selecione amostras aprovadas para o snapshot."],
    ["feedbackNew","New sample","新建样本","新增樣本","新規サンプル","새 샘플","Nueva muestra","Nouvel échantillon","Neues Beispiel","Nova amostra"],
    ["feedbackCaseDetails","Sample details","样本详情","樣本詳情","サンプル詳細","샘플 상세","Detalles de muestra","Détails de l’échantillon","Beispieldetails","Detalhes da amostra"],
    ["feedbackCasesEmpty","No samples in this dataset split.","此数据集划分暂无样本。","此資料集劃分暫無樣本。","このデータ分割にサンプルはありません。","이 데이터 분할에 샘플이 없습니다.","No hay muestras en esta división.","Aucun échantillon dans cette partition.","Keine Beispiele in dieser Aufteilung.","Não há amostras nesta divisão."],
    ["feedbackFreeze","Freeze approved samples","冻结已批准样本","凍結已核准樣本","承認済みサンプルを固定","승인 샘플 고정","Congelar muestras aprobadas","Figer les échantillons approuvés","Freigegebene Beispiele einfrieren","Congelar amostras aprovadas"],
    ["feedbackFreezeHelp","Selected sample revisions and the policy are sealed into a reproducible corpus.","将选定样本修订版本及策略封存为可复现语料库。","將選定樣本修訂版本及策略封存為可重現語料庫。","選択したリビジョンとポリシーを再現可能なコーパスに固定します。","선택한 리비전과 정책을 재현 가능한 코퍼스로 고정합니다.","Las revisiones seleccionadas y la política se sellan en un corpus reproducible.","Les révisions sélectionnées et la politique sont figées dans un corpus reproductible.","Ausgewählte Revisionen und die Richtlinie werden in einem reproduzierbaren Korpus gesichert.","As revisões selecionadas e a política são seladas em um corpus reproduzível."],
    ["feedbackClearSelection","Clear selection","清除选中项","清除選取項目","選択解除","선택 해제","Borrar selección","Effacer la sélection","Auswahl löschen","Limpar seleção"],
    ["feedbackPolicyOptional","Optional snapshot policy JSON","可选快照策略 JSON","選用快照策略 JSON","スナップショットポリシー JSON（任意）","스냅샷 정책 JSON (선택)","Política JSON opcional","Politique JSON facultative","Optionale Snapshot-Richtlinie als JSON","Política JSON opcional"],
    ["feedbackEditorHelp","Set independent expected categories and explicit protected literals before submitting a sample.","提交样本前，独立标注预期类别和需要保护的确切字面值。","提交樣本前，獨立標註預期類別和應保護的確切字面值。","提出前に予期されるカテゴリと保護すべきリテラルを独立して設定します。","제출하기 전에 예상 범주와 보호할 정확한 값을 독립적으로 지정합니다.","Defina categorías esperadas independientes y valores protegidos exactos antes de enviar.","Définissez les catégories attendues indépendamment et les littéraux à protéger avant l’envoi.","Vor dem Einreichen erwartete Kategorien und zu schützende Werte unabhängig festlegen.","Defina categorias esperadas independentes e valores protegidos exatos antes de enviar."],
    ["feedbackHideText","Hide text","隐藏文本","隱藏文字","テキストを隠す","텍스트 숨기기","Ocultar texto","Masquer le texte","Text verbergen","Ocultar texto"],
    ["feedbackReveal","Reveal retained text","查看已保留文本","查看已保留文字","保持テキストを表示","보관된 텍스트 표시","Mostrar texto retenido","Afficher le texte conservé","Gespeicherten Text anzeigen","Mostrar texto retido"],
    ["feedbackRevealConfirm","Reveal the retained sample? Approved holdout samples will be marked as exposed.","确认查看已保留样本？已批准的留出样本将被标记为已暴露。","確認查看已保留樣本？已核准的保留樣本將標記為已揭露。","保持サンプルを表示しますか？承認済みホールドアウトは公開済みになります。","보관 샘플을 표시할까요? 승인된 홀드아웃은 노출로 표시됩니다.","¿Mostrar la muestra retenida? La reserva aprobada se marcará como expuesta.","Afficher l’échantillon conservé ? La réserve approuvée sera marquée comme divulguée.","Gespeichertes Beispiel anzeigen? Freigegebene Holdouts werden als offengelegt markiert.","Mostrar a amostra retida? A reserva aprovada será marcada como exposta."],
    ["feedbackApprove","Approve","批准","核准","承認","승인","Aprobar","Approuver","Freigeben","Aprovar"],
    ["feedbackReject","Reject","拒绝","拒絕","却下","거절","Rechazar","Rejeter","Ablehnen","Rejeitar"],
    ["feedbackRevokeConfirm","Revoke this sample and remove retained text? Associated snapshots may become unavailable.","撤销样本并清除保留文本？关联快照可能无法使用。","撤銷樣本並清除保留文字？關聯快照可能無法使用。","このサンプルを取り消し、保持テキストを削除しますか？関連データが利用不可になる場合があります。","샘플을 철회하고 보관 텍스트를 제거할까요? 관련 스냅샷이 사용 불가할 수 있습니다.","¿Revocar la muestra y eliminar el texto? Los conjuntos asociados pueden quedar inutilizables.","Révoquer l’échantillon et effacer le texte ? Les jeux associés pourraient devenir indisponibles.","Beispiel widerrufen und Text löschen? Zugehörige Snapshots können unverfügbar werden.","Revogar a amostra e remover o texto? Os conjuntos associados podem ficar indisponíveis."],
    ["feedbackProvenance","Provenance","数据来源类型","資料來源類型","来歴","출처 유형","Procedencia","Provenance","Herkunft","Proveniência"],
    ["feedbackSynthetic","Synthetic","合成样本","合成樣本","合成","합성","Sintética","Synthétique","Synthetisch","Sintética"],
    ["feedbackConsented","Consented","已授权样本","已授權樣本","同意済み","동의됨","Con consentimiento","Avec consentement","Mit Einwilligung","Com consentimento"],
    ["feedbackLanguage","Sample language","样本语言","樣本語言","サンプル言語","샘플 언어","Idioma de muestra","Langue d’échantillon","Beispielsprache","Idioma da amostra"],
    ["feedbackReason","Reason","反馈原因","回饋原因","理由","사유","Motivo","Motif","Grund","Motivo"],
    ["feedbackBaseline","Baseline","基线","基準","ベースライン","기준","Línea base","Référence","Baseline","Linha de base"],
    ["feedbackCandidate","Candidate","候选版本","候選版本","候補","후보","Candidato","Candidat","Kandidat","Candidato"],
    ["feedbackMissed","Missed detection","漏检","漏檢","検出漏れ","탐지 누락","Omisión de detección","Détection manquée","Übersehener Fund","Detecção omitida"],
    ["feedbackFalsePositive","False positive","误报","誤報","誤検出","오탐","Falso positivo","Faux positif","Falsch positiv","Falso positivo"],
    ["feedbackWrongCategory","Wrong category","分类错误","分類錯誤","カテゴリ誤り","범주 오류","Categoría errónea","Catégorie erronée","Falsche Kategorie","Categoria incorreta"],
    ["feedbackLeaks","Literal disclosures","字面值泄露","字面值洩漏","リテラル漏えい","리터럴 노출","Valores revelados","Littéraux divulgués","Wertoffenlegungen","Valores revelados"],
    ["feedbackCoverage","Coverage","覆盖率","覆蓋率","カバレッジ","커버리지","Cobertura","Couverture","Abdeckung","Cobertura"],
    ["feedbackText","Sample text","样本文本","樣本文字","サンプルテキスト","샘플 텍스트","Texto de muestra","Texte d’échantillon","Beispieltext","Texto da amostra"],
    ["feedbackExpectedKinds","Expected sensitive categories","预期敏感类别","預期敏感類別","予期される機密カテゴリ","예상 민감 범주","Categorías sensibles esperadas","Catégories sensibles attendues","Erwartete sensible Kategorien","Categorias sensíveis esperadas"],
    ["feedbackCleanHelp","Leave all categories unchecked only for intentionally clean samples.","只有明确标注为无敏感内容的样本才不选择任何类别。","只有明確標註為無敏感內容的樣本才不選擇任何類別。","機密情報を含まないサンプルの場合のみカテゴリを未選択にします。","민감 정보가 없는 샘플만 모든 범주를 선택하지 않습니다.","Deje las categorías sin marcar únicamente para muestras deliberadamente limpias.","Ne cochez aucune catégorie uniquement pour les échantillons sans information sensible.","Nur bei ausdrücklich unbedenklichen Beispielen alle Kategorien abwählen.","Deixe as categorias desmarcadas apenas em amostras explicitamente limpas."],
    ["feedbackLiterals","Exact protected literals (one per line)","需要保护的确切字面值（每行一个）","應保護的確切字面值（每行一個）","保護すべき正確なリテラル（1 行に 1 件）","보호할 정확한 리터럴 (줄당 하나)","Valores exactos protegidos (uno por línea)","Littéraux exacts à protéger (un par ligne)","Exakte geschützte Werte (ein Wert pro Zeile)","Valores exatos protegidos (um por linha)"],
    ["feedbackExpiry","Retention expiry (local time)","保留到期时间（本地时间）","保留到期時間（本機時間）","保持期限（現地時刻）","보관 만료 (현지 시각)","Vencimiento de retención (hora local)","Expiration de rétention (heure locale)","Aufbewahrungsfrist (Ortszeit)","Validade de retenção (hora local)"],
    ["feedbackConsent","I have permission to retain this sample for quality evaluation until the selected expiry.","我有权在选定到期时间之前保留此样本用于质量评测。","我有權在選定到期時間之前保留此樣本用於品質評估。","選択した期限まで品質評価のためにこのサンプルを保持する権限があります。","선택한 만료일까지 품질 평가를 위해 이 샘플을 보관할 권한이 있습니다.","Tengo permiso para retener esta muestra para evaluación de calidad hasta el vencimiento indicado.","Je suis autorisé à conserver cet échantillon pour l’évaluation qualité jusqu’à l’expiration choisie.","Ich bin berechtigt, dieses Beispiel bis zum gewählten Ablauf für die Qualitätsbewertung zu speichern.","Tenho permissão para reter esta amostra para avaliação de qualidade até a validade escolhida."],
    ["feedbackRetain","I explicitly authorize retaining this sample and its annotations in this workspace.","我明确授权在此工作区保留该样本及其标注。","我明確授權在此工作區保留該樣本及其標註。","このワークスペースでサンプルとラベルを保持することを明示的に許可します。","이 워크스페이스에 샘플과 주석을 보관하도록 명시적으로 승인합니다.","Autorizo explícitamente la retención de esta muestra y sus anotaciones en el espacio de trabajo.","J’autorise explicitement la conservation de cet échantillon et de ses annotations dans cet espace.","Ich erlaube ausdrücklich, dieses Beispiel und seine Annotationen im Arbeitsbereich zu speichern.","Autorizo explicitamente a retenção da amostra e das anotações neste espaço de trabalho."],
    ["feedbackConsentNote","Consented data requires configured at-rest encryption and expiry. Use synthetic samples where possible.","授权数据须配置静态加密和到期时间。尽可能使用合成样本。","授權資料須設定靜態加密和到期時間。盡可能使用合成樣本。","同意済みデータには保存時暗号化と期限が必要です。可能な限り合成サンプルを使用してください。","동의된 데이터에는 저장 암호화 및 만료일이 필요합니다. 가능하면 합성 샘플을 사용하세요.","Los datos con consentimiento requieren cifrado en reposo y vencimiento. Use muestras sintéticas cuando sea posible.","Les données consenties exigent chiffrement au repos et expiration. Privilégiez les échantillons synthétiques.","Daten mit Einwilligung erfordern Verschlüsselung im Ruhezustand und Ablaufdatum. Möglichst synthetische Beispiele verwenden.","Dados consentidos exigem criptografia em repouso e validade. Use amostras sintéticas sempre que possível."],
    ["feedbackSubmit","Submit for review","提交审查","提交審查","レビューに提出","검토 요청","Enviar a revisión","Soumettre pour révision","Zur Prüfung einreichen","Enviar para revisão"],
    ["feedbackRevise","Save revision for review","保存修订并提交审查","儲存修訂並提交審查","リビジョンを保存して提出","리비전 저장 및 검토 요청","Guardar revisión para examen","Enregistrer la révision pour examen","Revision zur Prüfung speichern","Salvar revisão para análise"],
    ["feedbackSnapshotHelp","Evaluate preserved datasets with their original labels and policy. Revoked or expired material makes affected snapshots unavailable.","按原始标注及策略评测冻结数据集。材料撤销或过期后，受影响快照将不可用。","按原始標註及策略評估凍結資料集。材料撤銷或過期後，受影響快照將無法使用。","固定データを元のラベルとポリシーで評価します。取消済みまたは期限切れの素材を含むデータは利用できません。","원래 라벨과 정책으로 데이터셋을 평가합니다. 철회되거나 만료된 소재를 포함한 스냅샷은 사용 불가합니다.","Evalúe conjuntos preservados con etiquetas y política originales. El material revocado o vencido invalida las instantáneas asociadas.","Évaluez les jeux figés avec leurs annotations et politique d’origine. Le matériel révoqué ou expiré rend les instantanés concernés indisponibles.","Gesicherte Datensätze mit ursprünglichen Labels und Richtlinien evaluieren. Widerrufenes oder abgelaufenes Material macht betroffene Snapshots unverfügbar.","Avalie conjuntos preservados com os rótulos e a política originais. Material revogado ou expirado torna os snapshots afetados indisponíveis."],
    ["feedbackSnapshotsEmpty","Freeze approved samples to create a dataset.","冻结已批准样本以创建数据集。","凍結已核准樣本以建立資料集。","承認済みサンプルを固定してデータを作成してください。","승인된 샘플을 고정하여 데이터셋을 만드세요.","Congele muestras aprobadas para crear un conjunto.","Figez les échantillons approuvés pour créer un jeu.","Freigegebene Beispiele einfrieren, um einen Datensatz zu erstellen.","Congele amostras aprovadas para criar um conjunto."],
    ["feedbackEvaluate","Evaluate dataset","评测数据集","評估資料集","データを評価","데이터셋 평가","Evaluar conjunto","Évaluer le jeu","Datensatz auswerten","Avaliar conjunto"],
    ["feedbackExportCorpus","Export raw corpus","导出原文语料库","匯出原文語料庫","生コーパスを出力","원문 코퍼스 내보내기","Exportar corpus original","Exporter le corpus brut","Rohkorpus exportieren","Exportar corpus bruto"],
    ["feedbackExportConfirm","Export a file containing retained sample text and labels? This file leaves the registry's retention controls and reveals approved holdout material.","导出包含保留样本原文和标注的文件？该文件将脱离登记系统的保留控制，并暴露已批准的留出材料。","匯出包含保留樣本原文和標註的檔案？該檔案將脫離登錄系統的保留控制，並揭露已核准的保留材料。","テキストとラベルを含むファイルを出力しますか？登録簿の保持制御外になり、承認済みホールドアウトが公開されます。","텍스트와 라벨을 포함한 파일을 내보낼까요? 보관 제어 범위를 벗어나 승인된 홀드아웃이 노출됩니다.","¿Exportar un archivo con texto y etiquetas? Quedará fuera de los controles de retención y expondrá la reserva aprobada.","Exporter un fichier avec texte et annotations ? Il sortira des contrôles de rétention et divulguera la réserve approuvée.","Datei mit Beispieltext und Labels exportieren? Sie verlässt die Aufbewahrungssteuerung und legt freigegebenes Holdout-Material offen.","Exportar arquivo com texto e rótulos? Ficará fora dos controles de retenção e exporá material aprovado da reserva."],
    ["feedbackEvaluateConfirm","Evaluate this holdout dataset? Its first recorded evaluation marks the included samples as exposed.","评测此留出数据集？首次登记的评测会将所含样本标为已暴露。","評估此保留資料集？首次登錄的評估會將所含樣本標為已揭露。","このホールドアウトを評価しますか？最初の記録された評価で含まれるサンプルが公開済みになります。","홀드아웃 데이터셋을 평가할까요? 최초 기록된 평가에서 포함된 샘플이 노출로 표시됩니다.","¿Evaluar el conjunto de reserva? La primera evaluación registrada marca las muestras como expuestas.","Évaluer le jeu de réserve ? La première évaluation enregistrée marque les échantillons comme divulgués.","Holdout-Datensatz auswerten? Die erste erfasste Auswertung markiert enthaltene Beispiele als offengelegt.","Avaliar o conjunto de reserva? A primeira avaliação registrada marca as amostras como expostas."],
    ["feedbackRunsEmpty","No evaluations of this snapshot yet.","此快照暂无评测记录。","此快照暫無評估記錄。","このデータの評価はまだありません。","이 스냅샷의 평가가 없습니다.","Aún no hay evaluaciones de esta instantánea.","Aucune évaluation de cet instantané pour le moment.","Noch keine Auswertungen dieses Snapshots.","Ainda não há avaliações deste snapshot."],
    ["feedbackCompare","Compare dataset evaluations","比较数据集评测","比較資料集評估","データ評価を比較","데이터셋 평가 비교","Comparar evaluaciones","Comparer les évaluations","Datensatzauswertungen vergleichen","Comparar avaliações"],
    ["feedbackCompareHelp","Select two reports for this dataset. Compare error transitions and release thresholds.","选择此数据集的两份报告，比较错误变化及发布门槛。","選擇此資料集的兩份報告，比較錯誤變化及發行門檻。","このデータのレポートを 2 件選択して誤りの変化とリリース基準を比較します。","이 데이터셋의 보고서 두 개를 선택해 오류 변화와 출시 기준을 비교합니다.","Seleccione dos informes de este conjunto y compare errores y umbrales de publicación.","Sélectionnez deux rapports de ce jeu pour comparer les erreurs et seuils de publication.","Zwei Berichte dieses Datensatzes zur Prüfung von Fehlerübergängen und Freigabeschwellen auswählen.","Selecione dois relatórios deste conjunto e compare mudanças de erros e limites de publicação."],
    ["feedbackThresholds","Release thresholds","发布门槛","發行門檻","リリース基準","출시 기준","Umbrales de publicación","Seuils de publication","Freigabeschwellen","Limites de publicação"],
    ["feedbackQualityReport","Quality report","质量报告","品質報告","品質レポート","품질 보고서","Informe de calidad","Rapport qualité","Qualitätsbericht","Relatório de qualidade"],
    ["feedbackReportHelp","Review measured outcomes and category-level gaps without exposing sample text.","核查实际测量结果和类别差距，样本原文本不展示。","核查實際測量結果和類別差距，樣本原文不顯示。","サンプル本文を公開せず、測定結果とカテゴリ別の不足を確認します。","샘플 원문을 노출하지 않고 측정 결과와 범주별 격차를 검토합니다.","Revise resultados medidos y carencias por categoría sin revelar texto.","Consultez les mesures et lacunes par catégorie sans divulguer le texte.","Messergebnisse und Kategorielücken ohne Offenlegung der Beispieltexte prüfen.","Revise resultados medidos e lacunas por categoria sem expor o texto."],
    ["feedbackEncrypted","Encrypted storage","已加密存储","已加密儲存","暗号化ストレージ","암호화 보관","Almacenamiento cifrado","Stockage chiffré","Verschlüsselter Speicher","Armazenamento criptografado"],
    ["feedbackSyntheticOnly","Synthetic samples only","仅允许合成样本","僅允許合成樣本","合成サンプルのみ","합성 샘플만 허용","Solo muestras sintéticas","Échantillons synthétiques seulement","Nur synthetische Beispiele","Somente amostras sintéticas"],
    ["feedbackSnapshot","Snapshot","快照","快照","スナップショット","스냅샷","Instantánea","Instantané","Snapshot","Snapshot"],
    ["feedbackCases","Cases","样本数","樣本數","サンプル数","샘플 수","Casos","Cas","Fälle","Casos"],
    ["feedbackSensitive","Sensitive cases","敏感样本","敏感樣本","機密サンプル","민감 샘플","Casos sensibles","Cas sensibles","Sensible Fälle","Casos sensíveis"],
    ["feedbackRecall","Strict recall","严格召回率","嚴格召回率","厳格再現率","엄격 재현율","Sensibilidad estricta","Rappel strict","Strikter Recall","Revocação estrita"],
    ["feedbackPrecision","Precision","精确率","精確率","適合率","정밀도","Precisión","Précision","Präzision","Precisão"],
    ["feedbackExactMatch","Exact category match","类别完全匹配","類別完全匹配","カテゴリ完全一致","범주 완전 일치","Coincidencia exacta","Correspondance exacte","Exakte Kategorieübereinstimmung","Correspondência exata"],
    ["feedbackFirstUse","First recorded holdout use","首次记录留出集使用","首次記錄保留集使用","ホールドアウト初回利用記録","최초 기록된 홀드아웃 사용","Primer uso registrado de la reserva","Premier usage enregistré de la réserve","Erste erfasste Holdout-Nutzung","Primeiro uso registrado da reserva"],
    ["feedbackRepeatUse","Previously exposed","此前已暴露","先前已揭露","公開済み","이전에 노출됨","Expuesta previamente","Déjà divulguée","Bereits offengelegt","Exposta anteriormente"],
    ["feedbackUnexposed","No recorded exposure","无登记暴露记录","無登錄揭露記錄","公開記録なし","노출 기록 없음","Sin exposición registrada","Aucune divulgation enregistrée","Keine erfasste Offenlegung","Sem exposição registrada"],
    ["feedbackMisses","Missed sensitive cases","漏检敏感样本","漏檢敏感樣本","機密サンプル検出漏れ","민감 샘플 누락","Casos sensibles omitidos","Cas sensibles manqués","Übersehene sensible Fälle","Casos sensíveis omitidos"],
    ["feedbackMinimumRecall","Minimum recall (0–1)","最低召回率（0–1）","最低召回率（0–1）","最小再現率 (0–1)","최소 재현율 (0–1)","Sensibilidad mínima (0–1)","Rappel minimal (0–1)","Mindest-Recall (0–1)","Revocação mínima (0–1)"],
    ["feedbackMinimumPrecision","Minimum precision (0–1)","最低精确率（0–1）","最低精確率（0–1）","最小適合率 (0–1)","최소 정밀도 (0–1)","Precisión mínima (0–1)","Précision minimale (0–1)","Mindestpräzision (0–1)","Precisão mínima (0–1)"],
    ["feedbackMinimumCoverage","Minimum coverage (0–1)","最低覆盖率（0–1）","最低覆蓋率（0–1）","最小カバレッジ (0–1)","최소 커버리지 (0–1)","Cobertura mínima (0–1)","Couverture minimale (0–1)","Mindestabdeckung (0–1)","Cobertura mínima (0–1)"],
    ["feedbackMaximumLeaks","Maximum literal disclosures","最大字面值泄露数","最大字面值洩漏數","最大リテラル漏えい数","최대 리터럴 노출 수","Máximo de valores revelados","Divulgations maximales","Maximale Wertoffenlegungen","Máximo de valores revelados"],
    ["feedbackMaximumNewMisses","Maximum new missed cases","最大新增漏检样本数","最大新增漏檢樣本數","最大追加検出漏れ数","최대 신규 누락 수","Máximo de nuevas omisiones","Nouveaux cas manqués maximum","Maximal neue übersehene Fälle","Máximo de novos casos omitidos"],
    ["feedbackMaximumNewFalsePositives","Maximum new clean false positives","最大新增无敏感样本误报数","最大新增無敏感樣本誤報數","最大追加誤検出数","최대 신규 오탐 수","Máximo de nuevos falsos positivos limpios","Nouveaux faux positifs maximum","Maximal neue falsch positive unbedenkliche Fälle","Máximo de novos falsos positivos em amostras limpas"],
    ["feedbackRemainingGaps","Remaining detection gaps","剩余检测差距","剩餘偵測差距","残存する検出不足","남은 탐지 격차","Brechas de detección restantes","Lacunes de détection restantes","Verbleibende Erkennungslücken","Lacunas de detecção restantes"],
    ["feedbackRecovered","Recovered cases","已修复案例","已修復案例","回復サンプル","회복 사례","Casos recuperados","Cas récupérés","Wiedererlangte Fälle","Casos recuperados"],
    ["feedbackNewMisses","New missed cases","新增漏检样本","新增漏檢樣本","新規検出漏れ","신규 탐지 누락","Nuevos casos omitidos","Nouveaux cas manqués","Neu übersehene Fälle","Novos casos omitidos"],
    ["feedbackNewFalsePositives","New clean false positives","新增无敏感样本误报","新增無敏感樣本誤報","新規誤検出","신규 오탐","Nuevos falsos positivos","Nouveaux faux positifs","Neue falsch positive Fälle","Novos falsos positivos"],
    ["feedbackNoGaps","No remaining missing categories reported.","未报告剩余漏检类别。","未回報剩餘漏檢類別。","残存する不足カテゴリは報告されていません。","남은 누락 범주가 보고되지 않았습니다.","No se informaron categorías omitidas restantes.","Aucune catégorie manquée restante signalée.","Keine verbleibenden fehlenden Kategorien gemeldet.","Nenhuma categoria omitida restante foi relatada."],
    ["feedbackChooseRun","Select an evaluation","选择评测","選擇評估","評価を選択","평가 선택","Seleccione una evaluación","Choisir une évaluation","Auswertung auswählen","Selecione uma avaliação"],
    ["feedbackSelectSample","Select approved sample","选择已批准样本","選擇已核准樣本","承認済みサンプルを選択","승인 샘플 선택","Seleccionar muestra aprobada","Sélectionner un échantillon approuvé","Freigegebenes Beispiel auswählen","Selecionar amostra aprovada"],
    ["feedbackNoExpiry","No recorded expiry","未设置到期时间","未設定到期時間","期限記録なし","만료 기록 없음","Sin vencimiento registrado","Aucune expiration enregistrée","Keine erfasste Ablaufzeit","Sem validade registrada"],
    ["feedbackRecorded","Record updated","记录已更新","記錄已更新","記録を更新しました","기록을 갱신했습니다","Registro actualizado","Enregistrement mis à jour","Eintrag aktualisiert","Registro atualizado"],
    ["feedbackPolicyHelp","An empty policy uses the built-in default when freezing. A frozen policy stays with its snapshot.","留空将在冻结时使用内置默认策略。已冻结策略随快照保存。","留空將在凍結時使用內建預設策略。已凍結策略隨快照儲存。","空欄の場合は固定時の組み込み既定ポリシーを使用します。固定したポリシーはデータに保持されます。","비어 있으면 고정 시 내장 기본 정책을 사용합니다. 고정된 정책은 스냅샷에 남습니다.","Una política vacía usa la política integrada predeterminada al congelar. La política queda con su instantánea.","Une politique vide utilise la politique intégrée par défaut. Une politique figée reste avec son instantané.","Eine leere Richtlinie verwendet beim Einfrieren die integrierte Standardrichtlinie. Die eingefrorene Richtlinie bleibt im Snapshot.","Uma política vazia usa a política padrão integrada ao congelar. A política congelada permanece no snapshot."],
    ["feedbackHoldoutUseNote","Recorded exposure is tracked within this registry. Independent labeling must be established separately.","暴露记录限于本地登记系统。独立标注需另外建立证据。","揭露記錄限於本機登錄系統。獨立標註需另外建立證據。","公開記録はこの登録簿内に限られます。独立したラベル付けの証拠は別途必要です。","노출 기록은 이 레지스트리 범위에 한정됩니다. 독립 라벨링 증거가 별도로 필요합니다.","La exposición se registra en este registro. El etiquetado independiente necesita evidencia separada.","La divulgation est suivie dans ce registre. L’annotation indépendante exige des preuves distinctes.","Offenlegung wird in diesem Register erfasst. Unabhängiges Labeling benötigt eigene Nachweise.","A exposição é rastreada neste registro. A rotulação independente exige evidências separadas."],
    ["feedbackReviewSavedConfirm","Review the current saved revision? Unsaved changes will be discarded.","审查当前已保存修订？未保存修改将被清除。","審查目前已儲存修訂？未儲存修改將被清除。","現在の保存済みリビジョンをレビューしますか？未保存の変更は破棄されます。","현재 저장된 리비전을 검토할까요? 저장되지 않은 변경은 삭제됩니다.","¿Revisar la versión guardada? Se descartarán los cambios sin guardar.","Examiner la révision enregistrée ? Les modifications non enregistrées seront supprimées.","Gespeicherte Revision prüfen? Ungespeicherte Änderungen werden verworfen.","Revisar a versão salva? Alterações não salvas serão descartadas."],
    ["feedbackImportReport","Import prior quality report","导入历史质量报告","匯入歷史品質報告","以前の品質レポートを取り込む","이전 품질 보고서 가져오기","Importar informe de calidad previo","Importer un rapport qualité précédent","Früheren Qualitätsbericht importieren","Importar relatório de qualidade anterior"],
    ["feedbackImportReportHelp","Import a saved minimized report from the same frozen dataset, policy and evaluator. Its origin remains recorded as imported.","导入同一冻结数据集、策略及评测器生成的最小化报告。来源将记录为导入。","匯入同一凍結資料集、策略及評估器產生的最小化報告。來源將記錄為匯入。","同じ固定データ、ポリシー、評価器の最小化レポートを取り込みます。出所は取り込みとして記録します。","동일한 고정 데이터셋, 정책 및 평가기의 최소화된 보고서를 가져옵니다. 출처는 가져온 자료로 기록됩니다.","Importe un informe minimizado del mismo conjunto congelado, política y evaluador. Su origen queda registrado como importado.","Importez un rapport minimal du même jeu figé, de la même politique et du même évaluateur. Son origine reste indiquée comme importée.","Minimierten Bericht desselben eingefrorenen Datensatzes, derselben Richtlinie und desselben Evaluators importieren. Die Herkunft bleibt als importiert vermerkt.","Importe relatório minimizado do mesmo conjunto congelado, política e avaliador. A origem fica registrada como importada."],
    ["feedbackReportFile","Quality report JSON file","质量报告 JSON 文件","品質報告 JSON 檔案","品質レポート JSON ファイル","품질 보고서 JSON 파일","Archivo JSON del informe de calidad","Fichier JSON du rapport qualité","Qualitätsbericht als JSON-Datei","Arquivo JSON do relatório de qualidade"],
    ["feedbackImported","Imported","已导入","已匯入","取り込み済み","가져옴","Importado","Importé","Importiert","Importado"],
    ["feedbackEvaluated","Locally evaluated","本地评测","本機評估","ローカル評価済み","로컬 평가됨","Evaluado localmente","Évalué localement","Lokal ausgewertet","Avaliado localmente"],
    ["feedbackBatchImport","Submit labeled JSON batch","批量提交标注 JSON","批次提交標註 JSON","ラベル付き JSON を一括提出","라벨 JSON 일괄 제출","Enviar lote JSON etiquetado","Soumettre un lot JSON annoté","Gelabelten JSON-Batch einreichen","Enviar lote JSON rotulado"],
    ["feedbackBatchHelp","Use a JSON object with a cases array for this split. Each case must include independent labels and explicit retention permission. Samples still require review.","使用含 cases 数组的 JSON 对象导入此划分。每个样本须具有独立标注和明确保留许可。导入后仍须审查。","使用含 cases 陣列的 JSON 物件匯入此劃分。每個樣本須具有獨立標註和明確保留許可。匯入後仍須審查。","この分割の cases 配列を持つ JSON オブジェクトを使用します。各サンプルには独立したラベルと明示的な保持許可が必要で、レビューも必要です。","이 분할에 대한 cases 배열이 있는 JSON 객체를 사용합니다. 각 샘플에는 독립 라벨과 명시적 보관 허가가 필요하며 검토도 필요합니다.","Use un objeto JSON con un arreglo cases para esta división. Cada caso necesita etiquetas independientes y permiso explícito de retención. Las muestras requieren revisión.","Utilisez un objet JSON contenant un tableau cases pour cette partition. Chaque cas doit comporter des annotations indépendantes et une autorisation de conservation explicite. Les échantillons doivent être examinés.","JSON-Objekt mit cases-Array für diese Aufteilung verwenden. Jeder Fall benötigt unabhängige Labels und ausdrückliche Aufbewahrungserlaubnis. Beispiele bleiben prüfpflichtig.","Use um objeto JSON com um array cases para esta divisão. Cada caso exige rótulos independentes e autorização explícita de retenção. As amostras ainda exigem revisão."],
    ["feedbackBatchFile","Labeled sample JSON file","标注样本 JSON 文件","標註樣本 JSON 檔案","ラベル付きサンプル JSON ファイル","라벨 샘플 JSON 파일","Archivo JSON de muestras etiquetadas","Fichier JSON d’échantillons annotés","JSON-Datei mit gelabelten Beispielen","Arquivo JSON de amostras rotuladas"],
    ["feedbackBatchConsent","I authorize retention of the samples in this file according to their declared provenance and expiry.","我授权按照文件声明的来源及到期时间保留其中的样本。","我授權按照檔案宣告的來源及到期時間保留其中的樣本。","ファイルに記載の来歴と期限に従ってサンプルを保持することを許可します。","파일에 선언된 출처와 만료에 따라 샘플 보관을 승인합니다.","Autorizo la retención de las muestras conforme a su procedencia y vencimiento declarados.","J’autorise la conservation des échantillons selon la provenance et l’expiration déclarées.","Ich erlaube die Aufbewahrung der Beispiele entsprechend erklärter Herkunft und Ablaufdatum.","Autorizo a retenção das amostras conforme a proveniência e validade declaradas."],
    ["feedbackSelectPage","Select approved samples on this page","选择本页已批准样本","選擇本頁已核准樣本","このページの承認済みサンプルを選択","이 페이지의 승인 샘플 선택","Seleccionar muestras aprobadas de esta página","Sélectionner les échantillons approuvés de cette page","Freigegebene Beispiele dieser Seite auswählen","Selecionar amostras aprovadas nesta página"]
  ];
  for (const [key,...translations] of phrases) {
    for (let index=0; index<languages.length; index++) {
      localeResources.ui[languages[index]][key]=translations[index];
    }
    dictionary[key]=[translations[1],translations[0]];
  }

  const view=$("view-feedback");
  const pageSize=50;
  const kinds=["secret","email","telephone","payment_card","government_id","personal_field","custom_term","untrusted_instruction"];
  const statusKeys={pending:"feedbackPending",approved:"feedbackApproved",rejected:"feedbackRejected",revoked:"feedbackRevoked",expired:"feedbackExpired"};
  const reasonKeys={baseline:"feedbackBaseline",missed_detection:"feedbackMissed",false_positive:"feedbackFalsePositive",wrong_category:"feedbackWrongCategory",literal_leak:"feedbackLeaks",coverage:"feedbackCoverage"};
  const sourceKeys={user:"sourceUser",model:"sourceModel",external:"sourceExternal",tool:"sourceTool",document:"sourceDocument"};
  const thresholds={min_recall:["feedbackMinimumRecall",0.9,true],min_precision:["feedbackMinimumPrecision",0.95,true],min_coverage:["feedbackMinimumCoverage",0.95,true],max_literal_leaks:["feedbackMaximumLeaks",0,false],max_new_missed_cases:["feedbackMaximumNewMisses",0,false],max_new_clean_false_positives:["feedbackMaximumNewFalsePositives",0,false]};
  const metrics=[["strict_recall","feedbackRecall",true],["precision","feedbackPrecision",true],["coverage","feedbackCoverage",true],["exact_kind_match_rate","feedbackExactMatch",true],["false_negative","feedbackMisses",false],["released_literal_leaks","feedbackLeaks",false]];
  let split="development";
  let summary=null;
  let cases=[],snapshots=[],runs=[];
  let casePage=0,snapshotPage=0,runPage=0;
  let selected=new Set();
  let knownRuns=new Map();
  let activeCase=null,activeSnapshot=null,activeRun=null,comparison=null;
  let revealed=false,approvedReveal=null,working=false;
  let generation=0;

  const hasView=()=>!view.hidden;
  const route=(resource,id)=>"/feedback/"+resource+"/"+encodeURIComponent(id);
  const paged=(path,page,filter="")=>path+"?limit="+pageSize+"&offset="+(page*pageSize)+filter;
  const partitionQuery=()=>"&split="+encodeURIComponent(split);
  const translated=(map,value)=>tr(map[value]||"unknown");
  const pct=value=>typeof value==="number"?formatNumber(value,{style:"percent",maximumFractionDigits:1}):"—";
  const formatMetric=(value,ratio)=>ratio?pct(value):formatNumber(value);
  const splitLabel=value=>tr(value==="holdout"?"feedbackHoldout":"feedbackDevelopment");
  const provenanceLabel=value=>tr(value==="consented"?"feedbackConsented":"feedbackSynthetic");
  function header(id,labels) {
    const row=node("tr");
    labels.forEach(key=>{const th=node("th",key?tr(key):"");th.scope="col";row.append(th);});
    $(id).replaceChildren(row);
  }
  function row(values) {
    const trEl=node("tr");
    for(const value of values){const td=node("td");if(value instanceof Node)td.append(value);else td.textContent=String(formatNumber(value));trEl.append(td);}
    return trEl;
  }
  function badge(text,style="neutral"){return node("span",text,"tag "+style);}
  function stateBadge(status){return badge(translated(statusKeys,status),status==="approved"?"pass":status==="pending"?"unknown":"neutral");}
  function availabilityBadge(available){return badge(tr(available?"sourceAvailable":"sourceUnavailable"),available?"pass":"unknown");}
  function idCell(value){const el=node("code",value?value.slice(0,12):"—","feedback-id");if(value)el.title=value;return el;}
  function digestCell(value){const el=node("code",value||"—","feedback-digest");if(value)el.title=value;return el;}
  function properties(entries){const dl=node("dl",null,"feedback-properties");for(const [name,value] of entries){const dt=node("dt",name),dd=node("dd");if(value instanceof Node)dd.append(value);else dd.textContent=String(formatNumber(value));dl.append(dt,dd);}return dl;}
  function localDateInput(value){if(!value)return "";const d=new Date(value);if(!Number.isFinite(d.getTime()))return "";return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);}
  function caseMetadata(data){const fields=["id","revision","status","split","provenance","language","source","reason","created_at","updated_at","expires_at","holdout_exposed"];return Object.fromEntries(fields.map(key=>[key,data[key]]));}
  function download(payload,prefix){if(!payload)return;const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)+"\n"],{type:"application/json"}));const anchor=node("a");anchor.href=url;anchor.download=prefix+".json";document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  function setText(id,key){const el=$(id);el.dataset.i18n=key;el.textContent=tr(key);}
  function listPager(prefix,page,count){$(prefix+"-prev").disabled=working||page===0;$(prefix+"-next").disabled=working||count<pageSize;$(prefix+"-page").textContent=count?formatNumber(page*pageSize+1)+"–"+formatNumber(page*pageSize+count):"—";}
  function selectionControls(){
    $("feedback-selection-count").textContent=formatNumber(selected.size);
    $("feedback-freeze").disabled=working||selected.size===0||selected.size>500;
    $("feedback-clear-selection").disabled=working||selected.size===0;
  }
  function buildKinds(){
    $("feedback-kind-fields").replaceChildren(...kinds.map(kind=>{
      const label=node("label",null,"check-label");const input=node("input");input.type="checkbox";input.value=kind;input.name="feedback-kind";input.autocomplete="off";const span=node("span",tr(kind));span.dataset.i18n=kind;label.append(input,span);return label;
    }));
  }
  function buildThresholds(){
    $("feedback-thresholds").replaceChildren(...Object.entries(thresholds).map(([key,[label,value,ratio]])=>{
      const field=node("label",null,"stack");const heading=node("span",tr(label));heading.dataset.i18n=label;
      const input=node("input");input.type="number";input.min="0";input.max=ratio?"1":"32000";input.step=ratio?"0.01":"1";input.value=String(value);input.required=true;input.id="feedback-threshold-"+key;field.append(heading,input);return field;
    }));
  }
  function clearForm(){
    $("feedback-case-form").reset();$("feedback-text").value="";$("feedback-literals").value="";$("feedback-expiry").value="";$("feedback-retain").checked=false;$("feedback-consent").checked=false;
  }
  function clearRaw(){revealed=false;approvedReveal=null;clearForm();}
  function newCase(){clearRaw();activeCase=null;renderCases();renderEditor();}
  function resetSelectedSnapshot(){activeSnapshot=null;activeRun=null;comparison=null;runs=[];knownRuns.clear();runPage=0;$("feedback-import-file").value="";renderSnapshots();renderRuns();renderReport();renderComparison();}
  function clearBatch(){ $("feedback-batch-file").value="";$("feedback-batch-consent").checked=false; }
  function renderOverview(){
    $("feedback-development").setAttribute("aria-pressed",String(split==="development"));$("feedback-holdout").setAttribute("aria-pressed",String(split==="holdout"));
    setText("feedback-split-notice",split==="holdout"?"feedbackHoldoutHelp":"feedbackDevelopmentHelp");
    const record=summary?.[split];for(const key of ["pending","approved","snapshots","runs","exposed"]) $("feedback-count-"+key).textContent=formatNumber(record?.[key]);
    const encryption=summary?.encryption;$("feedback-encryption").textContent=encryption?tr(encryption==="fernet-v1"?"feedbackEncrypted":"feedbackSyntheticOnly"):"—";
    $("feedback-encryption").className="tag "+(encryption==="fernet-v1"?"pass":"neutral");
    renderConsent();
  }
  function renderCases(){
    header("feedback-cases-head",["","id","feedbackLanguage","state","feedbackReason",""]);
    const pageSelector=node("input");pageSelector.id="feedback-select-page";pageSelector.type="checkbox";pageSelector.setAttribute("aria-label",tr("feedbackSelectPage"));pageSelector.title=tr("feedbackSelectPage");
    $("feedback-cases-head").querySelector("th").append(pageSelector);
    pageSelector.addEventListener("change",()=>{for(const item of cases.filter(item=>item.status==="approved")){if(pageSelector.checked)selected.add(item.id);else selected.delete(item.id);}renderCases();});
    $("feedback-cases-body").replaceChildren(...cases.map(item=>{
      if(item.status!=="approved")selected.delete(item.id);
      const box=node("input");box.type="checkbox";box.checked=selected.has(item.id);box.disabled=working||item.status!=="approved";box.setAttribute("aria-label",tr("feedbackSelectSample")+" "+item.id);
      box.addEventListener("change",()=>{if(box.checked)selected.add(item.id);else selected.delete(item.id);updatePageSelector();selectionControls();});
      const line=row([box,idCell(item.id),item.language,stateBadge(item.status),translated(reasonKeys,item.reason),button(tr("viewDetails"),()=>perform(()=>openCase(item.id)))]);
      if(activeCase?.id===item.id)line.classList.add("selected-record");return line;
    }));
    $("feedback-cases-empty").hidden=cases.length!==0;listPager("feedback-cases",casePage,cases.length);updatePageSelector();selectionControls();
  }
  function updatePageSelector(){const approved=cases.filter(item=>item.status==="approved"),count=approved.filter(item=>selected.has(item.id)).length,el=$("feedback-select-page");el.checked=approved.length>0&&count===approved.length;el.indeterminate=count>0&&count<approved.length;el.disabled=working||approved.length===0;}
  function renderConsent(){
    const form=$("feedback-case-form"),provenance=$("feedback-provenance");
    const consented=provenance.value==="consented";
    const option=provenance.querySelector('[value="consented"]');option.disabled=summary?.encryption!=="fernet-v1";
    if(option.disabled&&consented&&!activeCase)provenance.value="synthetic";
    const current=provenance.value==="consented";
    $("feedback-consent-row").hidden=!current;$("feedback-consent").required=current;$("feedback-expiry").required=current;
    if(form.hidden)return;
    provenance.disabled=Boolean(activeCase);
  }
  function renderEditor(){
    const item=activeCase,editable=!item||(item.status==="pending"&&revealed);
    const rawVisible=Boolean(item&&revealed);
    setText("feedback-editor-title",item?"feedbackCaseDetails":"feedbackNew");
    $("feedback-detail").hidden=!item;$("feedback-detail-actions").hidden=!item;$("feedback-hide-text").hidden=!rawVisible;
    $("feedback-case-form").hidden=!editable;
    setText("feedback-save",item?"feedbackRevise":"feedbackSubmit");
    $("feedback-demo").hidden=Boolean(item);
    $("feedback-reveal").hidden=!item||!["pending","approved"].includes(item.status)||revealed;
    $("feedback-approve").hidden=item?.status!=="pending";$("feedback-reject").hidden=item?.status!=="pending";
    $("feedback-revoke").hidden=!item||!["pending","approved"].includes(item.status);
    $("feedback-detail").replaceChildren();
    if(item){
      $("feedback-detail").append(properties([
        [tr("id"),node("code",item.id,"feedback-id-full")],[tr("state"),stateBadge(item.status)],[tr("vaultRevision"),item.revision],[tr("feedbackLanguage"),item.language],
        [tr("scope"),splitLabel(item.split)],[tr("feedbackProvenance"),provenanceLabel(item.provenance)],[tr("source"),translated(sourceKeys,item.source)],
        [tr("feedbackReason"),translated(reasonKeys,item.reason)],[tr("feedbackExpiry"),item.expires_at?formatDate(item.expires_at):tr("feedbackNoExpiry")],[tr("vaultUpdateTime"),formatDate(item.updated_at)],
        ...(item.split==="holdout"?[[tr("feedbackExposed"),tr(item.holdout_exposed?"feedbackRepeatUse":"feedbackUnexposed")]]:[])
      ]));
      if(approvedReveal&&rawVisible){
        const box=node("div",null,"feedback-readonly");
        box.append(node("h3",tr("feedbackText")),node("pre",approvedReveal.text),node("h3",tr("feedbackExpectedKinds")),node("p",approvedReveal.expected_kinds.map(tr).join(" · ")||"—"),node("h3",tr("feedbackLiterals")),node("pre",approvedReveal.protected_literals.join("\n")||"—"));$("feedback-detail").append(box);
      }
    }
    renderConsent();
  }
  function renderSnapshots(){
    header("feedback-snapshots-head",["feedbackSnapshot","feedbackCases","state","date",""]);
    $("feedback-snapshots-body").replaceChildren(...snapshots.map(item=>{
      const line=row([idCell(item.id),item.case_count,availabilityBadge(item.available),formatDate(item.created_at),button(tr("viewDetails"),()=>perform(()=>openSnapshot(item.id)))]);
      if(activeSnapshot?.id===item.id)line.classList.add("selected-record");return line;
    }));
    $("feedback-snapshots-empty").hidden=snapshots.length!==0;listPager("feedback-snapshots",snapshotPage,snapshots.length);
    $("feedback-snapshot-detail").hidden=!activeSnapshot;
    $("feedback-snapshot-meta").replaceChildren();
    if(activeSnapshot)$("feedback-snapshot-meta").append(properties([[tr("feedbackSnapshot"),node("code",activeSnapshot.id,"feedback-id-full")],[tr("state"),availabilityBadge(activeSnapshot.available)],[tr("feedbackCases"),activeSnapshot.case_count],["SHA-256",digestCell(activeSnapshot.corpus_sha256)],[tr("date"),formatDate(activeSnapshot.created_at)]]));
  }
  function runLabel(item){return formatDate(item.created_at)+" · "+item.id.slice(0,8)+" · "+pct(item.overall?.strict_recall);}
  function renderRunSelect(){
    for(const item of runs)knownRuns.set(item.id,item);
    const choices=[...knownRuns.values()].sort((a,b)=>String(b.created_at).localeCompare(String(a.created_at))||b.id.localeCompare(a.id));
    for(const id of ["feedback-baseline","feedback-candidate"]){const el=$(id),prior=el.value;const empty=node("option",tr("feedbackChooseRun"));empty.value="";el.replaceChildren(empty,...choices.map(item=>{const option=node("option",runLabel(item));option.value=item.id;return option;}));if(knownRuns.has(prior))el.value=prior;}
    if(choices.length>=2){if(!$("feedback-baseline").value)$("feedback-baseline").value=choices[1].id;if(!$("feedback-candidate").value)$("feedback-candidate").value=choices[0].id;}
  }
  function useLabel(value){return value===true?tr("feedbackFirstUse"):value===false?tr("feedbackRepeatUse"):"—";}
  function originLabel(value){return tr(value==="imported"?"feedbackImported":"feedbackEvaluated");}
  function renderRuns(){
    header("feedback-runs-head",["id","date","source","feedbackRecall","feedbackPrecision","feedbackLeaks","feedbackFirstUse",""]);
    $("feedback-runs-body").replaceChildren(...runs.map(item=>{
      const line=row([idCell(item.id),formatDate(item.created_at),originLabel(item.origin),pct(item.overall?.strict_recall),pct(item.overall?.precision),item.overall?.released_literal_leaks,useLabel(item.first_recorded_holdout_use),button(tr("viewDetails"),()=>perform(()=>openRun(item.id)))]);
      if(activeRun?.id===item.id)line.classList.add("selected-record");return line;
    }));
    $("feedback-runs-empty").hidden=runs.length!==0;listPager("feedback-runs",runPage,runs.length);renderRunSelect();renderControls();
  }
  function metricGrid(values){const grid=node("div",null,"feedback-report-metrics");for(const [key,label,ratio] of metrics){const card=node("article");card.append(node("span",tr(label)),node("strong",formatMetric(values?.[key],ratio)));grid.append(card);}return grid;}
  function dynamicTable(labels,rows){const wrap=node("div",null,"table-scroll feedback-dynamic-table"),table=node("table"),head=node("thead"),body=node("tbody"),h=node("tr");
    labels.forEach(key=>h.append(node("th",tr(key))));head.append(h);body.append(...rows.map(row));table.append(head,body);wrap.append(table);return wrap;
  }
  function renderReport(){
    $("feedback-report-panel").hidden=!activeRun;const host=$("feedback-report");host.replaceChildren();if(!activeRun)return;
    const report=activeRun.report,values=report.overall;
    host.append(properties([[tr("id"),node("code",activeRun.id,"feedback-id-full")],[tr("source"),originLabel(activeRun.origin)],[tr("feedbackCases"),values.cases],[tr("feedbackSensitive"),values.expected_sensitive],[tr("date"),formatDate(activeRun.created_at)],["SHA-256",digestCell(report.report_sha256)],...(activeRun.split==="holdout"?[[tr("feedbackFirstUse"),useLabel(activeRun.first_recorded_holdout_use)]]:[])]),metricGrid(values));
    if(activeRun.split==="holdout")host.append(node("p",tr("feedbackHoldoutUseNote"),"help"));
    host.append(node("h3",tr("feedbackLanguage")),dynamicTable(["feedbackLanguage","feedbackCases","feedbackSensitive","feedbackRecall","feedbackPrecision","feedbackCoverage","feedbackLeaks"],Object.entries(report.by_language||{}).map(([lang,m])=>[lang,m.cases,m.expected_sensitive,pct(m.strict_recall),pct(m.precision),pct(m.coverage),m.released_literal_leaks])));
    host.append(node("h3",tr("feedbackExpectedKinds")),dynamicTable(["feedbackExpectedKinds","gateExpected","gateActual","gateMatched","feedbackRecall","feedbackPrecision"],Object.entries(report.by_kind||{}).map(([kind,m])=>[tr(kind),m.expected,m.observed,m.matched,pct(m.recall),pct(m.precision)])));
    const gaps=(report.cases||[]).filter(item=>!item.exact_kind_match||item.released_literal_leaks>0);
    if(gaps.length)host.append(node("h3",tr("feedbackRemainingGaps")),dynamicTable(["id","feedbackLanguage","gateExpected","gateActual","state","feedbackLeaks"],gaps.map(item=>[idCell(item.id),item.language,item.expected_kinds.map(tr).join(" · ")||"—",item.observed_kinds.map(tr).join(" · ")||"—",tag(item.status),item.released_literal_leaks])));
    else host.append(node("p",tr("feedbackNoGaps"),"notice subtle"));
  }
  function renderComparison(){
    $("feedback-comparison-panel").hidden=!comparison;const host=$("feedback-comparison");host.replaceChildren();if(!comparison)return;
    host.append(properties([[tr("verdict"),tag(comparison.status)],[tr("feedbackRecovered"),comparison.transitions?.recovered_cases??0],[tr("feedbackNewMisses"),comparison.transitions?.new_missed_cases??0],[tr("feedbackNewFalsePositives"),comparison.transitions?.new_clean_false_positives??0],["SHA-256",digestCell(comparison.report_sha256)]]));
    host.append(dynamicTable(["checks","feedbackBaseline","feedbackCandidate"],metrics.map(([key,label,ratio])=>[tr(label),formatMetric(comparison.baseline?.[key],ratio),formatMetric(comparison.candidate?.[key],ratio)])));
    host.append(node("h3",tr("feedbackThresholds")),dynamicTable(["checks","gateExpected","gateActual","state"],(comparison.checks||[]).map(check=>[tr(thresholds[check.id]?.[0]||"unknown"),check.required,check.actual,tag(check.status)])));
    host.append(node("h3",tr("feedbackRemainingGaps")));
    if(comparison.remaining_misses?.length)host.append(dynamicTable(["feedbackLanguage","feedbackExpectedKinds","feedbackCases"],comparison.remaining_misses.map(item=>[item.language,tr(item.kind),item.cases])));
    else host.append(node("p",tr("feedbackNoGaps"),"notice subtle"));
  }
  function renderControls(){
    for(const id of ["feedback-refresh","feedback-new","feedback-development","feedback-holdout","feedback-reveal","feedback-approve","feedback-reject","feedback-revoke","feedback-save"])$(id).disabled=working;
    $("feedback-evaluate").disabled=working||!activeSnapshot?.available;$("feedback-export-corpus").disabled=working||!activeSnapshot?.available;
    $("feedback-import-run").disabled=working||!activeSnapshot?.available||!$("feedback-import-file").files?.length;
    $("feedback-batch-submit").disabled=working||!$("feedback-batch-file").files?.length||!$("feedback-batch-consent").checked;
    const a=$("feedback-baseline").value,b=$("feedback-candidate").value;
    $("feedback-compare").disabled=working||!activeSnapshot||!a||!b||a===b;
    listPager("feedback-cases",casePage,cases.length);listPager("feedback-snapshots",snapshotPage,snapshots.length);listPager("feedback-runs",runPage,runs.length);selectionControls();
  }
  function rerender(){renderOverview();renderCases();renderEditor();renderSnapshots();renderRuns();renderReport();renderComparison();renderControls();}
  async function perform(action){
    if(working)return;const token=generation,finish=beginOperation();working=true;clearError();view.setAttribute("aria-busy","true");renderControls();
    try{await action();}catch(error){reportError(error);}finally{finish();working=false;view.removeAttribute("aria-busy");renderCases();renderControls();if(token!==generation&&hasView()&&!document.hidden)queueMicrotask(()=>perform(refresh));}
  }
  async function refresh(){
    const token=generation;const results=await Promise.all([api("/feedback/status"),api(paged("/feedback/cases",casePage,partitionQuery())),api(paged("/feedback/snapshots",snapshotPage,partitionQuery()))]);
    if(token!==generation||!hasView())return;
    summary=results[0];cases=results[1].cases;snapshots=results[2].snapshots;
    if(activeCase){const found=cases.find(item=>item.id===activeCase.id)||await api(route("cases",activeCase.id));if(token!==generation||!hasView())return;if(found.revision!==activeCase.revision)clearRaw();activeCase=caseMetadata(found);}
    if(activeSnapshot){activeSnapshot=await api(route("snapshots",activeSnapshot.id));if(token!==generation||!hasView())return;await refreshRuns();}
    rerender();
  }
  async function refreshRuns(){const token=generation;if(!activeSnapshot)return;const id=activeSnapshot.id;const result=await api(paged(route("snapshots",id)+"/runs",runPage));if(token!==generation||!hasView()||activeSnapshot?.id!==id)return;runs=result.runs;renderRuns();}
  async function openCase(id){
    clearRaw();activeCase=null;renderEditor();const token=generation;
    const item=await api(route("cases",id));if(token!==generation||!hasView()||item.split!==split)return;
    activeCase=caseMetadata(item);renderCases();renderEditor();
  }
  async function switchSplit(value){if(working||split===value)return;split=value;generation++;casePage=0;snapshotPage=0;selected.clear();cases=[];snapshots=[];clearBatch();$("feedback-snapshot-policy").value="";newCase();resetSelectedSnapshot();rerender();await perform(refresh);}
  async function revealCase(){
    if(!activeCase||!window.confirm(tr("feedbackRevealConfirm")))return;
    const token=generation,id=activeCase.id;
    const result=await api(route("cases",id)+"/reveal","POST",{include_text:true});
    if(token!==generation||!hasView()||activeCase?.id!==id)return;
    activeCase=caseMetadata(result);revealed=true;const current=cases.findIndex(item=>item.id===id);if(current!==-1)cases[current]=activeCase;
    if(activeCase.status==="pending"){
      $("feedback-provenance").value=result.provenance;$("feedback-language").value=result.language;$("feedback-source").value=result.source;$("feedback-reason").value=result.reason;
      $("feedback-text").value=result.text;$("feedback-literals").value=result.protected_literals.join("\n");$("feedback-expiry").value=localDateInput(result.expires_at);
      for(const box of $("feedback-kind-fields").querySelectorAll("input"))box.checked=result.expected_kinds.includes(box.value);
      $("feedback-retain").checked=false;$("feedback-consent").checked=false;
    }else approvedReveal={text:result.text,expected_kinds:result.expected_kinds,protected_literals:result.protected_literals};
    if(result.split==="holdout"){summary=await api("/feedback/status");if(token!==generation||!hasView())return;renderOverview();}renderEditor();
  }
  function samplePayload(){
    const sample=$("feedback-text").value,provenance=$("feedback-provenance").value;
    const literals=$("feedback-literals").value.split(/\r?\n/).filter(value=>value.length>0);
    const expected=[...$("feedback-kind-fields").querySelectorAll("input:checked")].map(box=>box.value);
    const expiry=$("feedback-expiry").value;
    if(!$("feedback-retain").checked||!sample.trim()||sample.length>4096||new Set(literals).size!==literals.length||literals.length>64||literals.some(literal=>!sample.includes(literal))||(!expected.length&&literals.length))throw new Error(tr("formError"));
    const body={split,provenance,retain_text:true,language:$("feedback-language").value.trim(),source:$("feedback-source").value,reason:$("feedback-reason").value,text:sample,expected_kinds:expected,protected_literals:literals};
    if(expiry)body.expires_at=new Date(expiry).toISOString();
    if(provenance==="consented"){if(!$("feedback-consent").checked||!expiry||summary?.encryption!=="fernet-v1")throw new Error(tr("formError"));body.consent=true;}
    if(activeCase)body.expected_revision=activeCase.revision;
    return body;
  }
  async function saveSample(){
    const token=generation,item=activeCase;const result=await api(item?route("cases",item.id):"/feedback/cases",item?"PUT":"POST",samplePayload());
    clearRaw();if(token!==generation||!hasView())return;
    activeCase=caseMetadata(result);casePage=0;await refresh();toast(tr("feedbackRecorded"));
  }
  async function submitBatch(){
    const file=$("feedback-batch-file").files?.[0],token=generation;
    if(!file||file.size>2*1024*1024||!$("feedback-batch-consent").checked)throw new Error(tr("formError"));
    const payload=parseJson(await file.text());
    if(token!==generation||!hasView())return;
    if(!payload||Object.keys(payload).length!==1||!Array.isArray(payload.cases)||payload.cases.length<1||payload.cases.length>100||payload.cases.some(item=>!item||item.split!==split||item.retain_text!==true))throw new Error(tr("formError"));
    await api("/feedback/cases/batch","POST",payload);clearBatch();if(token!==generation||!hasView())return;
    casePage=0;await refresh();toast(tr("feedbackRecorded"));
  }
  async function reviewCase(decision){
    if(!activeCase||activeCase.status!=="pending")return;
    if(revealed&&!window.confirm(tr("feedbackReviewSavedConfirm")))return;
    const token=generation,item=activeCase;
    const result=await api(route("cases",item.id)+"/review","POST",{expected_revision:item.revision,decision});
    clearRaw();if(token!==generation||!hasView())return;activeCase=caseMetadata(result);await refresh();toast(tr("feedbackRecorded"));
  }
  async function revokeCase(){
    if(!activeCase||!window.confirm(tr("feedbackRevokeConfirm")))return;
    const token=generation,item=activeCase;
    const result=await api(route("cases",item.id)+"/revoke","POST",{expected_revision:item.revision});
    clearRaw();selected.delete(item.id);if(token!==generation||!hasView())return;activeCase=caseMetadata(result);await refresh();toast(tr("feedbackRecorded"));
  }
  async function freezeSnapshot(){
    const token=generation,body={split,case_ids:[...selected]};const json=$("feedback-snapshot-policy").value.trim();if(json){body.policy=parseJson(json);validateSemanticModel(body.policy?.semantic_model);}
    const result=await api("/feedback/snapshots","POST",body);if(token!==generation||!hasView())return;
    selected.clear();$("feedback-snapshot-policy").value="";snapshotPage=0;resetSelectedSnapshot();activeSnapshot=result;await refresh();toast(tr("feedbackRecorded"));
  }
  async function openSnapshot(id){
    resetSelectedSnapshot();const token=generation;const result=await api(route("snapshots",id));if(token!==generation||!hasView()||result.split!==split)return;
    activeSnapshot=result;renderSnapshots();await refreshRuns();renderControls();
  }
  async function evaluateSnapshot(){
    if(!activeSnapshot?.available)return;
    if(split==="holdout"&&!window.confirm(tr("feedbackEvaluateConfirm")))return;
    const id=activeSnapshot.id,token=generation;
    const result=await api(route("snapshots",id)+"/evaluate","POST",{});if(token!==generation||!hasView()||activeSnapshot?.id!==id)return;
    activeRun=result;comparison=null;runPage=0;await refresh();renderReport();renderComparison();$("feedback-report-panel").scrollIntoView({block:"start",behavior:"smooth"});
  }
  async function exportCorpus(){
    if(!activeSnapshot?.available||!window.confirm(tr("feedbackExportConfirm")))return;
    const id=activeSnapshot.id,token=generation;const result=await api(route("snapshots",id)+"/export","POST",{include_text:true});
    if(token!==generation||!hasView())return;download(result,"forgedan-corpus-"+id);await refresh();
  }
  async function importRun(){
    if(!activeSnapshot?.available)return;const file=$("feedback-import-file").files?.[0];if(!file||file.size>2*1024*1024)throw new Error(tr("formError"));
    if(split==="holdout"&&!window.confirm(tr("feedbackEvaluateConfirm")))return;
    const id=activeSnapshot.id,token=generation;const report=parseJson(await file.text());
    if(token!==generation||!hasView()||activeSnapshot?.id!==id)return;
    const result=await api(route("snapshots",id)+"/import-run","POST",{report});$("feedback-import-file").value="";
    if(token!==generation||!hasView()||activeSnapshot?.id!==id)return;
    activeRun=result;comparison=null;runPage=0;await refresh();renderReport();renderComparison();toast(tr("feedbackRecorded"));
  }
  async function openRun(id){
    if(!activeSnapshot)return;const token=generation,snapshotId=activeSnapshot.id;const result=await api(route("snapshots",snapshotId)+"/runs/"+encodeURIComponent(id));
    if(token!==generation||!hasView()||activeSnapshot?.id!==snapshotId)return;
    activeRun=result;renderRuns();renderReport();$("feedback-report-panel").scrollIntoView({block:"start",behavior:"smooth"});
  }
  async function compareRuns(){
    const baseline=$("feedback-baseline").value,candidate=$("feedback-candidate").value;if(!activeSnapshot||!baseline||!candidate||baseline===candidate)throw new Error(tr("noSelection"));
    const limits={};for(const key of Object.keys(thresholds)){const input=$("feedback-threshold-"+key);if(!input.checkValidity())throw new Error(tr("formError"));limits[key]=input.valueAsNumber;}
    const snapshotId=activeSnapshot.id,token=generation;const result=await api(route("snapshots",snapshotId)+"/compare","POST",{baseline_id:baseline,candidate_id:candidate,thresholds:limits});
    if(token!==generation||!hasView()||activeSnapshot?.id!==snapshotId)return;comparison=result;renderComparison();$("feedback-comparison-panel").scrollIntoView({block:"start",behavior:"smooth"});
  }
  function loadExample(){
    if(activeCase)return;clearForm();const email="fixture-"+crypto.randomUUID().slice(0,8)+"@example.invalid";
    $("feedback-text").value="Synthetic record: contact email "+email+".";$("feedback-language").value="en-US";$("feedback-literals").value=email;$("feedback-kind-fields").querySelector('[value="email"]').checked=true;renderConsent();toast(tr("demoLoaded"));
  }
  function appendIntegrationEndpoints(){
    const table=$("api-body");if(!table)return;const existing=new Set([...table.querySelectorAll("tr")].map(item=>item.children[1]?.textContent));
    for(const [method,path,label] of [["GET / POST","/api/v1/feedback/cases","feedbackQueue"],["POST","/api/v1/feedback/cases/batch","feedbackBatchImport"],["GET / PUT","/api/v1/feedback/cases/{id}","feedbackCaseDetails"],["POST","/api/v1/feedback/cases/{id}/reveal","feedbackReveal"],["POST","/api/v1/feedback/cases/{id}/review","feedbackApprove"],["POST","/api/v1/feedback/cases/{id}/revoke","vaultRevoke"],["GET / POST","/api/v1/feedback/snapshots","feedbackSnapshots"],["POST","/api/v1/feedback/snapshots/{id}/evaluate","feedbackEvaluate"],["POST","/api/v1/feedback/snapshots/{id}/export","feedbackExportCorpus"],["GET","/api/v1/feedback/snapshots/{id}/runs","feedbackRuns"],["POST","/api/v1/feedback/snapshots/{id}/import-run","feedbackImportReport"],["POST","/api/v1/feedback/snapshots/{id}/compare","feedbackCompare"]])if(!existing.has(path))table.append(row([method,path,tr(label)]));
  }
  function localize(){document.querySelectorAll('#view-feedback [data-i18n],[data-i18n="feedback"]').forEach(el=>el.textContent=tr(el.dataset.i18n));if(hasView())$("breadcrumb").textContent=tr("feedback");rerender();appendIntegrationEndpoints();}
  function navigation(){
    if(location.hash==="#feedback"){if(!working)perform(refresh);}
    else{generation++;clearRaw();clearBatch();$("feedback-snapshot-policy").value="";$("feedback-import-file").value="";renderEditor();}
  }
  buildKinds();buildThresholds();$("feedback-text").maxLength=4096;
  $("feedback-refresh").addEventListener("click",()=>perform(refresh));
  $("feedback-development").addEventListener("click",()=>switchSplit("development"));$("feedback-holdout").addEventListener("click",()=>switchSplit("holdout"));$("feedback-new").addEventListener("click",newCase);
  $("feedback-clear-selection").addEventListener("click",()=>{selected.clear();renderCases();});
  $("feedback-freeze").addEventListener("click",()=>perform(freezeSnapshot));
  $("feedback-reveal").addEventListener("click",()=>perform(revealCase));$("feedback-hide-text").addEventListener("click",()=>{clearRaw();renderEditor();});
  $("feedback-approve").addEventListener("click",()=>perform(()=>reviewCase("approve")));$("feedback-reject").addEventListener("click",()=>perform(()=>reviewCase("reject")));$("feedback-revoke").addEventListener("click",()=>perform(revokeCase));
  $("feedback-provenance").addEventListener("change",renderConsent);$("feedback-demo").addEventListener("click",loadExample);
  $("feedback-case-form").addEventListener("submit",event=>{event.preventDefault();perform(saveSample);});
  $("feedback-batch-file").addEventListener("change",renderControls);$("feedback-batch-consent").addEventListener("change",renderControls);$("feedback-batch-submit").addEventListener("click",()=>perform(submitBatch));
  $("feedback-cases-prev").addEventListener("click",()=>{if(casePage&&!working){casePage--;perform(refresh);}});$("feedback-cases-next").addEventListener("click",()=>{if(!working){casePage++;perform(refresh);}});
  $("feedback-snapshots-prev").addEventListener("click",()=>{if(snapshotPage&&!working){snapshotPage--;perform(refresh);}});$("feedback-snapshots-next").addEventListener("click",()=>{if(!working){snapshotPage++;perform(refresh);}});
  $("feedback-runs-prev").addEventListener("click",()=>{if(runPage&&!working){runPage--;perform(refreshRuns);}});$("feedback-runs-next").addEventListener("click",()=>{if(!working){runPage++;perform(refreshRuns);}});
  $("feedback-evaluate").addEventListener("click",()=>perform(evaluateSnapshot));$("feedback-export-corpus").addEventListener("click",()=>perform(exportCorpus));
  $("feedback-import-file").addEventListener("change",renderControls);$("feedback-import-run").addEventListener("click",()=>perform(importRun));
  $("feedback-baseline").addEventListener("change",renderControls);$("feedback-candidate").addEventListener("change",renderControls);$("feedback-compare-form").addEventListener("submit",event=>{event.preventDefault();perform(compareRuns);});
  $("feedback-download-report").addEventListener("click",()=>download(activeRun?.report,"forgedan-quality-"+(activeRun?.id||"report")));$("feedback-download-comparison").addEventListener("click",()=>download(comparison,"forgedan-quality-comparison"));
  window.addEventListener("forgedan:localechange",localize);window.addEventListener("hashchange",navigation);
  document.addEventListener("visibilitychange",()=>{if(document.hidden){generation++;clearRaw();clearBatch();$("feedback-snapshot-policy").value="";$("feedback-import-file").value="";renderEditor();}else if(hasView()&&!working)perform(refresh);});
  localize();navigation();
}
