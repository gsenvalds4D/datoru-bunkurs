Set-Location "C:\datoru-bunkurs"
Remove-Item ".backup_*" -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "1/3 Parbaudu Python koda sintaksi..." -ForegroundColor Cyan
python -m py_compile app.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "KLUDAS koda! Labo tas pirms publicesanas." -ForegroundColor Red
    Read-Host "Nospied Enter, lai aizvertu"
    exit 1
}

$changes = git status --porcelain
if (-not $changes) {
    Write-Host "Nav jaunu izmainu ko sutit. Viss jau ir sinhronizets!" -ForegroundColor Yellow
    Read-Host "Nospied Enter, lai aizvertu"
    exit 0
}

$msg = Read-Host "Ievadi uzlabojuma aprakstu (vai spied Enter)"
if ([string]::IsNullOrWhiteSpace($msg)) {
    $msg = "Uzlabojumi $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
}
$fullMsg = "Autors: Guntis Šenvalds - $msg"

Write-Host "2/3 Saglabaju izmainas Git..." -ForegroundColor Cyan
git add .
git commit -m "$fullMsg"

Write-Host "3/3 Sutu uz GitHub un Render serveri..." -ForegroundColor Cyan
git push origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host "`nGATAVS! Kods ir GitHub, un Render 2-3 minusu laika atjaunos majaslapu." -ForegroundColor Green
} else {
    Write-Host "`nNeizdevas nosutit uz GitHub. Parbaudi interneta savienojumu vai git status." -ForegroundColor Red
}
Read-Host "Nospied Enter, lai aizvertu"