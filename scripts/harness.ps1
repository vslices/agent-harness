#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('Prepare', 'Verify', 'Doctor', 'Chat', 'ChatBridge', 'Experiment', 'Corpus', 'Report', 'Replay', 'BehaviorReport', 'CounterfactualPlan', 'CounterfactualRun', 'CounterfactualInspect')]
    [string]$Action,
    [string]$ForkPath = 'vendor/tsdantic-ai',
    [string]$Endpoint = 'http://127.0.0.1:11434/v1',
    [string]$Principal = 'qwen3.5:9b',
    [string]$Research = 'qwen3.5:4b',
    [string]$Extract = 'qwen3.5:0.8b',
    [ValidateSet('native', 'prompted', 'tool')]
    [string]$WorkerOutput = 'native',
    [ValidateRange(1, 3600)][int]$Seconds = 180,
    [ValidateRange(1, 10000)][int]$Requests = 16,
    [ValidateRange(1, 10000000)][int]$Tokens = 16000,
    [ValidateRange(0, 10000)][int]$Delegations = 4,
    [ValidatePattern('^[A-F]+$')][string]$Groups = 'AF',
    [ValidateRange(1, 1000)][int]$Repetitions = 1,
    [int]$OrderSeed = 42,
    [string]$Corpus = 'experiments/corpus.json',
    [ValidateSet('development', 'evaluation')][string]$Split = 'development',
    [string]$Results,
    [string]$Manifest,
    [string]$ReportJson,
    [string]$ReportMarkdown,
    [string[]]$Case = @(),
    [ValidateSet('extraction', 'contradiction', 'feasibility', 'state')][string[]]$Family = @(),
    [ValidateSet('smoke', 'easy', 'medium', 'hard')][string[]]$Difficulty = @(),
    [string]$Prompt,
    [string]$Trace,
    [ValidateSet('operational', 'behavioral', 'full')][string]$Capture = 'operational',
    [string]$BehaviorDir = 'results/behavior',
    [string]$BehaviorTrace,
    [string]$TraceHash,
    [ValidateRange(0, 2147483647)][int]$Sequence = 0,
    [switch]$ShowContent,
    [ValidateRange(0.0, 2.0)][double]$Temperature = 0.0,
    [ValidateRange(0, 2147483647)][int]$Seed,
    [ValidateSet('default', 'off', 'on')][string]$Reasoning = 'default',
    [ValidateRange(1, 86400)][int]$KeepAliveSeconds,
    [ValidateRange(1, 10000000)][int]$ExpectedContextTokens,
    [ValidateRange(1, 10000000)][int]$PrincipalMaxTokens = 2048,
    [ValidateRange(1, 10000000)][int]$WorkerMaxTokens = 1024,
    [switch]$CaptureWire,
    [string]$Alternative,
    [string]$Hypothesis
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$previousPythonPath = $env:PYTHONPATH
$previousEnvironment = $env:UV_PROJECT_ENVIRONMENT
$previousNoUserSite = $env:PYTHONNOUSERSITE

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Program exited with code $LASTEXITCODE"
    }
}

function Absolute-Path([string]$Path) {
    if ([IO.Path]::IsPathRooted($Path)) {
        return [IO.Path]::GetFullPath($Path)
    }
    return [IO.Path]::GetFullPath((Join-Path $root $Path))
}

Push-Location $root
try {
    $null = Get-Command uv -ErrorAction Stop
    if ($Action -eq 'Corpus') {
        $env:PYTHONPATH = $root
        $env:PYTHONNOUSERSITE = '1'
        $target = if ($PSBoundParameters.ContainsKey('Corpus')) { Absolute-Path $Corpus } else {
            Absolute-Path ("results/corpus-$Split.json")
        }
        $null = New-Item -ItemType Directory -Force (Split-Path $target -Parent)
        Invoke-Checked uv @('run', '--no-project', '--python', '3.12', 'python', '-m',
            'agent_harness.benchmark', '--split', $Split, '--output', $target)
        return
    }
    if ($Action -eq 'Replay' -or $Action -eq 'BehaviorReport') {
        $env:PYTHONPATH = $root
        $env:PYTHONNOUSERSITE = '1'
        $arguments = @('run', '--no-project', '--python', '3.12', 'python', '-m')
        if ($Action -eq 'Replay') {
            if (-not $BehaviorTrace) { throw 'Replay requires -BehaviorTrace.' }
            $arguments += @('agent_harness.replay', '--trace', (Absolute-Path $BehaviorTrace))
            if ($TraceHash) { $arguments += @('--sha256', $TraceHash) }
            if ($Sequence -gt 0) { $arguments += @('--sequence', "$Sequence") }
            if ($ShowContent) { $arguments += '--show-content' }
        } else {
            if (-not $Manifest -or -not $Results) { throw 'BehaviorReport requires -Manifest and -Results.' }
            $arguments += @('agent_harness.behavior_report', '--manifest', (Absolute-Path $Manifest),
                '--results', (Absolute-Path $Results), '--corpus', (Absolute-Path $Corpus))
        }
        if ($ReportJson) {
            $target = Absolute-Path $ReportJson
            $null = New-Item -ItemType Directory -Force (Split-Path $target -Parent)
            $arguments += @('--json-out', $target)
        }
        Invoke-Checked uv $arguments
        return
    }
    if ($Action -eq 'CounterfactualPlan' -or $Action -eq 'CounterfactualInspect') {
        $env:PYTHONPATH = $root
        $env:PYTHONNOUSERSITE = '1'
        if (-not $Manifest) { throw 'Supply -Manifest as the immutable counterfactual plan path.' }
        $arguments = @('run', '--no-project', '--python', '3.12', 'python', '-m', 'agent_harness.counterfactual')
        if ($Action -eq 'CounterfactualPlan') {
            if (-not $BehaviorTrace -or -not $TraceHash -or -not $Sequence -or -not $Alternative -or -not $Hypothesis) {
                throw 'Plan requires BehaviorTrace, TraceHash, Sequence (accepted delegation_end), Alternative and Hypothesis.'
            }
            $target = Absolute-Path $Manifest
            $null = New-Item -ItemType Directory -Force (Split-Path $target -Parent)
            $arguments += @('plan', '--trace', (Absolute-Path $BehaviorTrace), '--trace-sha256', $TraceHash,
                '--delegation-sequence', "$Sequence", '--alternative', (Absolute-Path $Alternative),
                '--hypothesis', $Hypothesis, '--repetitions', "$Repetitions", '--order-seed', "$OrderSeed",
                '--seconds', "$Seconds", '--plan', $target)
        } else {
            if (-not $Results) { throw 'Inspect requires -Results.' }
            $arguments += @('inspect', '--plan', (Absolute-Path $Manifest), '--results', (Absolute-Path $Results))
        }
        Invoke-Checked uv $arguments
        return
    }
    if ($Action -eq 'Report') {
        if (-not $Manifest -or -not $Results) { throw 'Report requires -Manifest and -Results (plus -Corpus if not smoke).' }
        $env:PYTHONPATH = $root
        $env:PYTHONNOUSERSITE = '1'
        $arguments = @('run', '--no-project', '--python', '3.12', 'python', '-m', 'agent_harness.report',
            '--manifest', (Absolute-Path $Manifest), '--results', (Absolute-Path $Results),
            '--corpus', (Absolute-Path $Corpus))
        foreach ($output in @(@{Flag='--json-out'; Path=$ReportJson}, @{Flag='--markdown-out'; Path=$ReportMarkdown})) {
            if ($output.Path) {
                $target = Absolute-Path $output.Path
                $null = New-Item -ItemType Directory -Force (Split-Path $target -Parent)
                $arguments += @($output.Flag, $target)
            }
        }
        Invoke-Checked uv $arguments
        return
    }
    $null = Get-Command git -ErrorAction Stop
    $fork = Absolute-Path $ForkPath
    $pin = (Get-Content (Join-Path $root 'tsdantic-revision.txt') -Raw).Trim()
    if ($pin -notmatch '^[0-9a-f]{40}$') { throw 'Invalid TSdantic revision pin' }

    if (-not (Test-Path $fork)) {
        if ($Action -ne 'Prepare') { throw 'Missing pinned fork. Run -Action Prepare first.' }
        $null = New-Item -ItemType Directory -Force (Split-Path $fork -Parent)
        Invoke-Checked git @('clone', 'https://github.com/vslices/tsdantic-ai.git', $fork)
        Invoke-Checked git @('-C', $fork, 'checkout', '--detach', $pin)
    }
    # Never reset, clean, or switch an existing checkout automatically.
    $actual = (Invoke-Checked git @('-C', $fork, 'rev-parse', 'HEAD') | Out-String).Trim()
    if ($actual -ne $pin) { throw "Fork revision mismatch. Expected $pin. Use a separate clean checkout." }
    $dirty = (Invoke-Checked git @('-C', $fork, 'status', '--porcelain', '--untracked-files=normal') | Out-String).Trim()
    if ($dirty) { throw 'Fork checkout is dirty. Use a separate clean checkout.' }

    $env:PYTHONPATH = $root
    $env:UV_PROJECT_ENVIRONMENT = Join-Path $fork '.venv'
    $env:PYTHONNOUSERSITE = '1'
    $workspace = @('--project', $fork, '--python', '3.12', '--frozen', '--package', 'pydantic-ai-slim',
        '--no-default-groups', '--extra', 'jsonschema', '--extra', 'openai')
    $run = @('run') + $workspace
    $models = @('--endpoint', $Endpoint, '--principal', $Principal, '--research', $Research, '--extract', $Extract)
    $limits = @('--worker-output', $WorkerOutput, '--seconds', "$Seconds", '--requests', "$Requests",
        '--tokens', "$Tokens", '--delegations', "$Delegations")

    $inference = @('--temperature', $Temperature.ToString([Globalization.CultureInfo]::InvariantCulture),
        '--reasoning', $Reasoning, '--principal-max-tokens', "$PrincipalMaxTokens", '--worker-max-tokens', "$WorkerMaxTokens")
    if ($PSBoundParameters.ContainsKey('Seed')) { $inference += @('--seed', "$Seed") }
    if ($KeepAliveSeconds) { $inference += @('--keep-alive-seconds', "$KeepAliveSeconds") }
    if ($ExpectedContextTokens) { $inference += @('--expected-context-tokens', "$ExpectedContextTokens") }
    if ($CaptureWire) { $inference += '--capture-wire' }

    switch ($Action) {
        'Prepare' {
            Invoke-Checked uv (@('sync') + $workspace)
            Write-Host 'Pinned environment prepared. Start your own cloud-disabled Ollama server, then run Doctor.'
        }
        'Verify' {
            $testFiles = @('tests/test_chat_bridge.py', 'tests/test_runtime.py', 'tests/test_local_config.py', 'tests/test_lab.py',
                'tests/test_doctor.py', 'tests/test_inference_profile.py', 'tests/test_benchmark.py', 'tests/test_report.py', 'tests/test_behavior.py', 'tests/test_replay.py', 'tests/test_counterfactual.py', 'tests/test_provenance.py', 'tests/test_native_observation.py', 'tests/test_agents.py', 'tests/test_ollama_wire.py')
            Invoke-Checked uv ($run + @('--with', 'pytest==9.0.2', '--with', 'httpx==0.28.1',
                'python', '-m', 'pytest', '--noconftest', '-c', 'tests/pytest-native.ini',
                '-p', 'no:cacheprovider', '-q') + $testFiles)
        }
        'Doctor' {
            Invoke-Checked uv ($run + @('python', '-m', 'agent_harness.doctor') + $models)
        }
        { $_ -in 'Chat', 'ChatBridge' } {
            $arguments = $run + @('python', '-m', 'agent_harness.cli')  + $models + $limits + $inference +
                @('--capture', $Capture, '--behavior-dir', (Absolute-Path $BehaviorDir))
            if ($Action -eq 'ChatBridge') {
                if ($PSBoundParameters.ContainsKey('Prompt')) { throw 'ChatBridge does not accept -Prompt.' }
                $arguments += '--stdio-jsonl'
            } elseif ($PSBoundParameters.ContainsKey('Prompt')) { $arguments += @('--prompt', $Prompt) }
            if ($Trace) {
                $tracePath = Absolute-Path $Trace
                $null = New-Item -ItemType Directory -Force (Split-Path $tracePath -Parent)
                $arguments += @('--trace', $tracePath)
            }
            Invoke-Checked uv $arguments
        }
        'CounterfactualRun' {
            if (-not $Manifest -or -not $BehaviorTrace -or -not $Results) {
                throw 'Run requires -Manifest, -BehaviorTrace and new -Results path.'
            }
            $target = Absolute-Path $Results
            $null = New-Item -ItemType Directory -Force (Split-Path $target -Parent)
            Invoke-Checked uv ($run + @('python', '-m', 'agent_harness.counterfactual', 'run',
                '--plan', (Absolute-Path $Manifest), '--trace', (Absolute-Path $BehaviorTrace),
                '--results', $target, '--endpoint', $Endpoint))
        }
        'Experiment' {
            if ($Manifest -and -not $Results) { throw 'Resume requires the original -Results path.' }
            if (-not $Results) {
                $Results = 'results/smoke-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss-fff') + '.jsonl'
            }
            $resultPath = Absolute-Path $Results
            $null = New-Item -ItemType Directory -Force (Split-Path $resultPath -Parent)
            $arguments = $run + @('python', '-m', 'agent_harness.experiment')  + $models + $limits + $inference +
                @('--capture', $Capture) +
                @('--groups', $Groups, '--repetitions', "$Repetitions", '--order-seed', "$OrderSeed",
                  '--corpus', (Absolute-Path $Corpus), '--results', $resultPath)
            foreach ($id in $Case) { $arguments += @('--case', $id) }
            foreach ($item in $Family) { $arguments += @('--family', $item) }
            foreach ($item in $Difficulty) { $arguments += @('--difficulty', $item) }
            if ($Manifest) { $arguments += @('--resume-manifest', (Absolute-Path $Manifest)) }
            Invoke-Checked uv $arguments
        }
    }
}
finally {
    $env:PYTHONPATH = $previousPythonPath
    $env:UV_PROJECT_ENVIRONMENT = $previousEnvironment
    $env:PYTHONNOUSERSITE = $previousNoUserSite
    Pop-Location
}
