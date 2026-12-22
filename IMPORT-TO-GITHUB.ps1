$ErrorActionPreference = 'Stop'
$repo = 'https://github.com/waldwmar/ACID-FLASH.git'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$work = Join-Path $env:TEMP 'ACID-FLASH-GITHUB'
if (Test-Path $work) { Remove-Item $work -Recurse -Force }
git clone $repo $work
if ($LASTEXITCODE -ne 0) { throw 'Git clone failed. Sign in to GitHub and retry.' }
$project = Join-Path $root 'project'
if (!(Test-Path (Join-Path $project 'main.py'))) { throw 'Missing project/main.py' }
robocopy $project $work /E /R:2 /W:1 /XD __pycache__ .pytest_cache .mypy_cache .ruff_cache | Out-Host
if ($LASTEXITCODE -ge 8) { throw 'Copying source files failed.' }
$archiveTarget = Join-Path $work 'source-archives'
New-Item -ItemType Directory -Force -Path $archiveTarget | Out-Null
Copy-Item (Join-Path $root 'source-archives\*') $archiveTarget -Force
Copy-Item (Join-Path $root 'IMPORT-TO-GITHUB.ps1') $work -Force
git -C $work add -A
git -C $work status --short
git -C $work commit -m 'Import complete ACID FLASH source and version archives'
if ($LASTEXITCODE -ne 0) { throw 'Commit failed. Check git identity and staged changes.' }
git -C $work push origin main
if ($LASTEXITCODE -ne 0) { throw 'Push failed. Authenticate with GitHub and retry.' }
Write-Host 'ACID FLASH source and version archives pushed to GitHub.' -ForegroundColor Green
