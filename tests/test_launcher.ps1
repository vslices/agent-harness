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
    $manifest = (& uv run --no-project --python 3.12 python tests/launcher_fixture.py $corpus $results | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $manifest)) { throw 'Could not create report fixture' }
    & $launcher -Action Report -Manifest $manifest -Results $results -Corpus $corpus -ReportJson $reportJson -ReportMarkdown $reportMd
    $report = Get-Content $reportJson -Raw | ConvertFrom-Json
    if ($report.evidence_kind -ne 'scripted-test' -or $report.coverage.planned -ne 2 -or
        $report.coverage.observed -ne 0 -or $report.coverage.missing -ne 2) {
        throw 'Unexpected manifest-only report coverage'
    }
    if (-not ((Get-Content $reportMd -Raw).Contains('0/2 trials'))) { throw 'Markdown coverage missing' }
    Write-Host 'PowerShell Corpus and Report actions passed, including paths with spaces and no-overwrite.'
}
finally {
    $env:PYTHONPATH = $previousPythonPath
    $env:PYTHONNOUSERSITE = $previousNoUserSite
    Pop-Location
    # Only clean the temporary directory created by this test.
    Remove-Item -LiteralPath $tmp -Recurse -Force
}
