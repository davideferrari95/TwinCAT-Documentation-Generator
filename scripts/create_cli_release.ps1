[CmdletBinding()]
param(
    [string]$ReleaseRoot = "output/releases",
    [string]$SourceRef = "HEAD",
    [string]$Version = "",
    [switch]$SkipValidation,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

# Resolve Repository Root
$repositoryRoot = (& git rev-parse --show-toplevel).Trim()

if (-not $repositoryRoot) {

    throw "Failed to resolve the repository root through git."
}

Set-Location $repositoryRoot
$resolvedRepositoryRoot = [System.IO.Path]::GetFullPath($repositoryRoot)

if (-not $Version) {

    $Version = (& python -c "from pathlib import Path; import sys; sys.path.insert(0, str(Path('src').resolve())); import twincat_docs_generator as package; print(package.PACKAGE_VERSION)").Trim()
}

if (-not $Version) {

    throw "Failed to resolve the package version from src/twincat_docs_generator."
}

$packageName = "twincat-st-doc-generator"
$releaseName = "{0}-{1}" -f $packageName, $Version
$sourceCommit = (& git rev-parse $SourceRef).Trim()

if (-not $sourceCommit) {

    throw ("Failed to resolve source ref '{0}'." -f $SourceRef)
}

if ([System.IO.Path]::IsPathRooted($ReleaseRoot)) {

    $resolvedReleaseRoot = [System.IO.Path]::GetFullPath($ReleaseRoot)
}
else {

    $resolvedReleaseRoot = [System.IO.Path]::GetFullPath((Join-Path $resolvedRepositoryRoot $ReleaseRoot))
}

$releaseDirectory = Join-Path $resolvedReleaseRoot $releaseName
$publishableTreeRoot = Join-Path $releaseDirectory "publishable_tree"
$wheelRoot = Join-Path $releaseDirectory "wheel"
$sourceArchivePath = Join-Path $releaseDirectory ($releaseName + "-source.zip")
$releaseNotesPath = Join-Path $releaseDirectory "RELEASE_NOTES.md"
$manifestPath = Join-Path $releaseDirectory "release_manifest.json"
$technicalReleaseNotesPath = Join-Path $resolvedRepositoryRoot ("doc/releases/{0}_internal_cli_release.md" -f $Version)
$publishableHelperPath = Join-Path $resolvedRepositoryRoot "scripts/prepare_publishable_branch.ps1"

# Prepare Output Root
if (Test-Path -LiteralPath $releaseDirectory) {

    if (-not $Force) {

        throw ("The release directory already exists: {0}. Re-run with -Force to replace it." -f $releaseDirectory)
    }

    Remove-Item -LiteralPath $releaseDirectory -Recurse -Force
}

New-Item -ItemType Directory -Force -Path $releaseDirectory | Out-Null
New-Item -ItemType Directory -Force -Path $wheelRoot | Out-Null

# Run Repository Validation
$repositoryValidationCommand = "python -m pytest tests/test_packaging_metadata.py tests/test_model_validation.py tests/test_cli_smoke.py tests/test_golden_output.py"

if (-not $SkipValidation) {

    Write-Host ""
    Write-Host "=== Repository Validation ===" -ForegroundColor Cyan
    Write-Host $repositoryValidationCommand -ForegroundColor DarkGray
    & python -m pytest tests/test_packaging_metadata.py tests/test_model_validation.py tests/test_cli_smoke.py tests/test_golden_output.py

    if ($LASTEXITCODE -ne 0) {

        throw "Repository validation failed before release creation."
    }
}

# Clean Publishable Tree Artifacts
function Remove-PublishableTreeArtifacts {

    param(
        [Parameter(Mandatory = $true)]
        [string]$TreeRoot
    )

    $cleanupTargets = @(
        (Join-Path $TreeRoot ".temp"),
        (Join-Path $TreeRoot ".pytest_cache"),
        (Join-Path $TreeRoot "build"),
        (Join-Path $TreeRoot "dist")
    )

    foreach ($cleanupTarget in $cleanupTargets) {

        if (Test-Path -LiteralPath $cleanupTarget) {

            Remove-Item -LiteralPath $cleanupTarget -Recurse -Force
        }
    }

    Get-ChildItem -LiteralPath $TreeRoot -Recurse -Directory -Force |
        Where-Object { $_.Name -eq "__pycache__" -or $_.Name -like "*.egg-info" } |
        Sort-Object FullName -Descending |
        ForEach-Object {

            Remove-Item -LiteralPath $_.FullName -Recurse -Force
        }
}

# Prepare Publishable Tree
Write-Host ""
Write-Host "=== Publishable Tree Export ===" -ForegroundColor Cyan
& powershell -ExecutionPolicy Bypass -File $publishableHelperPath -ExportRoot $publishableTreeRoot -SourceRef $SourceRef -ReleaseLabel $releaseName -Force

if ($LASTEXITCODE -ne 0) {

    throw "Publishable tree export failed."
}

# Validate Publishable Surface
$publishableValidationCommand = "python -m pytest tests/test_packaging_metadata.py"

if (-not $SkipValidation) {

    Write-Host ""
    Write-Host "=== Publishable Surface Validation ===" -ForegroundColor Cyan
    Write-Host $publishableValidationCommand -ForegroundColor DarkGray

    Push-Location $publishableTreeRoot

    try {

        & python -m pytest tests/test_packaging_metadata.py

        if ($LASTEXITCODE -ne 0) {

            throw "Publishable-surface validation failed."
        }
    }
    finally {

        Pop-Location
    }
}

# Build Wheel
Write-Host ""
Write-Host "=== Wheel Build ===" -ForegroundColor Cyan

Push-Location $publishableTreeRoot

try {

    & python -m pip wheel . --no-deps --wheel-dir $wheelRoot

    if ($LASTEXITCODE -ne 0) {

        throw "Wheel build failed."
    }
}
finally {

    Pop-Location
}

# Prepare Release Notes
if (Test-Path -LiteralPath $technicalReleaseNotesPath) {

    Copy-Item -LiteralPath $technicalReleaseNotesPath -Destination $releaseNotesPath -Force
}
else {

    @"
# CLI Release $Version

Internal CLI release generated from $SourceRef ($sourceCommit).
"@ | Set-Content -LiteralPath $releaseNotesPath -Encoding utf8
}

# Remove Validation And Build Residue Before Archiving
Remove-PublishableTreeArtifacts -TreeRoot $publishableTreeRoot

# Create Source Archive
Add-Type -AssemblyName System.IO.Compression.FileSystem

if (Test-Path -LiteralPath $sourceArchivePath) {

    Remove-Item -LiteralPath $sourceArchivePath -Force
}

[System.IO.Compression.ZipFile]::CreateFromDirectory($publishableTreeRoot, $sourceArchivePath)

# Write Manifest
$wheelFiles = Get-ChildItem -LiteralPath $wheelRoot -File | ForEach-Object { $_.Name }
$manifestObject = [PSCustomObject]@{
    package_name                   = $packageName
    package_version                = $Version
    release_name                   = $releaseName
    source_ref                     = $SourceRef
    source_commit                  = $sourceCommit
    created_at                     = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssK")
    release_directory              = $releaseDirectory
    publishable_tree_root          = $publishableTreeRoot
    wheel_root                     = $wheelRoot
    wheel_files                    = $wheelFiles
    source_archive                 = $sourceArchivePath
    release_notes                  = $releaseNotesPath
    repository_validation_command  = if ($SkipValidation) { "" } else { $repositoryValidationCommand }
    publishable_validation_command = if ($SkipValidation) { "" } else { $publishableValidationCommand }
    semantic_runtime_mode          = "tool-native"
    release_positioning            = "internal-tooling-first"
}

$manifestObject | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding utf8

Write-Host ""
Write-Host "First command-line release prepared." -ForegroundColor Green
Write-Host ("Release Name : {0}" -f $releaseName) -ForegroundColor DarkGray
Write-Host ("Source Ref   : {0}" -f $SourceRef) -ForegroundColor DarkGray
Write-Host ("Source Commit: {0}" -f $sourceCommit) -ForegroundColor DarkGray
Write-Host ("Release Root : {0}" -f $releaseDirectory) -ForegroundColor DarkGray
Write-Host ("Wheel Files  : {0}" -f ($wheelFiles -join ", ")) -ForegroundColor DarkGray
Write-Host ("Source Zip   : {0}" -f $sourceArchivePath) -ForegroundColor DarkGray
Write-Host ("Manifest     : {0}" -f $manifestPath) -ForegroundColor DarkGray
