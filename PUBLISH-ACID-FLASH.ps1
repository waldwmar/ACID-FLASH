param(
    [string]$ArchivePath = (Join-Path $PSScriptRoot "ACID-Flash-v0.46.0-source.zip"),
    [switch]$SkipSourceRelease
)

$ErrorActionPreference = "Stop"
$Repository = "waldwmar/ACID-FLASH"
$Version = "0.46.0"

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command '$Name' was not found. Install Git for Windows and GitHub CLI."
    }
}

Require-Command "git"
Require-Command "gh"

if (-not (Test-Path -LiteralPath $ArchivePath -PathType Leaf)) {
    throw "Source archive not found: $ArchivePath. Put ACID-Flash-v$Version-source.zip beside this script or pass -ArchivePath."
}

gh auth status
if ($LASTEXITCODE -ne 0) { throw "GitHub CLI is not authenticated. Run: gh auth login" }
gh auth setup-git
if ($LASTEXITCODE -ne 0) { throw "Could not configure GitHub CLI as Git credential helper." }

$ArchivePath = (Resolve-Path -LiteralPath $ArchivePath).Path
$TempRoot = Join-Path $env:TEMP ("ACID-FLASH-PUBLISH-" + [guid]::NewGuid().ToString("N"))
$ExtractRoot = Join-Path $TempRoot "extracted"
$CloneRoot = Join-Path $TempRoot "repo"

try {
    New-Item -ItemType Directory -Force -Path $ExtractRoot | Out-Null
    Expand-Archive -LiteralPath $ArchivePath -DestinationPath $ExtractRoot -Force

    $SourceRoot = Join-Path $ExtractRoot "ACID-Flash"
    if (-not (Test-Path (Join-Path $SourceRoot "main.py"))) {
        throw "Archive layout is invalid: ACID-Flash/main.py was not found."
    }
    if (-not (Test-Path (Join-Path $SourceRoot "src/ui/app.py"))) {
        throw "Archive is incomplete: src/ui/app.py was not found."
    }
    if (-not (Test-Path (Join-Path $SourceRoot "tests"))) {
        throw "Archive is incomplete: tests folder was not found."
    }

    $Hash = (Get-FileHash -LiteralPath $ArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    Write-Host "Source archive SHA-256: $Hash" -ForegroundColor Cyan

    git clone "https://github.com/$Repository.git" $CloneRoot
    if ($LASTEXITCODE -ne 0) { throw "Could not clone $Repository." }

    $TargetRoot = Join-Path $CloneRoot "ACID-Flash"
    if (Test-Path $TargetRoot) { Remove-Item -LiteralPath $TargetRoot -Recurse -Force }
    Copy-Item -LiteralPath $SourceRoot -Destination $TargetRoot -Recurse

    $Downloads = Join-Path $CloneRoot "downloads"
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $ArchiveName = "ACID-Flash-v$Version-source.zip"
    Copy-Item -LiteralPath $ArchivePath -Destination (Join-Path $Downloads $ArchiveName) -Force
    Set-Content -LiteralPath (Join-Path $Downloads "$ArchiveName.sha256") -Value "$Hash  $ArchiveName" -Encoding ascii

    git -C $CloneRoot add -A
    git -C $CloneRoot status --short

    git -C $CloneRoot commit -m "Publish ACID FLASH source v$Version"
    if ($LASTEXITCODE -ne 0) { throw "Git commit failed. Check whether there are changes and your Git identity." }

    git -C $CloneRoot push origin main
    if ($LASTEXITCODE -ne 0) { throw "Push failed. Authenticate with GitHub and retry." }

    if (-not $SkipSourceRelease) {
        gh release view "v$Version" --repo $Repository *> $null
        if ($LASTEXITCODE -ne 0) {
            gh release create "v$Version" (Join-Path $Downloads $ArchiveName) --repo $Repository --title "ACID FLASH v$Version - Source" --notes "Complete ACID FLASH v$Version source snapshot. SHA-256: $Hash. The Windows installer is published separately only after a successful Windows build."
            if ($LASTEXITCODE -ne 0) { throw "Source commit was pushed, but creating the GitHub source release failed." }
        } else {
            Write-Host "Release v$Version already exists; source archive is committed under downloads/." -ForegroundColor Yellow
        }
    }

    Write-Host "ACID FLASH v$Version source was pushed to $Repository." -ForegroundColor Green
    Write-Host "The repository push triggers the Windows build workflow."
}
finally {
    if (Test-Path $TempRoot) { Remove-Item -LiteralPath $TempRoot -Recurse -Force }
}
