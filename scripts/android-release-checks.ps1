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
}

function Assert-AndroidReleaseCode([long]$Code, $Previous, [switch]$VerifyOnly) {
    if ($Previous.versionCode -isnot [long] -and $Previous.versionCode -isnot [int]) {
        throw 'Existing update metadata has no numeric versionCode.'
    }
    if (-not $VerifyOnly -and $Code -le $Previous.versionCode) { throw 'Every public APK must increase versionCode.' }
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

function New-AndroidReleaseManifest([string]$Version, [long]$Code, [string]$Hash, [string[]]$Notes) {
    if ($Hash -cnotmatch '^[0-9a-f]{64}$' -or -not $Notes.Count -or ($Notes | Where-Object { -not $_.Trim() })) {
        throw 'Provide a SHA-256 and nonempty release notes.'
    }
    return [ordered]@{
        version = $Version; versionCode = $Code
        apkUrl = "https://github.com/$CraveWiseReleaseRepo/releases/download/v$Version/cravewise-v$Version.apk"
        sha256 = $Hash; releaseNotes = @($Notes)
    }
}

function Assert-AndroidReleaseManifest($Actual, $Expected) {
    foreach ($field in @('version', 'versionCode', 'apkUrl', 'sha256')) {
        if ($Actual.$field -cne $Expected.$field) { throw "Published update metadata has an unexpected $field." }
    }
    if (($Actual.releaseNotes | ConvertTo-Json -Compress) -cne ($Expected.releaseNotes | ConvertTo-Json -Compress)) {
        throw 'Published release notes do not match.'
    }
}
