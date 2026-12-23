[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$runtime = (Resolve-Path -LiteralPath $RuntimeRoot).Path
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$identities = Get-Content -Raw (Join-Path $root 'docs/evidence/R27/identities.json') | ConvertFrom-Json
$relative = 'src/coreclr/nativeaot/Runtime'
$copy = Join-Path $out 'source-copy'
$runtimeCopy = Join-Path $copy $relative
New-Item -ItemType Directory -Path (Join-Path $runtimeCopy 'guidexos') -Force | Out-Null
$files = @{}
foreach ($entry in $identities.stagedRuntimeFiles.PSObject.Properties) {
    $source = Join-Path (Join-Path $runtime $relative) $entry.Name
    if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Source identity mismatch: $($entry.Name)"
    }
    $destination = Join-Path $runtimeCopy $entry.Name
    Copy-Item -LiteralPath $source -Destination $destination
    $files["$relative/$($entry.Name)"] = $entry.Value
}
$record = Join-Path $out 'copy-record.json'
@{ clone=$copy; files=$files } | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 $record
& python (Join-Path $PSScriptRoot 'stage_owned_runtime_r28.py') --clone $copy --stage-record $record --output-record (Join-Path $out 'owned-record.json')
if ($LASTEXITCODE) { throw 'Source staging failed' }
$commands = Get-Content -Raw (Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release/compile_commands.json') | ConvertFrom-Json
$entry = @($commands | Where-Object { $_.file -like '*/RuntimeInstance.cpp' -and $_.output -like '*Runtime.WorkstationGC.dir*' })
if ($entry.Count -ne 1) { throw 'Expected one target compile command' }
$staged = Join-Path $runtimeCopy 'RuntimeInstance.cpp'
$command = $entry[0].command.Replace($entry[0].file.Replace('/','\'), $staged)
if ($command -eq $entry[0].command) { $command = $entry[0].command.Replace($entry[0].file, $staged) }
if (!$command.Contains($staged)) { throw 'Source substitution failed' }
$command = [regex]::Replace($command, '/Fo\S+', ('/Fo"' + (Join-Path $out 'RuntimeInstance.obj') + '"'))
$command = [regex]::Replace($command, '/Fd\S+', ('/Fd"' + (Join-Path $out 'RuntimeInstance.pdb') + '"'))
$command += ' /I"' + (Join-Path $runtime $relative) + '"'
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$batch = Join-Path $out 'compile.cmd'
@('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('cd /d "' + $out + '"'), $command, 'exit /b %errorlevel%') | Set-Content -Encoding ASCII $batch
$ErrorActionPreference = 'Continue'
& cmd.exe /d /s /c ('"' + $batch + '"') *> (Join-Path $out 'compile.log')
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
if ($code) { throw "Target compilation failed ($code)" }
