[CmdletBinding()]
param(
    [string]$BuildRoot = '',
    [string]$OutputRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ([string]::IsNullOrWhiteSpace($BuildRoot)) { $BuildRoot = Join-Path $root 'out\recovery4r5\qualification-build3\phase26-runtime-pack\_phase26-build' }
if ([string]::IsNullOrWhiteSpace($OutputRoot)) { $OutputRoot = Join-Path $root 'out\recovery4r5\qualification-report\pal-shim-host-test' }
$BuildRoot = (Resolve-Path -LiteralPath $BuildRoot).Path
$OutputRoot = [IO.Path]::GetFullPath($OutputRoot)
$expectedOutputParent = [IO.Path]::GetFullPath((Join-Path $root 'out\recovery4r5'))
if (-not $OutputRoot.StartsWith($expectedOutputParent + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Host-test output must be below $expectedOutputParent."
}
if (Test-Path -LiteralPath $OutputRoot) { throw "Refusing to replace existing host-test output: $OutputRoot" }

$buildRecord = Join-Path (Split-Path -Parent (Split-Path -Parent $BuildRoot)) 'managed-proof\phase26-managed-proof-build.json'
$shimObject = Join-Path $BuildRoot 'guidexos_link_shim.obj'
$palObject = Join-Path $BuildRoot 'guidexos_nativeaot_pal_contract.obj'
$syscallObject = Join-Path $BuildRoot 'guidexos_phase26_syscall.obj'
$testSource = Join-Path $root 'Tests\Phase26\pal_shim_host_test.cpp'
foreach ($path in @($buildRecord, $shimObject, $palObject, $syscallObject, $testSource)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Hosted PAL test input is absent: $path" }
}
$record = Get-Content -LiteralPath $buildRecord -Raw | ConvertFrom-Json
foreach ($pair in @(
    @($shimObject, [string]$record.shimObject.sha256),
    @($palObject, [string]$record.palObject.sha256),
    @($syscallObject, [string]$record.syscallObject.sha256)
)) {
    $actual = (Get-FileHash -LiteralPath $pair[0] -Algorithm SHA256).Hash.ToUpperInvariant()
    if ($actual -ne $pair[1].ToUpperInvariant()) { throw "Hosted PAL test object identity mismatch: $($pair[0])" }
}

. (Join-Path $root 'Tools\Find-VcVars64.ps1')
$vcvars = Find-VcVars64 $null
if (-not $vcvars) { throw 'No Visual Studio x64 compiler environment was found.' }
$vsRoot = (Resolve-Path -LiteralPath (Join-Path (Split-Path -Parent $vcvars) '..\..\..')).Path
$compilerRoot = Join-Path $vsRoot 'VC\Tools\MSVC'
$compiler = Get-ChildItem -LiteralPath $compilerRoot -Filter cl.exe -File -Recurse |
    Where-Object { $_.FullName -match '\\Hostx64\\x64\\cl\.exe$' } |
    Sort-Object FullName -Descending | Select-Object -First 1
if ($null -eq $compiler) { throw 'No MSVC x64 compiler was found under the selected Visual Studio installation.' }
$sdkRoot = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\Include'
$sdk = Get-ChildItem -LiteralPath $sdkRoot -Directory |
    Where-Object {
        (Test-Path -LiteralPath (Join-Path $_.FullName 'ucrt\crtdbg.h')) -and
        (Test-Path -LiteralPath (Join-Path $_.FullName 'um\windows.h'))
    } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if ($null -eq $sdk) { throw 'No complete Windows SDK was found.' }

New-Item -ItemType Directory -Path $OutputRoot | Out-Null
$testObject = Join-Path $OutputRoot 'pal_shim_host_test.obj'
$testImage = Join-Path $OutputRoot 'pal_shim_host_test.exe'
$batch = Join-Path $OutputRoot 'build-and-run.cmd'
$testLog = Join-Path $OutputRoot 'test.log'
$lines = @(
    '@echo off',
    ('call "' + $vcvars + '" ' + $sdk.Name + ' >nul'),
    'if errorlevel 1 exit /b %errorlevel%',
    'set "VisualStudioVersion=17.0"',
    'set "SkipVCEnvInit=1"',
    ('"' + $compiler.FullName + '" /nologo /c /O2 /GS- /GR- /EHs-c- /Zl /Fo"' + $testObject + '" "' + $testSource + '"'),
    'if errorlevel 1 exit /b %errorlevel%',
    ('"' + $compiler.FullName + '" /nologo /O2 /GS- /GR- /EHs-c- /Zl /Fe"' + $testImage + '" "' + $testObject + '" "' + $shimObject + '" "' + $palObject + '" "' + $syscallObject + '" /link /NODEFAULTLIB /ENTRY:mainCRTStartup /SUBSYSTEM:CONSOLE /OPT:REF kernel32.lib'),
    'if errorlevel 1 exit /b %errorlevel%',
    ('"' + $testImage + '"'),
    'exit /b %errorlevel%'
)
[IO.File]::WriteAllText($batch, ($lines -join "`r`n") + "`r`n", [Text.UTF8Encoding]::new($false))
$cmd = Join-Path ([Environment]::GetFolderPath('Windows')) 'System32\cmd.exe'
& $cmd /d /s /c ('"' + $batch + '"') *> $testLog
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) { Get-Content -LiteralPath $testLog -Tail 100; throw "Hosted PAL shim test failed: $exitCode" }
$testRecord = [ordered]@{
    schema = 'APP_MODEL_RECOVERY4R5_PHASE26_PAL_HOST_TEST/v1'
    testSourceSha256 = (Get-FileHash -LiteralPath $testSource -Algorithm SHA256).Hash.ToUpperInvariant()
    shimObjectSha256 = (Get-FileHash -LiteralPath $shimObject -Algorithm SHA256).Hash.ToUpperInvariant()
    palObjectSha256 = (Get-FileHash -LiteralPath $palObject -Algorithm SHA256).Hash.ToUpperInvariant()
    syscallObjectSha256 = (Get-FileHash -LiteralPath $syscallObject -Algorithm SHA256).Hash.ToUpperInvariant()
    compiler = $compiler.FullName
    compilerVersion = $compiler.VersionInfo.ProductVersion
    windowsSdk = $sdk.Name
    testImage = $testImage
    testImageSha256 = (Get-FileHash -LiteralPath $testImage -Algorithm SHA256).Hash.ToUpperInvariant()
    testLogSha256 = (Get-FileHash -LiteralPath $testLog -Algorithm SHA256).Hash.ToUpperInvariant()
    exitCode = $exitCode
    checks = @('known PAL symbol', 'missing symbol returns null', 'null name returns null', 'repeated resolution is stable', 'module argument is ignored by the target name resolver')
    dynamicCoreLibResolverExecution = $false
}
$testRecord | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutputRoot 'host-test.json') -Encoding UTF8
$testRecord | ConvertTo-Json -Depth 5
