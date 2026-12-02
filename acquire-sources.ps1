#Requires -Version 7.0
[CmdletBinding()]
param(
    [string[]]$Domain = @('all'),
    [string]$Output = 'results/acquisition',
    [ValidateRange(0,10)][int]$MaxDocuments = 3,
    [switch]$Plan
)
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'laboratory/suites/vslices-knowledge-extraction/v1.1/acquisition/download.py'
$arguments = @($script,'--domain') + $Domain + @('--output',$Output,'--max-documents',"$MaxDocuments")
if ($Plan) { $arguments += '--plan' }
& python @arguments
if ($LASTEXITCODE -ne 0) { throw "Acquisition exited with code $LASTEXITCODE (a diagnostic ZIP may exist)" }
