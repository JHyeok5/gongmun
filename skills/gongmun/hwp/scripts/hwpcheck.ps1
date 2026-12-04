# hwpcheck.ps1 — 한글로 열어 본다: 열리나 · 쪽 수 · 쪽별 글자 · 쪽 이미지 (2권 §6)
#
#   pwsh -NoProfile -File hwpcheck.ps1 <문서>.hwpx [-Out <이미지 폴더>] [-Dpi 96] [-Timeout 90] [-Version 2020]
#   (pwsh 가 없으면 powershell -ExecutionPolicy Bypass -File … — 윈도우 PowerShell 5.1 에서도 돈다)
#
# ★ 원본은 건드리지 않는다 — 임시 사본을 연다(Open-Hwp 기본값). 끝나고 원본 해시를 다시 잰다.
# ★ 별도 프로세스 + 시간 제한으로 돈다 — 숨은 대화상자에 걸리면 그 한글만 내리고 「시간 초과」.
# 이미지는 한글이 그린 그대로(CreatePageImage → BMP) 를 PNG 로 바꿔 <Out>\p<쪽>.png 에 둔다.
# exit 0 열림 · 1 안 열림/오류 · 2 시간 초과 · 3 원본이 바뀜(즉시 멈춤)
param([Parameter(Mandatory, Position = 0)][string]$Path, [string]$Out, [int]$Dpi = 96, [int]$Timeout = 90, [switch]$Inner, [string]$Version)

# 출력을 프로그램이 받아 읽을 때(파이썬 render.py 등)는 UTF-8 — 한국어 윈도우 기본(CP949)이면 한글이 깨져 판정을 못 한다
if ([Console]::IsOutputRedirected) { [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false) }
$Path = [IO.Path]::GetFullPath($Path)
if (-not $Out) { $Out = Join-Path ([IO.Path]::GetTempPath()) ('hwpcheck_' + [IO.Path]::GetFileNameWithoutExtension($Path)) }

if ($Inner) {
    . (Join-Path $PSScriptRoot 'hwpcom.ps1')
    New-Item -ItemType Directory -Force $Out | Out-Null
    $h = Start-Hwp -Version $Version
    "한글 $($h.Version)"
    if (-not $script:HwpSecure) { "  ⚠ 보안 승인 모듈 없음 — 한글이 쪽 이미지마다 「접근 허용」 창을 띄울 수 있다 (0-pitfalls B7)" }
    try {
        [void](Open-Hwp $h $Path)
        $n = $h.PageCount
        "쪽 수: $n"
        for ($i = 0; $i -lt $n; $i++) {
            $t = ($h.GetPageText($i, 0) -replace '\s+', ' ').Trim()
            "  $($i+1)쪽 글자 $($t.Length)자: " + $t.Substring(0, [Math]::Min(70, $t.Length))
            $bmp = Join-Path $Out "p$($i+1).bmp"
            [void]$h.CreatePageImage($bmp, $i, $Dpi, 24, 'bmp')
        }
    }
    finally { Stop-Hwp $h }
    return
}

$before = (Get-FileHash -LiteralPath $Path).Hash
. (Join-Path $PSScriptRoot 'hwpcom.ps1')
# ★ 한 번에 한 렌더만 — 둘이 동시에 돌면 New-Object 가 이미 뜬 자동화 한글에 붙어 서로의 한글을 내린다(B4·B15)
$mx = New-Object Threading.Mutex($false, 'Local\hwpcheck')
try { $got = $mx.WaitOne(120000) } catch [Threading.AbandonedMutexException] { $got = $true }
if (-not $got) { "⛔ 다른 렌더가 2분 넘게 끝나지 않는다 — 확인 못 함. 잠시 뒤 다시 돌린다"; exit 2 }
$code = 0
try {
    # ★ 세션 사이 대기 (2026-10-11) — 어사이드는 세션마다 샌드박스가 달라 위 잠금이 서로 안 보인다.
    #   남의 자동화 한글이 떠 있으면 New-Object 가 그쪽에 붙어 서로 막혔다(실측: 렌더 한 번 875초).
    #   그래서 **짧게 기다리고, 안 비면 빨리 끝낸다.** 10분 넘은 자동화 한글은 죽은 렌더의 찌꺼기다
    #   (정상 렌더는 한 판 10초 안팎) — 그것만 정리한다. 사용자가 연 한글(인자 없음)은 건드리지 않는다.
    $until = (Get-Date).AddSeconds(60)
    while ($true) {
        try {
            $auto = @(Get-CimInstance Win32_Process -Filter "Name='Hwp.exe'" -EA Stop |
                      Where-Object { $_.CommandLine -match '(?i)-(Automation|Embedding)\b' })
        } catch { break }                                    # 조회가 막힌 샌드박스 — 기다릴 근거가 없다, 그냥 진행
        foreach ($s in @($auto | Where-Object { $_.CreationDate -lt (Get-Date).AddMinutes(-10) })) {
            Stop-Process -Id $s.ProcessId -Force -EA SilentlyContinue
            "  (10분 넘게 남은 자동화 한글 PID $($s.ProcessId) 정리)"
        }
        $busy = @($auto | Where-Object { $_.CreationDate -ge (Get-Date).AddMinutes(-10) })
        # ★ 2026-11-09 — **돌고 있는 렌더가 없는데** 남은 자동화 한글은 죽은 렌더의 찌꺼기다(10분이 안 됐어도).
        #   명령 시간 제한에 렌더가 끊기면 창 없는 한글 2024 가 남아, 뒤 렌더가 전부 「다른 렌더가 돌고 있다」로
        #   확인 못 함이 됐다(어사이드 실측). 렌더 중이면 `hwpcheck.ps1 … -Inner` PowerShell 이 살아 있다 —
        #   그것이 하나도 없고 그 한글이 뜬 지 30초가 넘었으면 정리한다. 사용자가 연 한글(인자 없음)은 건드리지 않는다
        if ($busy) {
            $live = @()   # ★ $inner 라 쓰면 안 된다 — PowerShell 변수는 대소문자를 안 가려 스위치 -Inner 와 겹친다
            try {
                $live = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe'" -EA Stop |
                           Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match 'hwpcheck\.ps1' -and $_.CommandLine -match '(?i)-Inner\b' })
            } catch { $live = @($null) }                    # 조회가 막혔다 — 남이 렌더 중일 수 있으니 기다리는 쪽으로
            if (-not $live) {
                foreach ($s in @($busy | Where-Object { $_.CreationDate -lt (Get-Date).AddSeconds(-30) })) {
                    Stop-Process -Id $s.ProcessId -Force -EA SilentlyContinue
                    "  (돌고 있는 렌더 없이 남은 자동화 한글 PID $($s.ProcessId) 정리 — 끊긴 렌더의 찌꺼기)"
                }
                $busy = @($busy | Where-Object { $_.CreationDate -ge (Get-Date).AddSeconds(-30) })
            }
        }
        if (-not $busy) { break }
        if ((Get-Date) -gt $until) { "⛔ 다른 렌더(자동화 한글 $($busy.Count)개)가 1분 넘게 돌고 있다 — 확인 못 함. 다른 세션이 렌더 중이면 끝난 뒤 다시 돌린다. 렌더하는 곳이 없는데도 이 줄이 되풀이되면 창 없는 Hwp.exe(명령줄 -Automation·-Embedding)를 끝내고 다시 돌린다"; exit 2 }
        Start-Sleep -Seconds 2
    }
    $pids = Get-HwpAutomationPids
    # 지금 도는 PowerShell 그대로 — pwsh 가 없는 PC(PS 5.1)도 돈다. 샌드박스에서는 Get-Process 의 Path 가 비기도 한다
    $sh = $null; try { $sh = [Environment]::ProcessPath } catch {}
    if (-not $sh) { $sh = [Diagnostics.Process]::GetCurrentProcess().MainModule.FileName }
    # ★ Start-Job 을 쓰지 않는다 (2026-10-11) — 어사이드 샌드박스가 백그라운드 작업의 원격 통로를 막아
    #   「OpenError … Remote transport」로 죽었다. 하위 프로세스 하나를 직접 띄우고 시간 제한을 건다
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = $sh
    $psi.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}" "{1}" -Out "{2}" -Dpi {3} -Inner -Version "{4}"' -f $PSCommandPath, $Path, $Out, $Dpi, $Version
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = New-Object Text.UTF8Encoding($false); $psi.StandardErrorEncoding = $psi.StandardOutputEncoding
    $proc = [Diagnostics.Process]::Start($psi)
    $so = $proc.StandardOutput.ReadToEndAsync(); $se = $proc.StandardError.ReadToEndAsync()
    if ($proc.WaitForExit($Timeout * 1000)) {
        $txt = ($so.Result + "`n" + $se.Result).Trim()
        $txt
        if ($txt -notmatch '쪽 수: \d+') { $code = 1 }
    }
    else {
        try { $proc.Kill() } catch {}
        Stop-HwpOrphans -Before $pids                        # 새로 뜬 자동화 한글만
        "⛔ ${Timeout}초 안에 끝나지 않았다 — 대화상자(보안 승인·암호·판 경고)에 걸렸을 수 있다. 그 한글을 내렸다"
        $code = 2
    }
}
finally { $mx.ReleaseMutex() }
if ((Get-FileHash -LiteralPath $Path).Hash -ne $before) { "⛔ 원본이 바뀌었다 — 즉시 멈춘다"; exit 3 }

$bmps = @(Get-ChildItem -LiteralPath $Out -Filter 'p*.bmp' -EA SilentlyContinue)   # [ ] 든 경로도 글자 그대로
if ($bmps) {
    $py = Get-Command python -EA SilentlyContinue
    if (-not $py) { $py = Get-Command py -EA SilentlyContinue }
    if ($py) {
        & $py.Source -X utf8 -c "import sys,os`ntry:`n    import pymupdf; cv=lambda b: pymupdf.Pixmap(b).save(b[:-4]+'.png')`nexcept ImportError:`n    from PIL import Image; cv=lambda b: Image.open(b).save(b[:-4]+'.png')`nfor b in sys.argv[1:]:`n    cv(b); os.remove(b)" @($bmps.FullName) 2>$null
    }
    $ext = if (Get-ChildItem -LiteralPath $Out -Filter 'p*.png' -EA SilentlyContinue) { 'png' } else { 'bmp' }   # pymupdf·PIL 둘 다 없으면 BMP 그대로
    "이미지: $Out\p*.$ext  (원본 해시 그대로 ✔)"
}
exit $code
