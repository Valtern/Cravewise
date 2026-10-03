# No network, signing secrets, or public writes. Runs in PRs and before release jobs.
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/android-release-checks.ps1"
$passed = 0
function Test-ReleaseCase([string]$Name, [scriptblock]$Body, [switch]$Reject) {
    $rejected = $false
    try { & $Body } catch { $rejected = $true; $reason = $_.Exception.Message }
    if ($rejected -ne [bool]$Reject) { throw "Release regression failed: $Name ($reason)" }
    $script:passed++
}
$head = 'a' * 40
$run = @{ id = 1; path = '.github/workflows/ci.yml'; head_sha = $head; head_branch = 'main'; event = 'push'; status = 'completed'; conclusion = 'success' }
Test-ReleaseCase 'verified main' { Assert-AndroidReleaseSource $head $head @($run) }
Test-ReleaseCase 'unmerged source' { Assert-AndroidReleaseSource $head ('b' * 40) @($run) } -Reject
Test-ReleaseCase 'missing main CI' { Assert-AndroidReleaseSource $head $head @() } -Reject
foreach ($field in @('path', 'head_sha', 'head_branch', 'event', 'status', 'conclusion')) {
    $bad = $run.Clone(); $bad[$field] = 'unexpected'
    Test-ReleaseCase "CI $field" { Assert-AndroidReleaseSource $head $head @($bad) } -Reject
}
$later = $run.Clone(); $later.id = 2; $later.status = 'in_progress'
Test-ReleaseCase 'newer CI incomplete' { Assert-AndroidReleaseSource $head $head @($run, $later) } -Reject
Test-ReleaseCase 'requested version' { $null = Get-AndroidReleaseVersion 'version: 0.2.2+4' '0.2.2' }
Test-ReleaseCase 'wrong requested version' { $null = Get-AndroidReleaseVersion 'version: 0.2.2+4' '0.2.3' } -Reject
foreach ($version in @('0.2.2', '0.2.2+0', '0.2.2+2100000001', 'bad+4')) {
    Test-ReleaseCase "invalid version $version" { $null = Get-AndroidReleaseVersion "version: $version" '' } -Reject
}
Test-ReleaseCase 'increasing code' { Assert-AndroidReleaseCode 4 @{versionCode = 3} }
Test-ReleaseCase 'reused code' { Assert-AndroidReleaseCode 3 @{versionCode = 3} } -Reject
Test-ReleaseCase 'decreased code' { Assert-AndroidReleaseCode 2 @{versionCode = 3} } -Reject
Test-ReleaseCase 'string manifest code' { Assert-AndroidReleaseCode 4 @{versionCode = '3'} } -Reject
Test-ReleaseCase 'verify current code without publication' { Assert-AndroidReleaseCode 3 @{versionCode = 3} -VerifyOnly }
$health = @{status = 'ok'}
$schema = @{paths = @{'/api/v1/auth/preferences' = @{get = @{responses = @{}}; put = @{responses = @{}}}}}
Test-ReleaseCase 'live preference contract' { Assert-AndroidReleaseBackend $health $schema }
Test-ReleaseCase 'unhealthy backend' { Assert-AndroidReleaseBackend @{status = 'error'} $schema } -Reject
Test-ReleaseCase 'old backend' { Assert-AndroidReleaseBackend $health @{paths = @{}} } -Reject
Test-ReleaseCase 'missing preference PUT' { Assert-AndroidReleaseBackend $health @{paths = @{'/api/v1/auth/preferences' = @{get = @{responses = @{}}}}} } -Reject
$badging = "package: name='com.cravewise.cravewise' versionCode='4' versionName='0.2.2'"
$signature = "Signer #1 certificate SHA-256 digest: $CraveWiseCertificate"
Test-ReleaseCase 'permanent APK' { Assert-AndroidReleaseApk $badging $signature '0.2.2' 4 }
Test-ReleaseCase 'wrong package' { Assert-AndroidReleaseApk ($badging.Replace('com.cravewise.cravewise', 'com.other.app')) $signature '0.2.2' 4 } -Reject
Test-ReleaseCase 'wrong APK code' { Assert-AndroidReleaseApk $badging $signature '0.2.2' 5 } -Reject
Test-ReleaseCase 'wrong APK version' { Assert-AndroidReleaseApk $badging $signature '0.2.3' 4 } -Reject
Test-ReleaseCase 'debug signing' { Assert-AndroidReleaseApk $badging "Android Debug`n$signature" '0.2.2' 4 } -Reject
Test-ReleaseCase 'different certificate' { Assert-AndroidReleaseApk $badging $signature.Replace($CraveWiseCertificate, ('0' * 64)) '0.2.2' 4 } -Reject
Test-ReleaseCase 'extra signer' { Assert-AndroidReleaseApk $badging "$signature`nSigner #2 certificate SHA-256 digest: $CraveWiseCertificate" '0.2.2' 4 } -Reject
$manifest = New-AndroidReleaseManifest '0.2.2' 4 ('a' * 64) @('Release check')
Test-ReleaseCase 'updater JSON contract' { Assert-AndroidReleaseManifest ($manifest | ConvertTo-Json | ConvertFrom-Json) $manifest }
foreach ($field in @('version', 'versionCode', 'apkUrl', 'sha256', 'releaseNotes')) {
    $bad = [ordered]@{}; foreach ($key in $manifest.Keys) { $bad[$key] = $manifest[$key] }; $bad[$field] = 'unexpected'
    Test-ReleaseCase "metadata $field mismatch" { Assert-AndroidReleaseManifest $bad $manifest } -Reject
}
Test-ReleaseCase 'malformed checksum' { $null = New-AndroidReleaseManifest '0.2.2' 4 'bad' @('Notes') } -Reject
Test-ReleaseCase 'missing notes' { $null = New-AndroidReleaseManifest '0.2.2' 4 ('a' * 64) @() } -Reject

# Execute the actual publisher with stubbed tools; check dry-run has no writes,
# source/publishing credentials are separated, and uploaded corruption stops latest.json.
$fixture = Join-Path ([IO.Path]::GetTempPath()) ('cravewise-release-test-' + [guid]::NewGuid())
$savedSource = $env:GH_TOKEN; $savedPublic = $env:CRAVEWISE_RELEASE_TOKEN; $savedActions = $env:GITHUB_ACTIONS
try {
    New-Item -ItemType Directory -Path "$fixture/scripts", "$fixture/build/app/outputs/flutter-apk" -Force | Out-Null
    Copy-Item -LiteralPath "$PSScriptRoot/publish-android-release.ps1", "$PSScriptRoot/android-release-checks.ps1" -Destination "$fixture/scripts"
    Set-Content -LiteralPath "$fixture/pubspec.yaml" -Value 'version: 0.2.2+4'
    $testApk = Join-Path $fixture 'build/app/outputs/flutter-apk/app-release.apk'
    [IO.File]::WriteAllText($testApk, 'test APK fixture')
    $mockState = @{Digest = (Get-FileHash $testApk -Algorithm SHA256).Hash.ToLowerInvariant(); Writes = @(); CorruptUpload = $false; Manifest = $null; SourceStatus = 404}
    $env:GH_TOKEN = 'test-source-credential'; $env:CRAVEWISE_RELEASE_TOKEN = 'github_pat_test_fixture'; $env:GITHUB_ACTIONS = 'true'
    function git { if ($args[0] -eq 'rev-parse') { return $head }; $global:LASTEXITCODE = 0 }
    function Mock-Flutter { $global:LASTEXITCODE = 0; return 'build complete' }
    function aapt.exe { $global:LASTEXITCODE = 0; return $badging }
    function aapt { $global:LASTEXITCODE = 0; return $badging }
    function apksigner.bat { $global:LASTEXITCODE = 0; return $signature }
    function apksigner { $global:LASTEXITCODE = 0; return $signature }
    function Join-Path {
        param([string]$Path, [string]$ChildPath)
        if ($Path -eq 'mock-tools') { return $ChildPath }
        return Microsoft.PowerShell.Management\Join-Path $Path $ChildPath
    }
    function Invoke-RestMethod {
        if ($args[0] -like '*/health') { return $health }
        if ($args[0] -like '*/openapi.json') { return $schema }
        return $mockState.Manifest
    }
    function Invoke-WebRequest { return @{StatusCode = $mockState.SourceStatus} }
    function Mock-GitHub {
        $global:LASTEXITCODE = 0
        $cmd = $args -join ' '
        $source = $cmd -match 'repos/Valtern/Cravewise/'
        if ($env:GH_TOKEN -cne $(if ($source) { 'test-source-credential' } else { 'github_pat_test_fixture' })) { throw 'Incorrect credential route.' }
        if ($cmd -match '/commits/main') { return $head }
        if ($cmd -match '/actions/runs') { return (@{workflow_runs = @($run)} | ConvertTo-Json -Depth 6) }
        if ($cmd -match 'contents/README.md') { return (@{sha = 'readme'; content = 'UmVhZG1l'} | ConvertTo-Json) }
        if ($cmd -match '/git/blobs') { return 'readme' }
        if ($cmd -match '--method PUT') {
            $mockState.Writes += 'manifest'
            $request = Get-Content $args[([array]::IndexOf($args, '--input') + 1)] -Raw | ConvertFrom-Json
            $mockState.Manifest = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($request.content)) | ConvertFrom-Json
            return 'manifest commit'
        }
        if ($cmd -match 'contents/latest.json') {
            return (@{sha = 'previous'; content = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{"versionCode":3}'))} | ConvertTo-Json)
        }
        if ($cmd -match 'releases/tags/') {
            $digest = if ($mockState.CorruptUpload) { '0' * 64 } else { $mockState.Digest }
            return (@{assets = @(@{name = 'cravewise-v0.2.2.apk'; digest = "sha256:$digest"; size = (Get-Item $testApk).Length; browser_download_url = $manifest.apkUrl})} | ConvertTo-Json -Depth 6)
        }
        if ($cmd -match '^release create') { $mockState.Writes += 'draft'; return 'draft created' }
        if ($cmd -match '^release edit') { $mockState.Writes += 'publish'; return 'release published' }
        throw 'Unexpected GitHub operation.'
    }
    $publisher = Join-Path $fixture 'scripts/publish-android-release.ps1'
    Test-ReleaseCase 'shared publisher dry run' {
        $null = & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check' -VerifyOnly
        if ($mockState.Writes.Count) { throw 'Dry run wrote public state.' }
    }
    Test-ReleaseCase 'shared publication order and credential separation' {
        $null = & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check'
        if (($mockState.Writes -join ',') -cne 'draft,publish,manifest') { throw 'Incorrect publication order.' }
    }
    $mockState.Writes = @(); $mockState.CorruptUpload = $true
    Test-ReleaseCase 'uploaded checksum mismatch' {
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check'
    } -Reject
    if (($mockState.Writes -join ',') -cne 'draft') { throw 'Corrupt upload reached public release/manifest.' }
    $env:CRAVEWISE_RELEASE_TOKEN = 'ghp_test_fixture'
    Test-ReleaseCase 'classic publishing credential rejected' {
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check' -VerifyOnly
    } -Reject
    $env:CRAVEWISE_RELEASE_TOKEN = 'github_pat_test_fixture'; $mockState.SourceStatus = 200
    Test-ReleaseCase 'publishing credential with private source access rejected' {
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check' -VerifyOnly
    } -Reject
} finally {
    $env:GH_TOKEN = $savedSource; $env:CRAVEWISE_RELEASE_TOKEN = $savedPublic; $env:GITHUB_ACTIONS = $savedActions
    # Only the exact directory created above is removed.
    if ($fixture -like ([IO.Path]::GetTempPath() + 'cravewise-release-test-*')) { Remove-Item -LiteralPath $fixture -Recurse -Force }
}
Write-Output "$passed Android release safety checks passed. No public release was created."
