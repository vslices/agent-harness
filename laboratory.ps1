#Requires -Version 7.0
[CmdletBinding()]
param(
    [string[]]$Domain = @('community-campaign','resource-booking','insurance-claims'),
    [ValidateSet('Both','Q8','Full')][string]$Precision = 'Both',
    [ValidateRange(1,1000)][int]$Attempts = 5,
    [ValidateSet(1,2,3,5,7,11)][int[]]$Segments = @(1,2,3,5,7,11),
    [string]$RunId = 'astra-direct-v1',
    [string]$Results = 'results/knowledge-extraction-astra',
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
$bootstrap = @'
import importlib.util
import sys
from pathlib import Path
runner = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location('astra_lab_runner', runner)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
for precision, tag in [('Q8', 'qwen3.5-wsp:0.8b-q8_0'), ('Full', 'qwen3.5-wsp:0.8b-bf16')]:
    original = module.MODELS[precision]
    module.MODELS[precision] = (original[0], tag, original[2])
sys.argv = [str(runner), *sys.argv[2:]]
module.main()
'@
if (-not (Test-Path $runner)) { throw "Missing runner: $runner" }
$arguments = @($runner, '--domain') + $Domain + @('--precision',$Precision,'--attempts',"$Attempts",'--segments') + @($Segments | ForEach-Object { "$_" }) + @('--model-sizes') + @('0.8b') + @('--results',$Results,'--direct-output',$DirectOutput,'--seconds',"$Seconds",'--context',"$Context",'--output-tokens',"$OutputTokens")
if ($RunId) { $arguments += @('--run-id',$RunId) }
if ($HostNotes) { $arguments += @('--host-notes',$HostNotes) }
if ($Resume) { $arguments += '--resume' }
if ($ListDomains) { $arguments += '--list-domains' }
if ($Verify) { $arguments += '--verify' }
if ($Plan) { $arguments += '--plan' }
& python -c $bootstrap @arguments
if ($LASTEXITCODE -ne 0) { throw "Laboratory exited with code $LASTEXITCODE" }
