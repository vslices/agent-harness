#Requires -Version 7.0
[CmdletBinding()]
param([switch]$WithAspire, [switch]$ForE2E)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
function Checked([string]$program, [string[]]$arguments) {
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$program failed ($LASTEXITCODE)" }
}
Push-Location $root
try {
    if (!$IsWindows) { throw 'First target: Windows x64.' }
    $status = @(Checked git @('submodule', 'status', '--recursive'))
    if ($status.Count -ne 2 -or ($status | Where-Object { $_ -notmatch '^ [0-9a-f]{40} (runtime|ui)( |$)' })) {
        throw 'Initialize the two pinned submodules with git submodule update --init --recursive. Do not use --remote.'
    }
    foreach ($module in @('runtime','ui')) {
        if (Checked git @('-C', $module, 'status', '--porcelain', '--untracked-files=normal')) {
            throw "Dirty submodule: $module. Use a separate clean checkout."
        }
    }
    & (Join-Path $root 'runtime/scripts/harness.ps1') -Action Prepare
    Checked dotnet @('publish','ui/IronPrompt/IronPrompt.csproj','-c','Release','-r','win-x64','--self-contained','true','-o','artifacts/chat')
    if (!(Test-Path 'artifacts/chat/IronPrompt.exe') -or (Test-Path 'artifacts/chat/IronPrompt.dll')) {
        throw 'Expected a NativeAOT executable, not a managed entry assembly.'
    }
    if ($WithAspire -or $ForE2E) {
        Checked dotnet @('build','AppHost/AppHost.csproj','-c','Release')
    }
    if ($ForE2E) {
        Checked dotnet @('publish','ui/ProviderSmoke/ProviderSmoke.csproj','-c','Release','-r','win-x64','-o','artifacts/provider-smoke')
        Checked dotnet @('build','tests/DesktopFlow/DesktopFlow.csproj','-c','Release')
    }
}
finally { Pop-Location }
