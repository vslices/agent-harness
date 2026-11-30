#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Principal,
    [Parameter(Mandatory)][string]$Research,
    [Parameter(Mandatory)][string]$Extract,
    [string]$Endpoint = 'http://127.0.0.1:11434/v1',
    [ValidateRange(1,3600)][int]$Seconds=180,
    [ValidateRange(1,10000)][int]$Requests=16,
    [ValidateRange(1,10000000)][int]$Tokens=16000,
    [ValidateRange(0,10000)][int]$Delegations=4,
    [ValidateSet('operational','behavioral','full')][string]$Capture='operational',
    [switch]$WithAspire
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime=Join-Path $root 'runtime'
$exe=Join-Path $root 'artifacts/chat/IronPrompt.exe'
if (!$IsWindows -or !(Test-Path $exe)) { throw 'Prepare the Windows NativeAOT composition first.' }
if (!$WithAspire) {
    & (Join-Path $root 'ui/scripts/Start-HarnessChat.ps1') -HarnessRoot $runtime -Executable $exe -Principal $Principal -Research $Research -Extract $Extract -Endpoint $Endpoint -Seconds $Seconds -Requests $Requests -Tokens $Tokens -Delegations $Delegations -Capture $Capture
    return
}
$vars=@{COMPOSITION_ROOT=$root; MODE='desktop'; PRINCIPAL=$Principal; RESEARCH=$Research; EXTRACT=$Extract; ENDPOINT=$Endpoint; SECONDS="$Seconds"; REQUESTS="$Requests"; TOKENS="$Tokens"; DELEGATIONS="$Delegations"; CAPTURE=$Capture}
$previous=@{}
try {
    foreach ($key in $vars.Keys) {
        $name="AH_$key"
        $previous[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
        [Environment]::SetEnvironmentVariable($name,$vars[$key],'Process')
    }
    $appHost = Join-Path $root 'AppHost/bin/Release/net10.0/AppHost.dll'
    if (!(Test-Path $appHost)) { throw 'Prepare with -WithAspire first.' }
    & dotnet $appHost
    if ($LASTEXITCODE -ne 0) { throw "AppHost failed ($LASTEXITCODE)" }
}
finally {
    foreach ($name in $previous.Keys) { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
}
