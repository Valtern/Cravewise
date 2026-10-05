param(
    [string]$Flutter = 'flutter',
    [string]$GitHubCli = 'gh',
    [string]$AndroidBuildTools = '',
    [string]$ReleaseVersion = '',
    [string[]]$ReleaseNotes = @(),
    [switch]$VerifyOnly,
    [switch]$Automatic
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/android-release-checks.ps1"
$repo = Split-Path $PSScriptRoot -Parent
$releaseRepo = $CraveWiseReleaseRepo
if (-not $AndroidBuildTools) {
    $sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { "$env:LOCALAPPDATA/Android/sdk" }
    $AndroidBuildTools = Join-Path $sdk 'build-tools/36.0.0'
}
# GITHUB_TOKEN reads private source CI. The separate, repository-limited token publishes public assets.
# Capture CLI errors and disable debug output so authentication headers never reach logs.
function Invoke-ReleaseGitHub([string[]]$Arguments, [switch]$PublicRepo) {
    $previousToken = $env:GH_TOKEN
    $previousDebug = $env:GH_DEBUG
    try {
        $env:GH_DEBUG = ''
        if ($PublicRepo) {
            if (-not $env:CRAVEWISE_RELEASE_TOKEN) { throw 'Supply the repository-limited CRAVEWISE_RELEASE_TOKEN.' }
            if (-not $env:CRAVEWISE_RELEASE_TOKEN.StartsWith('github_pat_')) { throw 'Use a fine-grained release repository token.' }
            $env:GH_TOKEN = $env:CRAVEWISE_RELEASE_TOKEN
        }
        $result = & $GitHubCli @Arguments 2>&1
        if ($LASTEXITCODE -ne 0) { throw 'GitHub operation failed. Check credentials, permissions and release state.' }
        return ($result -join "`n")
    } finally { $env:GH_TOKEN = $previousToken; $env:GH_DEBUG = $previousDebug }
}
function Get-ReleaseMain {
    return (Invoke-ReleaseGitHub -Arguments @('api', 'repos/Valtern/Cravewise/commits/main', '--jq', '.sha')).Trim()
}
function Get-ReleaseCiRuns {
    return (Invoke-ReleaseGitHub -Arguments @('api', "repos/Valtern/Cravewise/actions/runs?head_sha=$sourceSha&event=push&per_page=30") | ConvertFrom-Json).workflow_runs
}
function Get-PublicManifest {
    if ($VerifyOnly -and -not $env:CRAVEWISE_RELEASE_TOKEN) {
        $file = Invoke-RestMethod "https://api.github.com/repos/$releaseRepo/contents/latest.json?ref=main"
    } else {
        $file = Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', "repos/$releaseRepo/contents/latest.json?ref=main") | ConvertFrom-Json
    }
    $data = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($file.content)) | ConvertFrom-Json
    return @{ Sha = $file.sha; Data = $data }
}
function Test-ReleaseRepositoryAccess {
    if (-not $env:CRAVEWISE_RELEASE_TOKEN) { return }
    $readme = Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', "repos/$releaseRepo/contents/README.md?ref=main") | ConvertFrom-Json
    # Recreating an existing blob proves Contents write without changing files, refs or releases.
    $request = Join-Path ([IO.Path]::GetTempPath()) ('cravewise-access-' + [guid]::NewGuid() + '.json')
    try {
        @{content = $readme.content; encoding = 'base64'} | ConvertTo-Json | Set-Content -LiteralPath $request -Encoding utf8
        $blob = Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', '--method', 'POST', "repos/$releaseRepo/git/blobs", '--input', $request, '--jq', '.sha')
        if ($blob.Trim() -cne $readme.sha) { throw 'Release repository write verification failed.' }
        $sourceAccess = Invoke-WebRequest 'https://api.github.com/repos/Valtern/Cravewise' -Headers @{
            Authorization = "Bearer $env:CRAVEWISE_RELEASE_TOKEN"
            Accept = 'application/vnd.github+json'
        } -SkipHttpErrorCheck
        if ([int]$sourceAccess.StatusCode -ne 404) { throw 'Limit the publishing token to only the public release repository.' }
        Write-Output 'Release token: public Contents write verified; private source access denied.'
    } finally { Remove-Item -LiteralPath $request -Force -ErrorAction SilentlyContinue }
}
Push-Location $repo
try {
    if (git status --porcelain) { throw 'Commit all source changes before publishing.' }
    $sourceSha = (git rev-parse HEAD).Trim()
    $source = Get-AndroidReleaseVersion (Get-Content pubspec.yaml -Raw) ''
    Assert-AndroidReleaseSource $sourceSha (Get-ReleaseMain) (Get-ReleaseCiRuns)
    $pulls = Invoke-ReleaseGitHub -Arguments @('api', "repos/Valtern/Cravewise/commits/$sourceSha/pulls") | ConvertFrom-Json
    if (-not (Test-AndroidReleaseMerged $sourceSha $pulls)) { throw 'Publication requires a merged main PR.' }
    $pr = @($pulls | Where-Object { $_.merged_at -and $_.base.ref -eq 'main' -and $_.merge_commit_sha -ceq $sourceSha })
    if ($pr.Count -ne 1 -or $pr[0].number -lt 1) { throw 'Could not uniquely identify the merged PR.' }
    $pr = $pr[0]
    $previous = Get-PublicManifest
    $release = Get-AndroidAutomaticRelease $source $previous.Data $sourceSha
    if (-not $release -and -not $VerifyOnly) {
        Write-Output 'This merged source is already published; skipping build and publication.'
        return
    }
    if ($VerifyOnly -and -not $Automatic -and $ReleaseVersion -ceq $source.Version) { $release = $source }
    if (-not $release) { Write-Output 'This source is already published.'; return }
    $version = $release.Version
    $versionCode = $release.Code
    if ($ReleaseVersion -and $ReleaseVersion -cne $version) { throw 'Planned release changed; rerun planning from the current public metadata.' }
    if ($Automatic) { $ReleaseNotes = @(Get-AndroidPullRequestNotes $pr) }
    Assert-AndroidReleaseVersion $version $versionCode $previous.Data -VerifyOnly:$VerifyOnly
    if (-not $VerifyOnly) {
        $existing = Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', "repos/$releaseRepo/releases?per_page=100") | ConvertFrom-Json
        if (@($existing | Where-Object { $_.body -match "(?m)^Private source commit: $sourceSha\s*$" }).Count) {
            throw 'This source has a draft/published release but latest.json is incomplete. Inspect/recover that release; do not assign another version.'
        }
    }
    $health = Invoke-RestMethod 'https://cravewise-api-development.up.railway.app/health'
    $schema = Invoke-RestMethod 'https://cravewise-api-development.up.railway.app/openapi.json'
    Assert-AndroidReleaseBackend $health $schema
    Test-ReleaseRepositoryAccess
    # Verify-only runs can check the current version without creating a throwaway public version.
    $null = New-AndroidReleaseManifest $version $versionCode ('0' * 64) $ReleaseNotes
    $buildLog = & $Flutter build apk --release --build-name $version --build-number $versionCode 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'Signed APK build failed.' }
    $apk = Join-Path $repo 'build/app/outputs/flutter-apk/app-release.apk'
    $aapt = if ($IsWindows) { 'aapt.exe' } else { 'aapt' }
    $signer = if ($IsWindows) { 'apksigner.bat' } else { 'apksigner' }
    $badging = & (Join-Path $AndroidBuildTools $aapt) dump badging $apk 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'APK package verification failed.' }
    $verification = & (Join-Path $AndroidBuildTools $signer) verify --print-certs $apk 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }
    Assert-AndroidReleaseApk ($badging -join "`n") ($verification -join "`n") $version $versionCode
    $output = Join-Path $repo 'build/releases'
    New-Item -ItemType Directory -Path $output -Force | Out-Null
    $name = "cravewise-v$version.apk"
    $releaseApk = Join-Path $output $name
    Copy-Item -LiteralPath $apk -Destination $releaseApk
    $hash = (Get-FileHash -LiteralPath $releaseApk -Algorithm SHA256).Hash.ToLowerInvariant()
    $checksum = Join-Path $output "$name.sha256"
    [IO.File]::WriteAllText($checksum, "$hash  $name`n")
    $notesPath = Join-Path $output 'release-notes.md'
    [IO.File]::WriteAllText($notesPath, (($ReleaseNotes | ForEach-Object { "- $_" }) -join "`n") + "`n`nSource PR: #$($pr.number)`nPrivate source commit: $sourceSha`nReleased version: $version+$versionCode`n")
    $manifest = New-AndroidReleaseManifest $version $versionCode $hash $ReleaseNotes $sourceSha $pr.number
    if ($VerifyOnly) {
        Write-Output "Verified signed APK $version ($versionCode); no release or manifest was published."
        return
    }
    # Recheck after the build. Contents PUT uses the original SHA to reject concurrent metadata changes.
    Assert-AndroidReleaseSource $sourceSha (Get-ReleaseMain) (Get-ReleaseCiRuns)
    Assert-AndroidReleaseBackend (Invoke-RestMethod 'https://cravewise-api-development.up.railway.app/health') (Invoke-RestMethod 'https://cravewise-api-development.up.railway.app/openapi.json')
    $current = Get-PublicManifest
    if ($current.Sha -cne $previous.Sha) { throw 'Update metadata changed during the build. Start again.' }
    Assert-AndroidReleaseVersion $version $versionCode $current.Data
    if ((Get-FileHash -LiteralPath $releaseApk -Algorithm SHA256).Hash.ToLowerInvariant() -cne $hash) { throw 'APK changed after validation.' }
    $null = Invoke-ReleaseGitHub -PublicRepo -Arguments @('release', 'create', "v$version", $releaseApk, $checksum,
        '--repo', $releaseRepo, '--title', "CraveWise $version", '--notes-file', $notesPath, '--draft')
    # GitHub must report the same uploaded digest before the release or update pointer becomes public.
    # Tag lookup returns only published releases; drafts must be found in the authenticated list.
    $drafts = @(Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', "repos/$releaseRepo/releases?per_page=100") | ConvertFrom-Json | Where-Object {
        $_.tag_name -ceq "v$version" -and $_.draft
    })
    if ($drafts.Count -ne 1) { throw 'Could not identify the uploaded draft release.' }
    $draft = $drafts[0]
    $asset = @($draft.assets | Where-Object { $_.name -ceq $name })
    if ($asset.Count -ne 1 -or $asset[0].digest -cne "sha256:$hash" -or $asset[0].size -ne (Get-Item $releaseApk).Length) {
        throw 'Uploaded APK digest/size does not match. Leave the draft for inspection.'
    }
    $null = Invoke-ReleaseGitHub -PublicRepo -Arguments @('release', 'edit', "v$version", '--repo', $releaseRepo, '--draft=false', '--latest')
    # Draft download URLs use a temporary untagged path. Verify the canonical URL after publication,
    # together with the same uploaded asset, before changing the installed apps' update pointer.
    $published = Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', "repos/$releaseRepo/releases/$($draft.id)") | ConvertFrom-Json
    $publicAsset = @($published.assets | Where-Object { $_.name -ceq $name })
    if ($published.draft -or $published.tag_name -cne "v$version" -or $publicAsset.Count -ne 1 -or
        $publicAsset[0].id -ne $asset[0].id -or $publicAsset[0].digest -cne "sha256:$hash" -or
        $publicAsset[0].size -ne (Get-Item $releaseApk).Length -or $publicAsset[0].browser_download_url -cne $manifest.apkUrl) {
        throw 'Published release does not match the verified APK/update metadata.'
    }
    $json = ($manifest | ConvertTo-Json -Depth 4) + "`n"
    $content = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
    $body = @{message="Publish update manifest for $version";content=$content;branch='main';sha=$previous.Sha}
    $requestPath = Join-Path $output 'manifest-request.json'
    $body | ConvertTo-Json | Set-Content -LiteralPath $requestPath -Encoding utf8
    $null = Invoke-ReleaseGitHub -PublicRepo -Arguments @('api', '--method', 'PUT', "repos/$releaseRepo/contents/latest.json", '--input', $requestPath, '--jq', '.commit.sha')
    $public = Invoke-RestMethod "https://raw.githubusercontent.com/Valtern/Cravewise-Releases/main/latest.json?versionCode=$versionCode"
    Assert-AndroidReleaseManifest $public $manifest
    Write-Output "Published CraveWise $version ($versionCode) from $sourceSha; APK SHA-256 $hash"
} finally { Pop-Location }
