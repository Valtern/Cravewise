param([ValidateSet('start','stop','rebuild')][string]$Action='start')
$ErrorActionPreference='Stop'
$studyRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Set-Location -LiteralPath $studyRoot
$studyPidFile=Join-Path $studyRoot '.sites-runtime/preview.pid'
if(Test-Path -LiteralPath $studyPidFile){
  $studyPreviewId=[int](Get-Content -LiteralPath $studyPidFile)
  $studyPreviewProcess=Get-CimInstance Win32_Process -Filter "ProcessId=$studyPreviewId"
  if($studyPreviewProcess -and $studyPreviewProcess.CommandLine -match 'wrangler/bin/wrangler.js.*--port 5173'){
    if($Action -eq 'start'){Write-Output 'Preview already running';exit}
    taskkill /PID $studyPreviewId /T /F | Out-Null
  }
}
if($Action -eq 'stop'){exit}
if($Action -eq 'rebuild'){
  $env:PATH=(Join-Path $studyRoot '.sites-runtime/bin')+';'+$env:PATH
  & node 'C:/Users/anton/.codex/plugins/cache/openai-curated-remote/sites/1.0.1/scripts/build-site.mjs'
  if($LASTEXITCODE -ne 0){throw 'Study build failed'}
}
Copy-Item -LiteralPath '.env.local' -Destination 'dist/server/.dev.vars'
$studyProcess=Start-Process -FilePath 'C:/Program Files/nodejs/node.exe' -ArgumentList '--import','./scripts/sites-env.mjs','node_modules/wrangler/bin/wrangler.js','dev','--config','dist/server/wrangler.json','--local','--persist-to','.wrangler/state','--ip','127.0.0.1','--port','5173','--inspector-port','0' -WorkingDirectory $studyRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $studyRoot '.sites-runtime/preview.stdout.log') -RedirectStandardError (Join-Path $studyRoot '.sites-runtime/preview.stderr.log') -PassThru
$studyProcess.Id | Set-Content -LiteralPath $studyPidFile
Write-Output "Study preview started (PID $($studyProcess.Id))"
