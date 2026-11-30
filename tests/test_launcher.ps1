#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$launcher = Join-Path $root 'scripts/harness.ps1'
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('harness launcher smoke ' + [guid]::NewGuid().ToString())
$null = New-Item -ItemType Directory $tmp
$previousPythonPath = $env:PYTHONPATH
$previousNoUserSite = $env:PYTHONNOUSERSITE
Push-Location $root
try {
    $corpus = Join-Path $tmp 'development corpus.json'
    $results = Join-Path $tmp 'results.jsonl'
    $reportJson = Join-Path $tmp 'report output.json'
    $reportMd = Join-Path $tmp 'report output.md'
    & $launcher -Action Corpus -Split development -Corpus $corpus
    $cases = @(Get-Content $corpus -Raw | ConvertFrom-Json)
    if ($cases.Count -ne 36) { throw 'Unexpected generated case count' }
    if (@($cases | Where-Object { $_.split -ne 'development' }).Count -ne 0) {
        throw 'Unexpected corpus split'
    }
    $hash = (Get-FileHash -Algorithm SHA256 $corpus).Hash
    $refused = $false
    try { & $launcher -Action Corpus -Split evaluation -Corpus $corpus }
    catch { $refused = $true }
    if (-not $refused -or (Get-FileHash -Algorithm SHA256 $corpus).Hash -ne $hash) {
        throw 'Existing corpus was not preserved'
    }

    $env:PYTHONPATH = $root
    $env:PYTHONNOUSERSITE = '1'
    $behaviorTrace = Join-Path $tmp 'synthetic trace.behavior.jsonl'
    $manifest = (& uv run --no-project --python 3.12 python tests/launcher_fixture.py $corpus $results $behaviorTrace | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $manifest)) { throw 'Could not create report fixture' }
    & $launcher -Action Report -Manifest $manifest -Results $results -Corpus $corpus -ReportJson $reportJson -ReportMarkdown $reportMd
    $report = Get-Content $reportJson -Raw | ConvertFrom-Json
    if ($report.evidence_kind -ne 'scripted-test' -or $report.coverage.planned -ne 2 -or
        $report.coverage.observed -ne 0 -or $report.coverage.missing -ne 2) {
        throw 'Unexpected manifest-only report coverage'
    }
    if (-not ((Get-Content $reportMd -Raw).Contains('0/2 trials'))) { throw 'Markdown coverage missing' }
    Write-Host 'PowerShell Corpus and Report actions passed, including paths with spaces and no-overwrite.'
    $replayOut = Join-Path $tmp 'replay output.json'
    $eventOut = Join-Path $tmp 'event output.json'
    $behaviorOut = Join-Path $tmp 'behavior output.json'
    $traceHash = (Get-FileHash -Algorithm SHA256 $behaviorTrace).Hash.ToLowerInvariant()
    & $launcher -Action Replay -BehaviorTrace $behaviorTrace -TraceHash $traceHash -ReportJson $replayOut
    $replay = Get-Content $replayOut -Raw | ConvertFrom-Json
    if (-not $replay.complete -or -not $replay.hash_verified -or $replay.by_role[0].model_responses -ne 1) {
        throw 'Unexpected replay summary'
    }
    if ((Get-Content $replayOut -Raw).Contains('Synthetic answer')) { throw 'Default replay exposed content' }
    & $launcher -Action Replay -BehaviorTrace $behaviorTrace -Sequence 4 -ReportJson $eventOut
    $event = Get-Content $eventOut -Raw | ConvertFrom-Json
    if ($event.kind -ne 'model_response' -or $event.data.message.parts[0].content -ne 'Synthetic answer') {
        throw 'Replay did not select exact event'
    }
    & $launcher -Action BehaviorReport -Manifest $manifest -Results $results -Corpus $corpus -ReportJson $behaviorOut
    $behavior = Get-Content $behaviorOut -Raw | ConvertFrom-Json
    if ($behavior.coverage.planned -ne 2 -or $behavior.coverage.observed -ne 0 -or
        $behavior.evidence_kind -ne 'scripted-test') { throw 'Unexpected behavioral coverage' }
    Write-Host 'PowerShell Replay and BehaviorReport actions passed, with hash and exact event inspection.'
}
finally {
    $env:PYTHONPATH = $previousPythonPath
    $env:PYTHONNOUSERSITE = $previousNoUserSite
    Pop-Location
    # Only clean the temporary directory created by this test.
    Remove-Item -LiteralPath $tmp -Recurse -Force
}
