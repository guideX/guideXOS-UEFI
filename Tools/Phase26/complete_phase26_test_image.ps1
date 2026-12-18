[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Image,
    [switch]$ExperimentalRecovery4R5R7,
    [string]$Map = ''
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
# Apply the Phase 26 post-link adaptations to a private copy of an unpatched image.
$artifact = Get-Item -LiteralPath $Image
$outputName = if ($ExperimentalRecovery4R5R7) { 'recovery4r5r7' } else { 'recovery4r5r3' }
$recoveryRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\..\out\$outputName"))
$allowedPrefix = $recoveryRoot + [IO.Path]::DirectorySeparatorChar
if ($artifact.PSIsContainer -or -not $artifact.FullName.StartsWith($allowedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw "The test image must be a private file under out/$outputName."
}
if ($ExperimentalRecovery4R5R7) {
    if ([string]::IsNullOrWhiteSpace($Map)) { throw 'The experimental image requires its linker map.' }
    & python -B (Join-Path $PSScriptRoot '..\Recovery4R5R7\verify_managed_range.py') $artifact.FullName $Map
    if ($LASTEXITCODE -ne 0) { throw 'Experimental native bootstrap verification failed.' }
    return
}
# The accepted Phase 23 runtime is built from the Windows NativeAOT sources,
# including ThreadStore::SaveCurrentThreadOffsetForDAC.  GUIDEXOS keeps the
# same GS:0x58 TLS-vector ABI but intentionally has no Windows TEB/TLS
# directory.  In this one generated sequence the inherited PAL fallback
# therefore materializes a null TEB vector before subtracting the TLS block
# base.  RAX already contains the guideXOS TLS vector from GS:0x58.  Adapt the
# exact eight-byte instruction in the private Phase 26 image and reject any
# image whose shape differs; this is an auditable target-native TLS closure,
# not a general binary rewrite.
$artifactBytes = [IO.File]::ReadAllBytes($artifact.FullName)

# The GUIDEXOS linker keeps NativeAOT's .managedcode$A/.managedcode$Z marker
# contributions in .text while placing the actual .__managedcode section
# after .text.  The generated wmain consequently registers only the 16-byte
# marker span.  Patch the two RIP-relative LEAs in wmain to the real section
# start and end so RuntimeInstance::IsManaged covers the managed methods that
# StackFrameIterator and the GC walk will encounter.
$peOffset = [BitConverter]::ToUInt32($artifactBytes, 0x3C)
$optionalOffset = $peOffset + 24
$sectionCount = [BitConverter]::ToUInt16($artifactBytes, $peOffset + 6)
$optionalSize = [BitConverter]::ToUInt16($artifactBytes, $peOffset + 20)
$sectionTable = $optionalOffset + $optionalSize
$textSection = $null
$managedSection = $null
for ($sectionIndex = 0; $sectionIndex -lt $sectionCount; $sectionIndex++) {
    $sectionOffset = $sectionTable + ($sectionIndex * 40)
    $sectionName = [Text.Encoding]::ASCII.GetString($artifactBytes[$sectionOffset..($sectionOffset + 7)]).Trim([char]0)
    $sectionRecord = [ordered]@{
            virtualSize = [BitConverter]::ToUInt32($artifactBytes, $sectionOffset + 8)
            virtualAddress = [BitConverter]::ToUInt32($artifactBytes, $sectionOffset + 12)
            rawPointer = [BitConverter]::ToUInt32($artifactBytes, $sectionOffset + 20)
    }
    if ($sectionName -eq '.text') {
        $textSection = $sectionRecord
    } elseif ($sectionName -eq '.__manag') {
        $managedSection = $sectionRecord
    }
}
if ($null -eq $textSection -or $null -eq $managedSection -or $managedSection.virtualSize -eq 0) {
    throw 'Phase 26 managed-code PE section was not found.'
}
$managedStartRva = [uint32]$managedSection.virtualAddress
$managedEndRva = [uint32]($managedSection.virtualAddress + $managedSection.virtualSize)
$wmainStartPattern = [byte[]](0x48, 0x8D, 0x15, 0x7D, 0xFB, 0xFF, 0xFF)
$wmainEndPattern = [byte[]](0x4C, 0x8D, 0x05, 0x97, 0xFB, 0xFF, 0xFF)
function Find-UniquePattern([byte[]]$bytes, [byte[]]$pattern, [string]$label) {
    $found = -1
    for ($offset = 0; $offset -le $bytes.Length - $pattern.Length; $offset++) {
        $matches = $true
        for ($index = 0; $index -lt $pattern.Length; $index++) {
            if ($bytes[$offset + $index] -ne $pattern[$index]) {
                $matches = $false
                break
            }
        }
        if ($matches) {
            if ($found -ge 0) { throw "Phase 26 $label instruction pattern is not unique." }
            $found = $offset
        }
    }
    if ($found -lt 0) { throw "Phase 26 $label instruction pattern was not found." }
    return $found
}
function Get-RvaForRawOffset([int]$rawOffset, $section) {
    return [uint32]($section.virtualAddress + ($rawOffset - $section.rawPointer))
}
$wmainStartOffset = Find-UniquePattern $artifactBytes $wmainStartPattern 'managed-range start'
$wmainEndOffset = Find-UniquePattern $artifactBytes $wmainEndPattern 'managed-range end'
$wmainStartRva = Get-RvaForRawOffset $wmainStartOffset $textSection
$wmainEndRva = Get-RvaForRawOffset $wmainEndOffset $textSection
$startDisplacement = [int]($managedStartRva - ($wmainStartRva + 7))
$endDisplacement = [int]($managedEndRva - ($wmainEndRva + 7))
$startDisplacementBytes = [BitConverter]::GetBytes($startDisplacement)
$endDisplacementBytes = [BitConverter]::GetBytes($endDisplacement)
for ($index = 0; $index -lt 4; $index++) {
    $artifactBytes[$wmainStartOffset + 3 + $index] = $startDisplacementBytes[$index]
    $artifactBytes[$wmainEndOffset + 3 + $index] = $endDisplacementBytes[$index]
}
Write-Output ('PHASE26_MANAGED_RANGE_PATCH_START_RVA=0x{0:X}' -f $managedStartRva)
Write-Output ('PHASE26_MANAGED_RANGE_PATCH_END_RVA=0x{0:X}' -f $managedEndRva)

$tlsFallbackPattern = [byte[]](0x48, 0x8B, 0x14, 0x25, 0x00, 0x00, 0x00, 0x00)
$tlsVectorAdapter = [byte[]](0x48, 0x89, 0xC2, 0x90, 0x90, 0x90, 0x90, 0x90)
$tlsFallbackOffset = -1
for ($i = 0; $i -le $artifactBytes.Length - $tlsFallbackPattern.Length; $i++) {
    $matches = $true
    for ($j = 0; $j -lt $tlsFallbackPattern.Length; $j++) {
        if ($artifactBytes[$i + $j] -ne $tlsFallbackPattern[$j]) {
            $matches = $false
            break
        }
    }
    if ($matches) {
        if ($tlsFallbackOffset -ge 0) { throw 'Phase 26 TLS fallback pattern is not unique.' }
        $tlsFallbackOffset = $i
    }
}
if ($tlsFallbackOffset -lt 0) { throw 'Phase 26 TLS fallback pattern was not found.' }
for ($j = 0; $j -lt $tlsVectorAdapter.Length; $j++) {
    $artifactBytes[$tlsFallbackOffset + $j] = $tlsVectorAdapter[$j]
}
[IO.File]::WriteAllBytes($artifact.FullName, $artifactBytes)
$artifact = Get-Item -LiteralPath $artifact.FullName
Write-Output ('PHASE26_TLS_VECTOR_ADAPTER_OFFSET=0x{0:X}' -f $tlsFallbackOffset)
Write-Output ('PHASE26_TLS_VECTOR_ADAPTER_SHA256=' + (Get-FileHash -LiteralPath $artifact.FullName -Algorithm SHA256).Hash.ToUpperInvariant())
