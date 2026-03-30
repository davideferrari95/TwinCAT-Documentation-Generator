[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$PublicRepoRoot,
    [string]$ReleaseRoot = "output/releases",
    [string]$SourceRef = "HEAD",
    [string]$Version = "",
    [switch]$SkipReleaseCreation,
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

if ([System.IO.Path]::IsPathRooted($PublicRepoRoot)) {

    $resolvedPublicRepoRoot = [System.IO.Path]::GetFullPath($PublicRepoRoot)
}
else {

    $resolvedPublicRepoRoot = [System.IO.Path]::GetFullPath((Join-Path $resolvedRepositoryRoot $PublicRepoRoot))
}

if ([System.IO.Path]::IsPathRooted($ReleaseRoot)) {

    $resolvedReleaseRoot = [System.IO.Path]::GetFullPath($ReleaseRoot)
}
else {

    $resolvedReleaseRoot = [System.IO.Path]::GetFullPath((Join-Path $resolvedRepositoryRoot $ReleaseRoot))
}

$releaseDirectory = Join-Path $resolvedReleaseRoot $releaseName
$publishableTreeRoot = Join-Path $releaseDirectory "publishable_tree"
$releaseManifestPath = Join-Path $releaseDirectory "release_manifest.json"
$releaseHelperPath = Join-Path $resolvedRepositoryRoot "scripts/create_cli_release.ps1"

# Validate Public Repository Target
if (-not (Test-Path -LiteralPath $resolvedPublicRepoRoot)) {

    throw ("The public repository root does not exist: {0}" -f $resolvedPublicRepoRoot)
}

$publicRepoGitRoot = (& git -C $resolvedPublicRepoRoot rev-parse --show-toplevel 2>$null).Trim()

if (-not $publicRepoGitRoot) {

    throw ("The target path is not a git repository: {0}" -f $resolvedPublicRepoRoot)
}

$resolvedPublicGitRoot = [System.IO.Path]::GetFullPath($publicRepoGitRoot)

if ($resolvedPublicGitRoot -eq $resolvedRepositoryRoot) {

    throw "The public repository root must not be the current private repository."
}

# Create Or Reuse Release Artifacts
if (-not $SkipReleaseCreation) {

    Write-Host ""
    Write-Host "=== Release Artifact Preparation ===" -ForegroundColor Cyan

    $releaseHelperArguments = @(
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        $releaseHelperPath,
        "-ReleaseRoot",
        $resolvedReleaseRoot,
        "-SourceRef",
        $SourceRef,
        "-Version",
        $Version
    )

    if ($Force) {

        $releaseHelperArguments += "-Force"
    }

    & powershell @releaseHelperArguments

    if ($LASTEXITCODE -ne 0) {

        throw "Release artifact preparation failed."
    }
}

if (-not (Test-Path -LiteralPath $publishableTreeRoot)) {

    throw ("The publishable tree does not exist: {0}" -f $publishableTreeRoot)
}

if (-not (Test-Path -LiteralPath $releaseManifestPath)) {

    throw ("The release manifest does not exist: {0}" -f $releaseManifestPath)
}

# Clear Existing Public Repository Contents
$existingEntries = Get-ChildItem -LiteralPath $resolvedPublicGitRoot -Force
$removableEntries = $existingEntries | Where-Object { $_.Name -notin @(".git") }

if ($removableEntries -and -not $Force) {

    throw "The public repository root is not empty. Re-run with -Force to replace its current tracked content."
}

foreach ($removableEntry in $removableEntries) {

    Remove-Item -LiteralPath $removableEntry.FullName -Recurse -Force
}

# Copy Publishable Tree Into Public Repository
Get-ChildItem -LiteralPath $publishableTreeRoot -Force | ForEach-Object {

    Copy-Item -LiteralPath $_.FullName -Destination $resolvedPublicGitRoot -Recurse -Force
}

# Write Sync Metadata
$releaseManifest = Get-Content $releaseManifestPath | ConvertFrom-Json
$syncManifestPath = Join-Path $resolvedPublicGitRoot "public_sync_manifest.json"
$syncManifest = [PSCustomObject]@{
    package_name          = $releaseManifest.package_name
    package_version       = $releaseManifest.package_version
    release_name          = $releaseManifest.release_name
    source_ref            = $releaseManifest.source_ref
    source_commit         = $releaseManifest.source_commit
    synced_at             = (Get-Date).ToString("yyyy-MM-ddTHH:mm:ssK")
    source_release_root   = $releaseDirectory
    private_repository    = $resolvedRepositoryRoot
    public_repository     = $resolvedPublicGitRoot
    semantic_runtime_mode = $releaseManifest.semantic_runtime_mode
    release_positioning   = $releaseManifest.release_positioning
}

$syncManifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $syncManifestPath -Encoding utf8

Write-Host ""
Write-Host "Public release repository synchronized." -ForegroundColor Green
Write-Host ("Public Repo   : {0}" -f $resolvedPublicGitRoot) -ForegroundColor DarkGray
Write-Host ("Release Root  : {0}" -f $releaseDirectory) -ForegroundColor DarkGray
Write-Host ("Version       : {0}" -f $Version) -ForegroundColor DarkGray
Write-Host ("Sync Manifest : {0}" -f $syncManifestPath) -ForegroundColor DarkGray
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Review the public repository working tree." -ForegroundColor DarkGray
Write-Host "2. Run 'git status' inside the public repository." -ForegroundColor DarkGray
Write-Host "3. Commit, tag, and push from the public repository when ready." -ForegroundColor DarkGray
