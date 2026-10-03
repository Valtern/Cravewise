param(
    [string]$Flutter = 'flutter',
    [string]$GitHubCli = 'gh',
    [string]$AndroidBuildTools = "$env:LOCALAPPDATA\Android\sdk\build-tools\36.0.0",
    [string[]]$ReleaseNotes = @('Improved session recovery', 'Saved pantry and meal preferences', 'Android updates in Settings')
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent
$releaseRepo = 'Valtern/Cravewise-Releases'
Push-Location $repo
try {
    if (git status --porcelain) { throw 'Commit all source changes before publishing.' }
    git fetch origin main
    if ($LASTEXITCODE -ne 0) { throw 'Could not fetch merged main.' }
    $sourceSha = (git rev-parse HEAD).Trim()
    if ($sourceSha -ne (git rev-parse origin/main).Trim()) { throw 'Publish only from the exact merged main source.' }
    $versionMatch = [regex]::Match((Get-Content pubspec.yaml -Raw), '(?m)^version:\s*(\d+\.\d+\.\d+)\+(\d+)\s*$')
    if (-not $versionMatch.Success) { throw 'Use a numeric version and Android build code in pubspec.yaml.' }
    $version = $versionMatch.Groups[1].Value
    $versionCode = [int]$versionMatch.Groups[2].Value
    $runs = (& $GitHubCli api "repos/Valtern/Cravewise/actions/runs?head_sha=$sourceSha&event=push&per_page=5" | ConvertFrom-Json).workflow_runs
    if ($LASTEXITCODE -ne 0 -or -not ($runs | Where-Object { $_.name -eq 'CI' -and $_.conclusion -eq 'success' })) { throw 'Merged main CI must pass before publishing.' }
    $health = Invoke-RestMethod 'https://cravewise-api-development.up.railway.app/health'
    $schema = Invoke-RestMethod 'https://cravewise-api-development.up.railway.app/openapi.json'
    if ($health.status -ne 'ok' -or -not ($schema.paths.PSObject.Properties.Name -contains '/api/v1/auth/preferences')) { throw 'Deploy and verify the preference backend before publishing.' }
    try {
        $previous = Invoke-RestMethod 'https://raw.githubusercontent.com/Valtern/Cravewise-Releases/main/latest.json'
    } catch {
        if ([int]$_.Exception.Response.StatusCode -ne 404) { throw }
        $previous = $null
    }
    if ($previous -and $versionCode -le [int]$previous.versionCode) { throw 'Every public APK must increase versionCode.' }
    & $Flutter build apk --release
    if ($LASTEXITCODE -ne 0) { throw 'Signed APK build failed.' }
    $apk = Join-Path $repo 'build\app\outputs\flutter-apk\app-release.apk'
    $badging = & (Join-Path $AndroidBuildTools 'aapt.exe') dump badging $apk
    if ($LASTEXITCODE -ne 0 -or -not ($badging | Select-String "package: name='com.cravewise.cravewise' versionCode='$versionCode' versionName='$version'")) { throw 'APK identity/version does not match the source release.' }
    $verification = & (Join-Path $AndroidBuildTools 'apksigner.bat') verify --print-certs $apk
    if ($LASTEXITCODE -ne 0) { throw 'APK signature verification failed.' }
    if ($verification -match 'Android Debug') { throw 'Never publish an Android debug-signed APK.' }
    $signingProperties = if ($env:CRAVEWISE_SIGNING_PROPERTIES) { $env:CRAVEWISE_SIGNING_PROPERTIES } else { Join-Path (Split-Path $repo -Parent) 'Secrets\CraveWise\signing.properties' }
    $certificatePath = Join-Path (Split-Path $signingProperties -Parent) 'release-certificate.pem'
    $certificate = [Security.Cryptography.X509Certificates.X509Certificate2]::CreateFromPem([IO.File]::ReadAllText($certificatePath))
    try { $expectedCertificate = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($certificate.RawData)).ToLowerInvariant() } finally { $certificate.Dispose() }
    if (-not ($verification | Select-String -SimpleMatch "Signer #1 certificate SHA-256 digest: $expectedCertificate")) { throw 'APK does not use the permanent CraveWise certificate.' }
    $output = Join-Path $repo 'build\releases'
    New-Item -ItemType Directory -Path $output -Force | Out-Null
    $name = "cravewise-v$version.apk"
    $releaseApk = Join-Path $output $name
    Copy-Item -LiteralPath $apk -Destination $releaseApk
    $hash = (Get-FileHash -LiteralPath $releaseApk -Algorithm SHA256).Hash.ToLowerInvariant()
    $checksum = Join-Path $output "$name.sha256"
    [IO.File]::WriteAllText($checksum, "$hash  $name`n")
    $notesPath = Join-Path $output 'release-notes.md'
    [IO.File]::WriteAllText($notesPath, (($ReleaseNotes | ForEach-Object { "- $_" }) -join "`n") + "`n`nPrivate source commit: $sourceSha`n")
    & $GitHubCli release create "v$version" $releaseApk $checksum --repo $releaseRepo --title "CraveWise $version" --notes-file $notesPath --latest
    if ($LASTEXITCODE -ne 0) { throw 'Release creation failed; do not publish the manifest.' }
    $manifest = [ordered]@{version=$version;versionCode=$versionCode;apkUrl="https://github.com/$releaseRepo/releases/download/v$version/$name";sha256=$hash;releaseNotes=$ReleaseNotes}
    $json = ($manifest | ConvertTo-Json -Depth 4) + "`n"
    $content = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
    $existingSha = & $GitHubCli api "repos/$releaseRepo/contents/latest.json" --jq '.sha' 2>$null
    $body = @{message="Publish update manifest for $version";content=$content;branch='main'}
    if ($LASTEXITCODE -eq 0) { $body.sha = $existingSha.Trim() }
    $requestPath = Join-Path $output 'manifest-request.json'
    $body | ConvertTo-Json | Set-Content -LiteralPath $requestPath -Encoding utf8
    & $GitHubCli api --method PUT "repos/$releaseRepo/contents/latest.json" --input $requestPath --jq '.commit.sha'
    if ($LASTEXITCODE -ne 0) { throw 'Manifest publication failed. Release exists; repair metadata before publishing another version.' }
    $public = Invoke-RestMethod "https://raw.githubusercontent.com/Valtern/Cravewise-Releases/main/latest.json?versionCode=$versionCode"
    if ($public.sha256 -ne $hash -or $public.versionCode -ne $versionCode) { throw 'Public update metadata does not match the release.' }
    Write-Output "Published CraveWise $version ($versionCode) from $sourceSha; APK SHA-256 $hash"
} finally { Pop-Location }
