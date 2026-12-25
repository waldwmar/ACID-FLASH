param(
    [string]$ArchivePath = (Join-Path $PSScriptRoot "ACID-Flash-v0.51.0-local-development-source.zip"),
    [switch]$SkipSourceRelease
)

$ErrorActionPreference = 'Stop'
$Repository = 'waldwmar/ACID-FLASH'
$Version = '0.51.0'
$ExpectedSha256 = 'c222e8de1d2a2a667f9c2038078232c1691145f1c1c63c88aa38cfed5ca83894'
$ExpectedFileCount = 257
$ExpectedUncompressedBytes = 2416653L

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command '$Name' was not found. Install Git for Windows and GitHub CLI."
    }
}

Require-Command 'git'
Require-Command 'gh'
if (-not (Test-Path -LiteralPath $ArchivePath -PathType Leaf)) {
    throw "Source archive not found: $ArchivePath. Download ACID-Flash-v0.51.0-local-development-source.zip and place it beside this script."
}
$ArchivePath = (Resolve-Path -LiteralPath $ArchivePath).Path
$Hash = (Get-FileHash -LiteralPath $ArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($Hash -ne $ExpectedSha256) { throw "SHA-256 mismatch. Got $Hash; expected $ExpectedSha256. Nothing was published." }

Add-Type -AssemblyName System.IO.Compression.FileSystem
$TempRoot = Join-Path $env:TEMP ("ACID-FLASH-PUBLISH-0.51.0-" + [guid]::NewGuid().ToString('N'))
$ExtractRoot = Join-Path $TempRoot 'extracted'
$CloneRoot = Join-Path $TempRoot 'repo'
try {
    $Zip = [System.IO.Compression.ZipFile]::OpenRead($ArchivePath)
    try {
        $Files = @($Zip.Entries | Where-Object { -not [string]::IsNullOrWhiteSpace($_.Name) })
        if ($Files.Count -ne $ExpectedFileCount) { throw "Unexpected file count: $($Files.Count); expected $ExpectedFileCount." }
        $UncompressedBytes = [long](($Files | Measure-Object -Property Length -Sum).Sum)
        if ($UncompressedBytes -ne $ExpectedUncompressedBytes) { throw "Unexpected uncompressed size: $UncompressedBytes; expected $ExpectedUncompressedBytes." }
        $Root = [System.IO.Path]::GetFullPath($ExtractRoot).TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
        foreach ($Entry in $Zip.Entries) {
            $Destination = [System.IO.Path]::GetFullPath([System.IO.Path]::Combine($ExtractRoot, $Entry.FullName))
            if (-not $Destination.StartsWith($Root, [System.StringComparison]::OrdinalIgnoreCase)) { throw "Unsafe ZIP path rejected: $($Entry.FullName)" }
        }
    } finally { $Zip.Dispose() }

    Write-Host "Verified v$Version source: $($Files.Count) files, $UncompressedBytes bytes, SHA-256 $Hash" -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path $ExtractRoot | Out-Null
    Expand-Archive -LiteralPath $ArchivePath -DestinationPath $ExtractRoot -Force
    $SourceRoot = Join-Path $ExtractRoot 'ACID-Flash'
    foreach ($Required in @('main.py','src/ui/app.py','tests')) {
        if (-not (Test-Path (Join-Path $SourceRoot $Required))) { throw "Archive is incomplete: missing ACID-Flash/$Required" }
    }

    gh auth status
    if ($LASTEXITCODE -ne 0) { throw 'GitHub CLI is not authenticated. Run gh auth login and retry.' }
    gh auth setup-git
    if ($LASTEXITCODE -ne 0) { throw 'Could not configure GitHub CLI as Git credential helper.' }
    git clone "https://github.com/$Repository.git" $CloneRoot
    if ($LASTEXITCODE -ne 0) { throw "Could not clone $Repository." }

    $Branch = "backup/pre-v0.51.0-$(Get-Date -Format yyyyMMdd-HHmmss)"
    git -C $CloneRoot branch $Branch
    if ($LASTEXITCODE -ne 0) { throw 'Could not create local backup branch.' }
    git -C $CloneRoot push origin $Branch
    if ($LASTEXITCODE -ne 0) { throw 'Could not push the pre-v0.51.0 backup branch. Main was not changed.' }

    $TargetRoot = Join-Path $CloneRoot 'ACID-Flash'
    if (Test-Path $TargetRoot) { Remove-Item -LiteralPath $TargetRoot -Recurse -Force }
    Copy-Item -LiteralPath $SourceRoot -Destination $TargetRoot -Recurse

    $Downloads = Join-Path $CloneRoot 'downloads'
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $ArchiveName = 'ACID-Flash-v0.51.0-local-development-source.zip'
    Copy-Item -LiteralPath $ArchivePath -Destination (Join-Path $Downloads $ArchiveName) -Force
    Set-Content -LiteralPath (Join-Path $Downloads "$ArchiveName.sha256") -Value "$Hash  $ArchiveName" -Encoding ascii

    $Readme = Join-Path $CloneRoot 'README.md'
    $Section = @"

## Current source candidate — ACID FLASH v0.51.0

The complete locally validated v0.51.0 source snapshot is in `ACID-Flash/` and `downloads/ACID-Flash-v0.51.0-local-development-source.zip`.

- Source archive: 257 files; 2,416,653 uncompressed bytes.
- SHA-256: `$Hash`.
- Validation: 825 tests and 96 subtests passed; compile and GUI smoke checks passed in the development environment.
- This is a source release. A Windows EXE/installer is published only after the Windows Actions build succeeds.

"@
    Add-Content -LiteralPath $Readme -Value $Section -Encoding utf8

    $Inventory = Join-Path $CloneRoot 'SOURCE_ARCHIVES.md'
    $InventorySection = @"

## ACID FLASH v0.51.0 — 2026-12-25

| Archive | Files | Uncompressed bytes | SHA-256 | Status |
|---|---:|---:|---|---|
| `downloads/ACID-Flash-v0.51.0-local-development-source.zip` | 257 | 2,416,653 | `$Hash` | Published source candidate |

"@
    Add-Content -LiteralPath $Inventory -Value $InventorySection -Encoding utf8

    git -C $CloneRoot add -A
    git -C $CloneRoot status --short
    git -C $CloneRoot commit -m 'Publish complete ACID FLASH v0.51.0 source'
    if ($LASTEXITCODE -ne 0) { throw 'Git commit failed. Check Git identity and staged changes.' }
    git -C $CloneRoot push origin main
    if ($LASTEXITCODE -ne 0) { throw "Push failed. Backup branch $Branch remains on origin; authenticate and retry." }

    if (-not $SkipSourceRelease) {
        gh release view "v$Version" --repo $Repository *> $null
        if ($LASTEXITCODE -ne 0) {
            $Notes = Join-Path $TempRoot 'release-notes.md'
            @"
ACID FLASH v0.51.0 source release.

- 257 source files; 2,416,653 uncompressed bytes.
- SHA-256: $Hash
- 825 tests and 96 subtests passed in the local development environment.
- Windows installer is not included; it requires a successful Windows build.
"@ | Set-Content -LiteralPath $Notes -Encoding utf8
            gh release create "v$Version" (Join-Path $Downloads $ArchiveName) --repo $Repository --title "ACID FLASH v$Version — Source" --notes-file $Notes
            if ($LASTEXITCODE -ne 0) { throw 'Source commit was pushed, but GitHub Release creation failed.' }
        }
    }
    Write-Host "ACID FLASH v$Version source pushed to https://github.com/$Repository" -ForegroundColor Green
    Write-Host "Backup branch: $Branch"
} finally {
    if (Test-Path $TempRoot) { Remove-Item -LiteralPath $TempRoot -Recurse -Force }
}
