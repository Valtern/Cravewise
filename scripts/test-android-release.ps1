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
$previous = @{version = '0.2.1'; versionCode = 3}
$candidate = @{Version = '0.2.2'; Code = 4}
Test-ReleaseCase 'new releasable version' { if (-not (Test-AndroidReleaseCandidate $candidate $previous)) { throw 'Release skipped.' } }
Test-ReleaseCase 'unchanged version is a no-op' { if (Test-AndroidReleaseCandidate @{Version = '0.2.1'; Code = 3} $previous) { throw 'Duplicate selected.' } }
Test-ReleaseCase 'code increase without version increase' { Test-AndroidReleaseCandidate @{Version = '0.2.1'; Code = 4} $previous } -Reject
Test-ReleaseCase 'version increase without code increase' { Test-AndroidReleaseCandidate @{Version = '0.2.2'; Code = 3} $previous } -Reject
Test-ReleaseCase 'regressing release' { Test-AndroidReleaseCandidate @{Version = '0.2.0'; Code = 2} $previous } -Reject
Test-ReleaseCase 'regressing version despite higher code' { Test-AndroidReleaseCandidate @{Version = '0.2.0'; Code = 4} $previous } -Reject
Test-ReleaseCase 'missing previous version' { Test-AndroidReleaseCandidate $candidate @{versionCode = 3} } -Reject
Test-ReleaseCase 'invalid previous code' { Test-AndroidReleaseCandidate $candidate @{version = '0.2.1'; versionCode = '3'} } -Reject
Test-ReleaseCase 'verify-only current version' { Assert-AndroidReleaseVersion '0.2.1' 3 $previous -VerifyOnly }
# Every merge, regardless of changed paths, gets a build-time release.
foreach ($source in @(@{Version='0.2.4';Code=6}, @{Version='0.2.1';Code=1})) {
    Test-ReleaseCase 'next patch and monotonic code without source bump' {
        $plan = Get-AndroidAutomaticRelease $source @{version='0.2.4';versionCode=6} $head
        if ($plan.Version -cne '0.2.5' -or $plan.Code -ne 7) { throw 'Wrong automatic patch.' }
    }
}
Test-ReleaseCase 'multi-digit patch' {
    $plan = Get-AndroidAutomaticRelease @{Version='0.2.4';Code=6} @{version='0.2.9';versionCode=11} $head
    if ($plan.Version -cne '0.2.10' -or $plan.Code -ne 12) { throw 'Patch rollover changed minor.' }
}
foreach ($milestone in @('0.3.0','0.7.0','1.0.0')) {
    Test-ReleaseCase "explicit milestone $milestone" {
        $plan = Get-AndroidAutomaticRelease @{Version=$milestone;Code=20} @{version='0.2.9';versionCode=11} $head
        if ($plan.Version -cne $milestone -or $plan.Code -ne 20) { throw 'Milestone ignored.' }
    }
}
Test-ReleaseCase 'CI replay does not increment same SHA' {
    if (Get-AndroidAutomaticRelease @{Version='0.2.4';Code=6} @{version='0.2.5';versionCode=7;sourceCommit=$head} $head) { throw 'Replay incremented.' }
}
Test-ReleaseCase 'new SHA increments despite unchanged pubspec' {
    $plan = Get-AndroidAutomaticRelease @{Version='0.2.4';Code=6} @{version='0.2.5';versionCode=7;sourceCommit=('b'*40)} $head
    if ($plan.Version -cne '0.2.6' -or $plan.Code -ne 8) { throw 'Next merge skipped.' }
}
Test-ReleaseCase 'exhausted Android code fails before build' {
    Get-AndroidAutomaticRelease @{Version='0.2.4';Code=6} @{version='0.2.5';versionCode=2100000000} $head
} -Reject
Test-ReleaseCase 'malformed source identity rejected' {
    Get-AndroidAutomaticRelease @{Version='0.2.4';Code=6} @{version='0.2.5';versionCode=7;sourceCommit='bad'} $head
} -Reject
Test-ReleaseCase 'PR customer notes only, stop before private section' {
    $notes = @(Get-AndroidPullRequestNotes @{title='Title';body="## Customer release notes`n- First change`n- Second change`n`n## Internal details`nPrivate"})
    if (($notes -join '|') -cne 'First change|Second change') { throw 'Private body copied.' }
}
Test-ReleaseCase 'PR title fallback without manual notes' {
    $notes = @(Get-AndroidPullRequestNotes @{title='Improve reliability';body='Private details'})
    if ($notes[0] -cne 'CraveWise update: Improve reliability') { throw 'Fallback changed.' }
}
foreach ($badNotesBody in @("## Customer release notes`n", "## Customer release notes`nUnstructured")) {
    Test-ReleaseCase 'malformed explicit PR notes fail clearly' { Get-AndroidPullRequestNotes @{title='Title';body=$badNotesBody} } -Reject
}
$mergedPr = @{number = 17; title = 'Release check'; body = "## Customer release notes`n- Release check"; merged_at = '2026-10-03'; merge_commit_sha = $head; base = @{ref = 'main'}}
Test-ReleaseCase 'merged main PR selected' { if (-not (Test-AndroidReleaseMerged $head @($mergedPr))) { throw 'Merged PR missed.' } }
Test-ReleaseCase 'direct main push rejected' { if (Test-AndroidReleaseMerged $head @()) { throw 'Direct push selected.' } }
foreach ($field in @('merged_at', 'merge_commit_sha', 'base')) {
    $badPr = $mergedPr.Clone(); $badPr[$field] = $(if ($field -eq 'base') { @{ref = 'experimental'} } else { '' })
    Test-ReleaseCase "invalid merged PR $field" { if (Test-AndroidReleaseMerged $head @($badPr)) { throw 'Unmerged source selected.' } }
}
Test-ReleaseCase 'committed customer notes' { if (@(Get-AndroidReleaseNotes "# 0.2.2`n`n- First change`n- Second change" '0.2.2').Count -ne 2) { throw 'Notes lost.' } }
foreach ($notes in @("# 0.2.1`n- Change", '# 0.2.2', "# 0.2.2`n- ", "# 0.2.2`nUnstructured text", "# 0.2.2`n- Change`n# 0.2.3")) {
    Test-ReleaseCase 'invalid release notes' { Get-AndroidReleaseNotes $notes '0.2.2' } -Reject
}
$health = @{status = 'ok'}
$schema = @{
    paths = @{'/api/v1/auth/preferences' = @{get = @{responses = @{}}; put = @{responses = @{}}}}
    components = @{schemas = @{
        MealSearchConstraints = @{properties = @{search_mode = @{default = 'ordinary'; enum = @('ordinary', 'experimental')}}}
        RecommendationResponse = @{properties = @{applied_search_mode = @{enum = @('ordinary', 'experimental')}}}
    }}
}
Test-ReleaseCase 'live preference contract' { Assert-AndroidReleaseBackend $health $schema }
Test-ReleaseCase 'unhealthy backend' { Assert-AndroidReleaseBackend @{status = 'error'} $schema } -Reject
Test-ReleaseCase 'old backend' { Assert-AndroidReleaseBackend $health @{paths = @{}} } -Reject
Test-ReleaseCase 'missing preference PUT' { Assert-AndroidReleaseBackend $health @{paths = @{'/api/v1/auth/preferences' = @{get = @{responses = @{}}}}} } -Reject
Test-ReleaseCase 'missing source-aware contract' { Assert-AndroidReleaseBackend $health @{paths = $schema.paths} } -Reject
$badging = "package: name='com.cravewise.cravewise' versionCode='4' versionName='0.2.2'"
$signature = "Signer #1 certificate SHA-256 digest: $CraveWiseCertificate"
Test-ReleaseCase 'permanent APK' { Assert-AndroidReleaseApk $badging $signature '0.2.2' 4 }
Test-ReleaseCase 'wrong package' { Assert-AndroidReleaseApk ($badging.Replace('com.cravewise.cravewise', 'com.other.app')) $signature '0.2.2' 4 } -Reject
Test-ReleaseCase 'wrong APK code' { Assert-AndroidReleaseApk $badging $signature '0.2.2' 5 } -Reject
Test-ReleaseCase 'wrong APK version' { Assert-AndroidReleaseApk $badging $signature '0.2.3' 4 } -Reject
Test-ReleaseCase 'debug signing' { Assert-AndroidReleaseApk $badging "Android Debug`n$signature" '0.2.2' 4 } -Reject
Test-ReleaseCase 'different certificate' { Assert-AndroidReleaseApk $badging $signature.Replace($CraveWiseCertificate, ('0' * 64)) '0.2.2' 4 } -Reject
Test-ReleaseCase 'extra signer' { Assert-AndroidReleaseApk $badging "$signature`nSigner #2 certificate SHA-256 digest: $CraveWiseCertificate" '0.2.2' 4 } -Reject
$manifest = New-AndroidReleaseManifest '0.2.2' 4 ('a' * 64) @('Release check') $head 17
Test-ReleaseCase 'updater JSON contract' { Assert-AndroidReleaseManifest ($manifest | ConvertTo-Json | ConvertFrom-Json) $manifest }
foreach ($field in @('version', 'versionCode', 'apkUrl', 'sha256', 'releaseNotes', 'sourceCommit', 'sourcePr')) {
    $bad = [ordered]@{}; foreach ($key in $manifest.Keys) { $bad[$key] = $manifest[$key] }; $bad[$field] = 'unexpected'
    Test-ReleaseCase "metadata $field mismatch" { Assert-AndroidReleaseManifest $bad $manifest } -Reject
}
Test-ReleaseCase 'malformed checksum' { $null = New-AndroidReleaseManifest '0.2.2' 4 'bad' @('Notes') } -Reject
Test-ReleaseCase 'missing notes' { $null = New-AndroidReleaseManifest '0.2.2' 4 ('a' * 64) @() } -Reject
Test-ReleaseCase 'notes exceed updater count limit' { $null = New-AndroidReleaseManifest '0.2.2' 4 ('a' * 64) (@('Note') * 11) } -Reject
Test-ReleaseCase 'notes exceed updater length limit' { $null = New-AndroidReleaseManifest '0.2.2' 4 ('a' * 64) @(('x' * 241)) } -Reject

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
    $mockState = @{Digest = (Get-FileHash $testApk -Algorithm SHA256).Hash.ToLowerInvariant(); Writes = @(); Builds = 0; Previous = $previous; Pulls = @($mergedPr); CorruptUpload = $false; BadPublicUrl = $false; PublishedDraft = $false; CorruptPublicUpload = $false; Manifest = $null; SourceStatus = 404; ExistingSource = ''; Main = $head; BuildArgs = @()}
    $env:GH_TOKEN = 'test-source-credential'; $env:CRAVEWISE_RELEASE_TOKEN = 'github_pat_test_fixture'; $env:GITHUB_ACTIONS = 'true'
    function git { if ($args[0] -eq 'rev-parse') { return $head }; $global:LASTEXITCODE = 0 }
    function Mock-Flutter { $mockState.BuildArgs = @($args); $mockState.Builds++; $global:LASTEXITCODE = 0; return 'build complete' }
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
        if ($cmd -match '/commits/main') { return $mockState.Main }
        if ($cmd -match '/commits/.*/pulls') { return ConvertTo-Json -InputObject @($mockState.Pulls) -Depth 6 }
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
            return (@{sha = 'previous'; content = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($mockState.Previous | ConvertTo-Json)))} | ConvertTo-Json)
        }
        if ($cmd -match '/releases\?per_page=100') {
            $digest = if ($mockState.CorruptUpload) { '0' * 64 } else { $mockState.Digest }
            return (ConvertTo-Json -InputObject @(@{id = 122; tag_name = 'v0.2.1'; body = $mockState.ExistingSource; draft = $false; assets = @()}, @{id = 123; tag_name = 'v0.2.2'; draft = $true; assets = @(@{id = 456; name = 'cravewise-v0.2.2.apk'; digest = "sha256:$digest"; size = (Get-Item $testApk).Length; browser_download_url = 'https://github.com/Valtern/Cravewise-Releases/releases/download/untagged-test/cravewise-v0.2.2.apk'})}) -Depth 6)
        }
        if ($cmd -match '/releases/123$') {
            $url = if ($mockState.BadPublicUrl) { 'https://example.com/wrong.apk' } else { $manifest.apkUrl }
            $digest = if ($mockState.CorruptPublicUpload) { '0' * 64 } else { $mockState.Digest }
            return (@{id = 123; tag_name = 'v0.2.2'; draft = $mockState.PublishedDraft; assets = @(@{id = 456; name = 'cravewise-v0.2.2.apk'; digest = "sha256:$digest"; size = (Get-Item $testApk).Length; browser_download_url = $url})} | ConvertTo-Json -Depth 6)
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
    $mockState.Writes = @()
    Test-ReleaseCase 'automatic publication uses shared publisher' {
        $null = & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check' -Automatic
        if (($mockState.Writes -join ',') -cne 'draft,publish,manifest') { throw 'Automatic publication order changed.' }
    }
    $mockState.Writes = @(); $mockState.Builds = 0; $mockState.Previous = @{version = '0.2.2'; versionCode = 4; sourceCommit = $head; sourcePr = 17}
    Test-ReleaseCase 'automatic rerun skips duplicate without build or writes' {
        $null = & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check' -Automatic
        if ($mockState.Writes.Count -or $mockState.Builds) { throw 'Duplicate built or published.' }
    }
    Test-ReleaseCase 'same SHA interrupted publication refuses another version' {
        $mockState.Previous = $previous
        $mockState.ExistingSource = "Private source commit: $head"
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -Automatic
    } -Reject
    if ($mockState.Writes.Count -or $mockState.Builds) { throw 'Interrupted release was duplicated.' }
    $mockState.ExistingSource = ''
    Test-ReleaseCase 'automatic build overrides version without changing pubspec' {
        Set-Content -LiteralPath "$fixture/pubspec.yaml" -Value 'version: 0.2.0+1'
        $mockState.Previous = $previous
        $null = & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -Automatic
        if (($mockState.BuildArgs -join ' ') -cne 'build apk --release --build-name 0.2.2 --build-number 4') { throw 'Build override missing.' }
        if ((Get-Content "$fixture/pubspec.yaml" -Raw).Trim() -cne 'version: 0.2.0+1') { throw 'Source mutated.' }
        if ($mockState.Manifest.sourceCommit -cne $head -or $mockState.Manifest.sourcePr -ne 17) { throw 'Release identity missing.' }
    }
    Set-Content -LiteralPath "$fixture/pubspec.yaml" -Value 'version: 0.2.2+4'
    $mockState.Writes = @(); $mockState.Builds = 0; $mockState.Main = 'b' * 40
    Test-ReleaseCase 'superseded automatic CI rejects before build' {
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -Automatic
    } -Reject
    if ($mockState.Writes.Count -or $mockState.Builds) { throw 'Superseded source built.' }
    $mockState.Main = $head
    $mockState.Previous = $previous; $mockState.Pulls = @()
    Test-ReleaseCase 'automatic publisher rejects direct push' {
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check' -Automatic
    } -Reject
    if ($mockState.Writes.Count -or $mockState.Builds) { throw 'Unmerged source reached build/publication.' }
    $mockState.Pulls = @($mergedPr)
    $mockState.Writes = @(); $mockState.CorruptUpload = $true
    Test-ReleaseCase 'uploaded checksum mismatch' {
        & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check'
    } -Reject
    if (($mockState.Writes -join ',') -cne 'draft') { throw 'Corrupt upload reached public release/manifest.' }
    $mockState.CorruptUpload = $false
    foreach ($failure in @('BadPublicUrl', 'PublishedDraft', 'CorruptPublicUpload')) {
        $mockState.Writes = @(); $mockState[$failure] = $true
        Test-ReleaseCase "published metadata rejected for $failure" {
            & $publisher -Flutter Mock-Flutter -GitHubCli Mock-GitHub -AndroidBuildTools mock-tools -ReleaseVersion '0.2.2' -ReleaseNotes 'Release check'
        } -Reject
        if (($mockState.Writes -join ',') -cne 'draft,publish') { throw 'Invalid published asset changed latest.json.' }
        $mockState[$failure] = $false
    }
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
