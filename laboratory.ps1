#Requires -Version 7.0
[CmdletBinding()]
param(
    [string[]]$Domain = @('community-campaign','resource-booking','insurance-claims'),
    [ValidateSet('Both','Q8','Full')][string]$Precision = 'Both',
    [ValidateRange(1,1000)][int]$Attempts = 5,
    [ValidateSet(1,2,3,5,7,11)][int[]]$Segments = @(1,2,3,5,7,11),
    [ValidateSet('2b','0.8b','0.6b')][string[]]$ModelSizes = @('2b','0.8b','0.6b'),
    [ValidateSet('Original','WSP','All')][string]$ModelVariant = 'Original',
    [string]$RunId,
    [string]$Results = 'results/knowledge-extraction',
    [string]$HostNotes = '',
    [switch]$Resume,
    [switch]$ListDomains,
    [switch]$Verify,
    [switch]$Plan,
    [ValidateSet('native','prompted')][string]$DirectOutput = 'native',
    [ValidateRange(1,86400)][int]$Seconds = 600,
    [ValidateRange(512,1048576)][int]$Context = 8192,
    [ValidateRange(1,1048576)][int]$OutputTokens = 3072
)
$ErrorActionPreference = 'Stop'
$runner = Join-Path $PSScriptRoot 'laboratory/suites/vslices-knowledge-extraction/run.py'
$arguments = @($runner, '--domain') + $Domain + @('--precision',$Precision,'--attempts',"$Attempts",'--segments') + @($Segments | ForEach-Object { "$_" }) + @('--model-sizes') + $ModelSizes + @('--model-variant',$ModelVariant,'--results',$Results,'--direct-output',$DirectOutput,'--seconds',"$Seconds",'--context',"$Context",'--output-tokens',"$OutputTokens")
if ($RunId) { $arguments += @('--run-id',$RunId) }
if ($HostNotes) { $arguments += @('--host-notes',$HostNotes) }
if ($Resume) { $arguments += '--resume' }
if ($ListDomains) { $arguments += '--list-domains' }
if ($Verify) { $arguments += '--verify' }
if ($Plan) { $arguments += '--plan' }
& python -c $bootstrap @arguments
if ($LASTEXITCODE -ne 0) { throw "Laboratory exited with code $LASTEXITCODE" }
