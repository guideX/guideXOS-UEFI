[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$runtime = (Resolve-Path -LiteralPath $RuntimeRoot).Path
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
$sourceRoot = Join-Path $runtime 'src/coreclr/nativeaot/Runtime'
$source = Join-Path $sourceRoot 'windows/CoffNativeCodeManager.cpp'
$hash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
if ($hash -ne '867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5') {
    throw 'Unexpected COFF source'
}
$commands = Get-Content -Raw (Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release/compile_commands.json') | ConvertFrom-Json
$entry = @($commands | Where-Object { $_.file -like '*/RuntimeInstance.cpp' -and $_.output -like '*Runtime.WorkstationGC.dir*' })
if ($entry.Count -ne 1) { throw 'Expected one target compile command' }
$text = Get-Content -Raw -LiteralPath $source
$seam = 'extern "C"' + "`n" + 'bool RhRegisterOSModule'
$text = $text.Replace("`r`n", "`n")
$index = $text.IndexOf($seam, [StringComparison]::Ordinal)
if ($index -lt 0) { throw 'Registration seam absent' }
$body = $text.Substring(0, $index)
$include = '#include <windows.h>'
if (!$body.Contains($include)) { throw 'Windows include seam absent' }
$body = $body.Replace($include, "#define WCHAR GUIDEXOS_PROBE_WINDOWS_WCHAR`n$include`n#undef WCHAR")
$body += @'

#include "coff_registration_r28.h"
#include "coff_walk_r28.h"
guidexos::unwind::Status ProbeBoundedDisplay(
    const guidexos::unwind::ImageView& image,
    const guidexos::unwind::ExecutableCodeRange& code,
    const guidexos::unwind::StackView& stack, uint32_t functionRva,
    REGDISPLAY* display, bool gcOnly)
{
    return guidexos::coff28::UnwindDisplay(image, code, stack, functionRva, display, gcOnly);
}
guidexos::registration28::Owned* ProbePrepareCoff(
    guidexos::pe27::Image image, guidexos::registration25::Range managed,
    guidexos::registration25::Range unboxing, const uintptr_t* callbacks, size_t count)
{
    return guidexos::coff28::PrepareCoff(image, managed, unboxing, callbacks, count);
}
bool ProbePublishCoff(guidexos::registration28::Registry& registry,
                      guidexos::registration28::Owned*& state)
{
    return registry.Publish(state);
}
'@
New-Item -ItemType Directory -Path $out | Out-Null
$staged = Join-Path $out 'CoffNativeCodeManager.cpp'
[IO.File]::WriteAllText($staged, $body, [Text.UTF8Encoding]::new($false))
$command = $entry[0].command.Replace($entry[0].file.Replace('/','\'), $staged)
if ($command -eq $entry[0].command) { $command = $entry[0].command.Replace($entry[0].file, $staged) }
if (!$command.Contains($staged)) { throw 'Source substitution failed' }
$command = [regex]::Replace($command, '/Fo\S+', ('/Fo"' + (Join-Path $out 'CoffNativeCodeManager.obj') + '"'))
$command = [regex]::Replace($command, '/Fd\S+', ('/Fd"' + (Join-Path $out 'CoffNativeCodeManager.pdb') + '"'))
$command += ' /std:c++17 /D_HAS_STD_BYTE=0 /I"' + $sourceRoot + '" /I"' + (Join-Path $sourceRoot 'windows') + '" /I"' + $PSScriptRoot + '"'
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$batch = Join-Path $out 'compile.cmd'
@('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('cd /d "' + $out + '"'), $command, 'exit /b %errorlevel%') | Set-Content -Encoding ASCII $batch
$ErrorActionPreference = 'Continue'
& cmd.exe /d /s /c ('"' + $batch + '"') *> (Join-Path $out 'compile.log')
$code = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
$obj = Join-Path $out 'CoffNativeCodeManager.obj'
[ordered]@{ compileExit = $code; sourceSha256 = $hash; objectProduced = (Test-Path $obj)
    objectSha256 = $(if (Test-Path $obj) { (Get-FileHash $obj -Algorithm SHA256).Hash })
    registrationEnabled = $false; managerPublished = $false } |
    ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $out 'probe.json')
if ($code) { throw "Target compile failed ($code)" }
