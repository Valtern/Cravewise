# Public certificate fingerprint, pinned independently of the supplied keystore.
$CraveWiseCertificate = '5ef00fdc584af963683125b4b417deff2fcc3675225968b56f3b76810c316657'
$CraveWiseReleaseRepo = 'Valtern/Cravewise-Releases'

function Get-AndroidReleaseVersion([string]$Pubspec, [string]$RequestedVersion) {
    $match = [regex]::Match($Pubspec, '(?m)^version:\s*(\d+\.\d+\.\d+)\+(\d+)\s*$')
    if (-not $match.Success) { throw 'Use a numeric version and Android build code in pubspec.yaml.' }
    $version = $match.Groups[1].Value
    $code = [long]$match.Groups[2].Value
    if ($code -lt 1 -or $code -gt 2100000000) { throw 'Invalid Android versionCode.' }
    if ($RequestedVersion -and $RequestedVersion -cne $version) { throw 'Requested version does not match pubspec.yaml.' }
    return @{ Version = $version; Code = $code }
}

function Assert-AndroidReleaseSource([string]$Head, [string]$Main, $Runs) {
    if ($Head -cne $Main) { throw 'Publish only from the exact merged main source.' }
    $ci = @($Runs | Where-Object {
        $_.path -eq '.github/workflows/ci.yml' -and $_.head_sha -eq $Head -and
        $_.head_branch -eq 'main' -and $_.event -eq 'push'
    } | Sort-Object id -Descending | Select-Object -First 1)
    if ($ci.Count -ne 1 -or $ci[0].status -ne 'completed' -or $ci[0].conclusion -ne 'success') {
        throw 'The latest main CI run for this source must pass before publishing.'
    }
}

function Assert-AndroidReleaseBackend($Health, $Schema) {
    $preferences = $Schema.paths.'/api/v1/auth/preferences'
    if ($Health.status -ne 'ok' -or -not $preferences.get -or -not $preferences.put) {
        throw 'Deploy the healthy GET/PUT preference backend before publishing.'
    }
    $mode = $Schema.components.schemas.MealSearchConstraints.properties.search_mode
    $applied = $Schema.components.schemas.RecommendationResponse.properties.applied_search_mode
    if ($mode.default -cne 'ordinary' -or $mode.enum -cnotcontains 'ordinary' -or
        $mode.enum -cnotcontains 'experimental' -or $applied.enum -cnotcontains 'experimental') {
        throw 'Deploy the compatible Ordinary/Experimental search backend before publishing.'
    }
}

function Assert-AndroidReleaseCode([long]$Code, $Previous, [switch]$VerifyOnly) {
    if ($Previous.versionCode -isnot [long] -and $Previous.versionCode -isnot [int]) {
        throw 'Existing update metadata has no numeric versionCode.'
    }
    if (-not $VerifyOnly -and $Code -le $Previous.versionCode) { throw 'Every public APK must increase versionCode.' }
}

function Assert-AndroidReleaseVersion([string]$Version, [long]$Code, $Previous, [switch]$VerifyOnly) {
    Assert-AndroidReleaseCode $Code $Previous -VerifyOnly:$VerifyOnly
    if ($Previous.version -notmatch '^\d+\.\d+\.\d+$' -or $Previous.versionCode -lt 1 -or $Previous.versionCode -gt 2100000000) {
        throw 'Existing update metadata has an invalid version.'
    }
    if (-not $VerifyOnly -and [version]$Version -le [version]$Previous.version) {
        throw 'Every public APK must increase both released version and versionCode.'
    }
}

function Test-AndroidReleaseCandidate($Release, $Previous) {
    Assert-AndroidReleaseVersion $Release.Version $Release.Code $Previous -VerifyOnly
    if ($Release.Version -ceq $Previous.version -and $Release.Code -eq $Previous.versionCode) { return $false }
    Assert-AndroidReleaseVersion $Release.Version $Release.Code $Previous
    return $true
}

function Get-AndroidAutomaticRelease($Source, $Previous, [string]$Head) {
    if ($Head -cnotmatch '^[0-9a-f]{40}$') { throw 'Release identity requires an exact source SHA.' }
    Assert-AndroidReleaseVersion $Source.Version $Source.Code $Previous -VerifyOnly
    if ($Previous.sourceCommit -and $Previous.sourceCommit -cnotmatch '^[0-9a-f]{40}$') {
        throw 'Existing release source identity is malformed.'
    }
    if ($Previous.sourceCommit -ceq $Head) { return $null }
    $public = [version]$Previous.version
    $patch = "$($public.Major).$($public.Minor).$($public.Build + 1)"
    $version = if ([version]$Source.Version -gt [version]$patch) { $Source.Version } else { $patch }
    $code = [Math]::Max([long]$Source.Code, [long]$Previous.versionCode + 1)
    if ($code -gt 2100000000) { throw 'Android versionCode space is exhausted.' }
    # Validate numeric multi-digit SemVer and Android limits before any build.
    $null = Get-AndroidReleaseVersion "version: $version+$code" ''
    Assert-AndroidReleaseVersion $version $code $Previous
    return @{Version = $version; Code = $code}
}

function Get-AndroidPullRequestNotes($PullRequest) {
    # Optional exact H2 section. Stop at the next heading; only plain bullets
    # enter the public repository. Never copy the full private PR body.
    $section = [regex]::Match([string]$PullRequest.body,
        '(?ims)^## Customer release notes\s*\r?\n(.*?)(?=^#{1,6} |\z)')
    if ($section.Success) {
        $lines = @($section.Groups[1].Value -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        if (@($lines | Where-Object { $_ -notmatch '^- \S' }).Count) { throw 'Customer release notes must contain plain bullet notes only.' }
        $notes = @($lines | ForEach-Object { $_.Substring(2) })
    } else {
        $title = ([string]$PullRequest.title -replace '[\r\n\x00-\x1f]', ' ').Trim()
        if (-not $title) { throw 'A merged PR needs a title or customer release notes.' }
        $notes = @("CraveWise update: " + $title.Substring(0, [Math]::Min(220, $title.Length)))
    }
    Assert-AndroidReleaseNotes $notes
    return $notes
}

function Test-AndroidReleaseMerged([string]$Head, $PullRequests) {
    return @($PullRequests | Where-Object {
        $_.merged_at -and $_.base.ref -eq 'main' -and $_.merge_commit_sha -ceq $Head
    }).Count -gt 0
}

function Get-AndroidReleaseNotes([string]$Markdown, [string]$Version) {
    $lines = @($Markdown -split '\r?\n' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($lines.Count -lt 2 -or $lines[0] -cne "# $Version" -or @($lines | Select-Object -Skip 1 | Where-Object { $_ -notmatch '^- \S' }).Count) {
        throw 'release-notes.md must name the pubspec version and contain nonempty customer bullet notes.'
    }
    $notes = @($lines | Select-Object -Skip 1 | ForEach-Object { $_.Substring(2) })
    Assert-AndroidReleaseNotes $notes
    return $notes
}

function Assert-AndroidReleaseNotes([string[]]$Notes) {
    if (-not $Notes.Count -or $Notes.Count -gt 10 -or @($Notes | Where-Object { -not $_.Trim() -or $_.Length -gt 240 }).Count) {
        throw 'Provide 1-10 nonempty release notes, each at most 240 characters, for the installed updater.'
    }
}

function Assert-AndroidReleaseApk([string]$Badging, [string]$Signature, [string]$Version, [long]$Code) {
    $package = [regex]::Match($Badging, "(?m)^package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'")
    if (-not $package.Success -or $package.Groups[1].Value -cne 'com.cravewise.cravewise' -or
        $package.Groups[2].Value -cne "$Code" -or $package.Groups[3].Value -cne $Version) {
        throw 'APK package/version does not match the intended release.'
    }
    $signers = [regex]::Matches($Signature, '(?m)^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})\s*$')
    if ($Signature -match 'Android Debug' -or $signers.Count -ne 1 -or
        $signers[0].Groups[1].Value.ToLowerInvariant() -cne $CraveWiseCertificate) {
        throw 'APK must use only the permanent CraveWise signing certificate.'
    }
}

function New-AndroidReleaseManifest([string]$Version, [long]$Code, [string]$Hash, [string[]]$Notes, [string]$SourceCommit = '', [int]$SourcePr = 0) {
    if ($Hash -cnotmatch '^[0-9a-f]{64}$') { throw 'Provide a SHA-256.' }
    Assert-AndroidReleaseNotes $Notes
    $manifest = [ordered]@{
        version = $Version; versionCode = $Code
        apkUrl = "https://github.com/$CraveWiseReleaseRepo/releases/download/v$Version/cravewise-v$Version.apk"
        sha256 = $Hash; releaseNotes = @($Notes)
    }
    if ($SourceCommit) {
        if ($SourceCommit -cnotmatch '^[0-9a-f]{40}$' -or $SourcePr -lt 1) { throw 'Invalid merged release traceability.' }
        $manifest.sourceCommit = $SourceCommit
        $manifest.sourcePr = $SourcePr
    }
    return $manifest
}

function Assert-AndroidReleaseManifest($Actual, $Expected) {
    foreach ($field in @('version', 'versionCode', 'apkUrl', 'sha256', 'sourceCommit', 'sourcePr')) {
        if ($Actual.$field -cne $Expected.$field) { throw "Published update metadata has an unexpected $field." }
    }
    if (($Actual.releaseNotes | ConvertTo-Json -Compress) -cne ($Expected.releaseNotes | ConvertTo-Json -Compress)) {
        throw 'Published release notes do not match.'
    }
}
