#Requires -Version 7.0
param([ValidateSet('2b','0.8b','0.6b')][string[]]$Sizes=@('2b','0.8b','0.6b'))
$ErrorActionPreference='Stop'
$bases=@{'2b'='qwen3.5:2b-bf16';'0.8b'='qwen3.5:0.8b-bf16';'0.6b'='qwen3:0.6b-fp16'}
if ((Invoke-RestMethod 'http://127.0.0.1:11434/api/status').cloud.disabled -ne $true) { throw 'Disable Ollama cloud first' }
$installed=(Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models
foreach($size in $Sizes){
    $base=$bases[$size]
    if ($base -notin $installed.name){throw "Missing full precision base: $base"}
    $temp=New-TemporaryFile
    try {
        Set-Content -LiteralPath $temp.FullName -Value "FROM $base" -Encoding utf8
        foreach($q in @('q8_0','q6_K','q5_K_M','q4_K_M')){
            $tag="fidelity-qwen:$size-$($q.ToLowerInvariant())"
            if ($tag -in $installed.name){throw "Tag already exists: $tag. Inspect provenance; do not overwrite."}
            & ollama create $tag -f $temp.FullName --quantize $q
            if ($LASTEXITCODE -ne 0){throw "Quantization failed: $tag"}
        }
    } finally { Remove-Item -LiteralPath $temp.FullName }
}
