[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$runtime = (Resolve-Path -LiteralPath $RuntimeRoot).Path
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
$sourceRoot = Join-Path $runtime 'src/coreclr/nativeaot/Runtime'
$source = Join-Path $sourceRoot 'windows/CoffNativeCodeManager.cpp'
if ((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne
    '867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5') {
    throw 'Unexpected COFF manager source'
}
$commands = Get-Content -Raw (Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release/compile_commands.json') | ConvertFrom-Json
$entry = @($commands | Where-Object { $_.file -like '*/RuntimeInstance.cpp' -and $_.output -like '*Runtime.WorkstationGC.dir*' })
if ($entry.Count -ne 1) { throw 'Expected one target compile command' }
New-Item -ItemType Directory -Path $out | Out-Null
$text = Get-Content -Raw -LiteralPath $source
$seam = 'extern "C"' + [Environment]::NewLine + 'bool RhRegisterOSModule'
if (!$text.Contains($seam)) {
    $seam = 'extern "C"' + "`n" + 'bool RhRegisterOSModule'
}
$index = $text.IndexOf($seam, [StringComparison]::Ordinal)
if ($index -lt 0) { throw 'Registration seam absent' }
# Compile the genuine manager for dependency discovery only. The upstream
# registration routine publishes in two steps and is deliberately excluded.
$staged = Join-Path $out 'CoffNativeCodeManager.cpp'
$body = $text.Substring(0, $index)
# The target defines its own WCHAR. Keep the Windows header's unused wide
# character typedef distinct while examining the remaining dependencies.
$include = '#include <windows.h>'
if (!$body.Contains($include)) { throw 'Windows include seam absent' }
$body = $body.Replace($include, "#define WCHAR GUIDEXOS_PROBE_WINDOWS_WCHAR`n$include`n#undef WCHAR")
$body += "`n#include `"coff_registration_r27.h`"`n"
[IO.File]::WriteAllText($staged, $body, [Text.UTF8Encoding]::new($false))
$command = $entry[0].command.Replace($entry[0].file.Replace('/','\'), $staged)
if ($command -eq $entry[0].command) { $command = $command.Replace($entry[0].file, $staged) }
if (!$command.Contains($staged)) { throw 'Source substitution failed' }
$command = [regex]::Replace($command, '/Fo\S+', ('/Fo"' + (Join-Path $out 'CoffNativeCodeManager.obj') + '"'))
$command = [regex]::Replace($command, '/Fd\S+', ('/Fd"' + (Join-Path $out 'CoffNativeCodeManager.pdb') + '"'))
$command += ' /I"' + $sourceRoot + '" /I"' + (Join-Path $sourceRoot 'windows') + '" /I"' + $PSScriptRoot + '"'
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$batch = Join-Path $out 'compile.cmd'
@('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('cd /d "' + $out + '"'), $command, 'exit /b %errorlevel%') | Set-Content -Encoding ASCII $batch
$ErrorActionPreference = 'Continue'
& cmd.exe /d /s /c ('"' + $batch + '"') 2>&1 | Tee-Object (Join-Path $out 'compile.log')
$exitCode = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
[ordered]@{ compileExit = $exitCode; sourceSha256 = (Get-FileHash $source -Algorithm SHA256).Hash
    objectProduced = (Test-Path (Join-Path $out 'CoffNativeCodeManager.obj'))
    upstreamRegistrationExcluded = $true; preparedFactoryIncluded = $true; targetQualified = $false } |
    ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $out 'probe.json')
