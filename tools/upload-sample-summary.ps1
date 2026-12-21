# 표본 로그 요약을 GitHub 저장소 samples/ 폴더로 올린다.
# 사용법: powershell -ExecutionPolicy Bypass -File upload-sample-summary.ps1
# 처음 한 번은 GitHub 로그인 창이 뜰 수 있다 (Windows 자격 증명 관리자에 저장됨).
$ErrorActionPreference = "Stop"

$repoUrl = "https://github.com/ce5jsk-lab/poe2-item-grader.git"
$docs = [Environment]::GetFolderPath('MyDocuments')
$repoDir = Join-Path $docs "poe2-item-grader-repo"
$logPath = Join-Path $docs "poe2-item-grader\sample-log.jsonl"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "git이 설치되어 있지 않습니다. https://git-scm.com 에서 설치 후 다시 실행하세요."
    exit 1
}
if (-not (Test-Path $logPath)) {
    Write-Host "표본 로그가 없습니다: $logPath"
    exit 1
}

if (Test-Path (Join-Path $repoDir ".git")) {
    git -C $repoDir pull --ff-only
} else {
    git clone $repoUrl $repoDir
}

$samplesDir = Join-Path $repoDir "samples"
New-Item -ItemType Directory -Force -Path $samplesDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd-HHmm"
$summaryPath = Join-Path $samplesDir "summary-$stamp.txt"
python (Join-Path $repoDir "overlay\poe2_grader.py") --sample-summary $logPath | Out-File -FilePath $summaryPath -Encoding utf8
Copy-Item $logPath (Join-Path $samplesDir "sample-log.jsonl") -Force

git -C $repoDir add samples
$status = git -C $repoDir status --porcelain
if (-not $status) {
    Write-Host "새 표본이 없어 올릴 게 없습니다."
    exit 0
}
git -C $repoDir commit -m "표본 요약 $stamp"
git -C $repoDir push
Write-Host "올렸습니다: samples/summary-$stamp.txt"
