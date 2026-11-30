param([ValidateSet("Q8","Full","Both")][string]$Precision="Both")
$ErrorActionPreference="Stop"
$datasetPath=Join-Path $PSScriptRoot "../datasets/008-semantic-relation.json"
$tasks=Get-Content -Raw $datasetPath | ConvertFrom-Json
$groups=@{Q8=@("qwen3.5:2b-q8_0","qwen3.5:0.8b-q8_0","qwen3:0.6b-q8_0"); Full=@("qwen3.5:2b-bf16","qwen3.5:0.8b-bf16","qwen3:0.6b-fp16")}
$selected=if($Precision -eq "Both"){@("Q8","Full")}else{@($Precision)}
$labels=@("Equivalent","Stronger","Weaker","Contradiction","Incomparable","Uncertain")
$system=@"
Compare original A with candidate B as logical constraints on the same possible states. Assume no extra domain rules, and allow empty collections unless forbidden. Roles and states need not be populated. Equivalent: same satisfying states. Stronger: B implies A but A does not imply B. Weaker: A implies B but B does not imply A. Contradiction: no state satisfies both. Incomparable: neither implies the other and at least one state satisfies both. Uncertain: insufficient information. Treat explicit existential claims as requiring a witness. Classify the relation of B to A. Explain the decisive logical difference in at most two sentences. Do not assume the original is true in all states.
"@
$schema=@{type="object";properties=@{relation=@{type="string";enum=$labels};reason=@{type="string"}};required=@("relation","reason");additionalProperties=$false}
$out=Join-Path (Get-Location) ("experiment-008-"+$Precision+"-"+(Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $out | Out-Null
$version=Invoke-RestMethod http://127.0.0.1:11434/api/version
$models=foreach($g in $selected){foreach($m in $groups[$g]){
$info=Invoke-RestMethod http://127.0.0.1:11434/api/show -Method Post -ContentType "application/json" -Body (@{model=$m}|ConvertTo-Json)
[pscustomobject]@{model=$m;details=$info.details;template=$info.template;parameters=$info.parameters}
}}
$meta=@{experiment="008";datasetHash=(Get-FileHash $datasetPath -Algorithm SHA256).Hash;tasks=$tasks;system=$system;schema=$schema;models=$models;version=$version.version;temperature=0.2;seeds=@(42,43,44);context=4096;maxOutput=256;think=$false}
$meta|ConvertTo-Json -Depth 30|Set-Content -Encoding utf8 (Join-Path $out "metadata.json")
$rows=@()
foreach($g in $selected){foreach($m in $groups[$g]){foreach($seed in @(42,43,44)){foreach($t in $tasks){
$body=@{model=$m;stream=$false;think=$false;keep_alive="30m";messages=@(@{role="system";content=$system},@{role="user";content=("A: "+$t.original+"`nB: "+$t.candidate)});format=$schema;options=@{temperature=0.2;seed=$seed;num_ctx=4096;num_predict=256}}|ConvertTo-Json -Depth 20
$row=[ordered]@{precision=$g;model=$m;seed=$seed;task=$t.id;expected=$t.expected;actual=$null;valid=$false;correct=$false;response=$null;actualModel=$null;seconds=$null;loadSeconds=$null;promptTokens=$null;outputTokens=$null;doneReason=$null;error=$null}
try{
$r=Invoke-RestMethod http://127.0.0.1:11434/api/chat -Method Post -ContentType "application/json" -Body $body -TimeoutSec 300
$row.response=$r.message.content;$row.actualModel=$r.model;$row.seconds=$r.total_duration/1e9;$row.loadSeconds=$r.load_duration/1e9;$row.promptTokens=$r.prompt_eval_count;$row.outputTokens=$r.eval_count;$row.doneReason=$r.done_reason
$p=$r.message.content|ConvertFrom-Json -ErrorAction Stop
$row.actual=$p.relation
$row.valid=($p -is [pscustomobject]) -and (@($p.PSObject.Properties.Name).Count -eq 2) -and ($labels -ccontains $p.relation) -and ($p.reason -is [string]) -and (-not [string]::IsNullOrWhiteSpace($p.reason)) -and ($r.done_reason -eq "stop")
$row.correct=$row.valid -and ($r.model -ceq $m) -and ($p.relation -ceq $t.expected)
}catch{$row.error="$_"}
$obj=[pscustomobject]$row
$rows+=$obj
$obj|ConvertTo-Json -Depth 20 -Compress|Add-Content -Encoding utf8 (Join-Path $out "results.jsonl")
Write-Host "$m seed=$seed $($t.id): $($row.actual) expected=$($t.expected) correct=$($row.correct)"
}}}}
$summary=foreach($m in ($rows.model|Select-Object -Unique)){
$a=@($rows|Where-Object model -eq $m)
$n=@($a|Where-Object correct).Count
[pscustomobject]@{Model=$m;Correct=$n;Total=$a.Count;Accuracy=100*$n/$a.Count;Valid=@($a|Where-Object valid).Count;Errors=@($a|Where-Object error).Count;Seconds=($a|Measure-Object seconds -Sum).Sum;OutputTokens=($a|Measure-Object outputTokens -Sum).Sum}
}
$summary|ConvertTo-Json -Depth 10|Set-Content -Encoding utf8 (Join-Path $out "summary.json")
$summary|Format-Table -AutoSize
Write-Host "Results: $out"
