[CmdletBinding()]
param(
    [string]$SourceRoot = '',
    [string]$OutputRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ([string]::IsNullOrWhiteSpace($SourceRoot)) { $SourceRoot = Join-Path $root 'out\rt' }
if ([string]::IsNullOrWhiteSpace($OutputRoot)) { $OutputRoot = Join-Path $root 'out\dotnet\phase20-source-build' }

$lock = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'runtime-source.lock.json') -Raw | ConvertFrom-Json
$actualCommit = (& git -C $SourceRoot rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $actualCommit -ne [string]$lock.source.commit) {
    throw "Runtime source mismatch. Expected $($lock.source.commit), found $actualCommit."
}

$sourcePath = Join-Path $SourceRoot 'src\native\containers\dn-umap.c'
if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) { throw "Pinned runtime source file is absent: $sourcePath" }
$beforeHash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToUpperInvariant()
$bytes = [System.IO.File]::ReadAllBytes($sourcePath)
$hasUtf8Bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
$encoding = [System.Text.UTF8Encoding]::new($hasUtf8Bom)
$source = [System.IO.File]::ReadAllText($sourcePath, $encoding)

$rewrites = @(
    [ordered]@{
        before = 'return it->_internal._node;'
        after = 'return it->_internal._node != NULL;'
        reason = 'Convert the non-null iterator node to the bool result explicitly.'
    },
    [ordered]@{
        before = 'return map->_internal._buckets;'
        after = 'return map->_internal._buckets != NULL;'
        reason = 'Convert the allocated bucket pointer to the bool result explicitly.'
    }
)

$allOriginal = $true
$allPatched = $true
foreach ($rewrite in $rewrites) {
    $originalCount = [regex]::Matches($source, [regex]::Escape([string]$rewrite.before)).Count
    $patchedCount = [regex]::Matches($source, [regex]::Escape([string]$rewrite.after)).Count
    if ($originalCount -ne 1 -or $patchedCount -ne 0) { $allOriginal = $false }
    if ($originalCount -ne 0 -or $patchedCount -ne 1) { $allPatched = $false }
}

$action = 'verified-existing'
if ($allOriginal) {
    foreach ($rewrite in $rewrites) { $source = $source.Replace([string]$rewrite.before, [string]$rewrite.after) }
    [System.IO.File]::WriteAllText($sourcePath, $source, $encoding)
    $action = 'applied'
} elseif (-not $allPatched) {
    throw 'The dn-umap.c source does not match either the exact reviewed baseline or the exact compatibility patch.'
}

$verified = [System.IO.File]::ReadAllText($sourcePath, $encoding)
foreach ($rewrite in $rewrites) {
    if ([regex]::Matches($verified, [regex]::Escape([string]$rewrite.before)).Count -ne 0 -or
        [regex]::Matches($verified, [regex]::Escape([string]$rewrite.after)).Count -ne 1) {
        throw "The reviewed compiler compatibility rewrite did not verify: $($rewrite.after)"
    }
}
$afterHash = (Get-FileHash -LiteralPath $sourcePath -Algorithm SHA256).Hash.ToUpperInvariant()

$recordRoot = [System.IO.Path]::GetFullPath($OutputRoot)
New-Item -ItemType Directory -Force -Path $recordRoot | Out-Null
$recordPath = Join-Path $recordRoot 'native-compiler-compatibility-record.json'
if (Test-Path -LiteralPath $recordPath -PathType Leaf) {
    $existing = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
    if ($existing.patchIdentity -eq [string]$lock.hostCompilerCompatibilityPatch.identity -and
        $existing.source.sha256After -eq $afterHash) {
        Write-Output "Verified existing native compiler compatibility record: $recordPath"
        return
    }
}

$record = [ordered]@{
    schema = 1
    generatedBy = 'Tools/Phase20/apply_native_compiler_compatibility_patch.ps1'
    generatedAtUtc = [DateTime]::UtcNow.ToString('o')
    patchIdentity = [string]$lock.hostCompilerCompatibilityPatch.identity
    sourceCommit = $actualCommit
    status = 'verified'
    action = $action
    source = [ordered]@{
        path = 'src/native/containers/dn-umap.c'
        sha256Before = $beforeHash
        sha256After = $afterHash
    }
    changes = @($rewrites | ForEach-Object {
        [ordered]@{ before = [string]$_.before; after = [string]$_.after; reason = [string]$_.reason }
    })
    semantics = 'Each original C pointer-to-bool conversion already returned false for NULL and true for a non-null pointer. The explicit NULL comparisons preserve those results while avoiding MSVC C4047 under /W4 /WX.'
}
$record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $recordPath -Encoding UTF8
Write-Output ($record | ConvertTo-Json -Depth 5)
Write-Output "Wrote $recordPath"
