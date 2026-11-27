# Сборка фронтенда AI AgentHub (этап 1)
# Запускать в ОБЫЧНОМ терминале PowerShell (вне песочницы DSH).
# Весь вывод (включая ошибки) пишется в build.log рядом с этим файлом.
$ErrorActionPreference = "Continue"

Set-Location "E:\harness\AgentHub\frontend"
$log = "E:\harness\AgentHub\build.log"

"===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') =====" | Out-File -FilePath $log -Encoding utf8

Write-Host "== Шаг 1/2: установка зависимостей (npm install) ==" -ForegroundColor Cyan
npm install 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { "npm install FAILED ($LASTEXITCODE)" | Tee-Object -FilePath $log -Append; exit 1 }

Write-Host "== Шаг 2/2: сборка (npm run build) ==" -ForegroundColor Cyan
npm run build 2>&1 | Tee-Object -FilePath $log -Append
if ($LASTEXITCODE -ne 0) { "npm run build FAILED ($LASTEXITCODE)" | Tee-Object -FilePath $log -Append; exit 1 }

if (Test-Path "E:\harness\AgentHub\frontend\dist\index.html") {
  "BUILD OK -> dist\index.html создан" | Tee-Object -FilePath $log -Append
  Write-Host ""
  Write-Host "Сборка успешна. Для просмотра выполните:" -ForegroundColor Green
  Write-Host "  npm run preview   (затем открыть http://127.0.0.1:4173)" -ForegroundColor Green
} else {
  "BUILD: dist\index.html НЕ найден" | Tee-Object -FilePath $log -Append
  exit 1
}
