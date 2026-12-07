[CmdletBinding()]
param(
    [string]$SourceCheckout = 'D:\dev\guideXOSUEFI_OPUS_XHCI_ISO1_MI8_SOURCE',
    [string]$ProbePath = (Join-Path $PSScriptRoot '..\..\out\iso1\input-v1.2\guideXOS-XhciProbe.efi'),
    [string]$LauncherPath = (Join-Path $PSScriptRoot '..\..\out\iso1\input-v1.2\BOOTX64-ISO1-v1.2.EFI'),
    [string]$GeneratedSourcePath = (Join-Path $PSScriptRoot '..\..\out\iso1\input-v1.2\iso1_probe_embedded-v1.2.c'),
    [string]$MetadataPath = (Join-Path $PSScriptRoot '..\..\out\iso1\input-v1.2\BOOTX64-ISO1-v1.2.EFI.build.json'),
    [string]$Compiler = 'C:\mingw64\bin\x86_64-w64-mingw32-gcc.exe',
    [string]$ExpectedSourceCommit = 'ff9b29bd42f50221c80157e914236e1dd22f4004',
    [string]$ExpectedSourceBranch = 'codex/mi8-xhci-source',
    [string]$ExpectedProbeSha256 = 'D5A3CA47FB250F4839B80CC01A559E7B29378082A3F058BC270C3863600D92E0'
)

$ErrorActionPreference = 'Stop'
$SourceCheckout = [System.IO.Path]::GetFullPath($SourceCheckout)
$ProbePath = [System.IO.Path]::GetFullPath($ProbePath)
$LauncherPath = [System.IO.Path]::GetFullPath($LauncherPath)
$GeneratedSourcePath = [System.IO.Path]::GetFullPath($GeneratedSourcePath)
$MetadataPath = [System.IO.Path]::GetFullPath($MetadataPath)
$Compiler = [System.IO.Path]::GetFullPath($Compiler)
$RepoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$LauncherSource = Join-Path $PSScriptRoot 'launcher.c'
$PeNormalizer = Join-Path $PSScriptRoot 'normalize_launcher_pe.py'
$EfiVerifier = Join-Path $RepoRoot 'Tools\XhciProbe\verify_efi.py'
$Python = (Get-Command python -ErrorAction SilentlyContinue).Source

foreach ($path in @($SourceCheckout, $ProbePath, $Compiler, $LauncherSource, $PeNormalizer, $EfiVerifier)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required launcher input is missing: $path"
    }
}
if (-not $Python) { throw 'Python 3 is required to validate the generated EFI launcher.' }
foreach ($path in @($LauncherPath, $GeneratedSourcePath, $MetadataPath)) {
    if (Test-Path -LiteralPath $path) {
        throw "Refusing to overwrite existing launcher output: $path"
    }
}

$sourceHead = (& git -C $SourceCheckout rev-parse HEAD).Trim()
$sourceBranch = (& git -C $SourceCheckout branch --show-current).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Could not inspect the verified source checkout with Git.' }
if ($sourceHead -ne $ExpectedSourceCommit) {
    throw "Source HEAD mismatch: expected $ExpectedSourceCommit, got $sourceHead"
}
if ($sourceBranch -ne $ExpectedSourceBranch) {
    throw "Source branch mismatch: expected $ExpectedSourceBranch, got $sourceBranch"
}

$probeHash = (Get-FileHash -LiteralPath $ProbePath -Algorithm SHA256).Hash.ToUpperInvariant()
if ($probeHash -ne $ExpectedProbeSha256.ToUpperInvariant()) {
    throw "Probe SHA-256 mismatch: expected $ExpectedProbeSha256, got $probeHash"
}
$compilerVersion = (& $Compiler --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0) { throw "MinGW-w64 GCC could not report its version: $Compiler" }
$compilerHash = (Get-FileHash -LiteralPath $Compiler -Algorithm SHA256).Hash.ToUpperInvariant()

$probeBytes = [System.IO.File]::ReadAllBytes($ProbePath)
$sourceBuilder = [System.Text.StringBuilder]::new()
[void]$sourceBuilder.AppendLine('#include <stdint.h>')
[void]$sourceBuilder.AppendLine('const uint8_t gEmbeddedProbe[] = {')
for ($offset = 0; $offset -lt $probeBytes.Length; $offset += 16) {
    $end = [Math]::Min($offset + 16, $probeBytes.Length)
    $values = for ($index = $offset; $index -lt $end; $index++) {
        '0x{0:X2}' -f $probeBytes[$index]
    }
    [void]$sourceBuilder.AppendLine('    ' + ($values -join ', ') + ',')
}
[void]$sourceBuilder.AppendLine('};')
[void]$sourceBuilder.AppendLine('const uint64_t gEmbeddedProbeSize = sizeof(gEmbeddedProbe);')
[System.IO.File]::WriteAllText($GeneratedSourcePath, $sourceBuilder.ToString(), [System.Text.Encoding]::ASCII)

$compilerArgs = @(
    '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
    '-mno-red-zone', '-ffreestanding', '-fno-builtin', '-fno-stack-protector',
    '-fno-asynchronous-unwind-tables', '-fno-unwind-tables', '-fno-ident',
    '-nostdlib', '-Wl,--subsystem,10', '-Wl,--entry,efi_main',
    '-Wl,--no-insert-timestamp', '-Wl,--build-id=none',
    '-Wl,--image-base,0x100000', '-Wl,--section-alignment,4096',
    '-Wl,--file-alignment,512', '-o', $LauncherPath,
    $LauncherSource, $GeneratedSourcePath
)
& $Compiler @compilerArgs
if ($LASTEXITCODE -ne 0) { throw "MinGW-w64 failed to build the EFI launcher (exit $LASTEXITCODE)." }

$normalization = & $Python $PeNormalizer $LauncherPath
if ($LASTEXITCODE -ne 0) { throw 'Generated launcher PE normalization failed.' }
$normalizationObject = $normalization | ConvertFrom-Json

$verification = & $Python $EfiVerifier $LauncherPath
if ($LASTEXITCODE -ne 0) { throw 'Generated launcher failed EFI PE structure verification.' }
$verificationObject = $verification | ConvertFrom-Json
if ($verificationObject.result -ne 'PASS' -or $verificationObject.signed) {
    throw 'Generated launcher did not pass EFI application checks or unexpectedly has a certificate table.'
}

$metadata = [ordered]@{
    format = 'guideXOS-UEFI-XHCI-ISO1-launcher-v1'
    source_commit = $sourceHead
    source_branch = $sourceBranch
    launcher_source = 'Tools/XhciIso1/launcher.c'
    embedded_probe_sha256 = $probeHash
    launcher_path = $LauncherPath
    launcher_sha256 = (Get-FileHash -LiteralPath $LauncherPath -Algorithm SHA256).Hash.ToUpperInvariant()
    launcher_bytes = (Get-Item -LiteralPath $LauncherPath).Length
    compiler = $Compiler
    compiler_sha256 = $compilerHash
    compiler_version = $compilerVersion
    import_directory_normalization = $normalizationObject
    output_pe_validation = $verificationObject
    behavior = 'Starts the exact embedded probe from memory; after return, waits for a key so the result screen stays visible.'
    storage_access = 'None by the launcher; the probe image is embedded and no filesystem or block-device protocol is opened.'
}
[System.IO.File]::WriteAllText(
    $MetadataPath, ($metadata | ConvertTo-Json -Depth 8) + "`n", [System.Text.Encoding]::UTF8)
Write-Output ($metadata | ConvertTo-Json -Depth 8)
