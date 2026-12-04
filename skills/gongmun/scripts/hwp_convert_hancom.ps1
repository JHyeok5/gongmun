param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath,

    [Parameter(Mandatory = $true)]
    [string]$OutputPath
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$source = [System.IO.Path]::GetFullPath($InputPath)
$target = [System.IO.Path]::GetFullPath($OutputPath)

if (-not [System.IO.File]::Exists($source)) {
    throw "입력 HWP 파일이 없습니다."
}
if ([System.IO.File]::Exists($target)) {
    throw "안전한 변환을 위해 출력 경로는 비어 있어야 합니다."
}

# 실행 중인 사용자 세션과 자동화 객체가 섞이는 위험을 피한다.
# 이 경우 Python 어댑터가 기존 오프라인 JAR로 넘어가거나 수동 저장을 안내한다.
if (Get-Process -Name "Hwp" -ErrorAction SilentlyContinue) {
    throw "한글이 실행 중입니다. 열린 문서를 저장하고 한글을 종료한 뒤 다시 시도하세요."
}

$hwp = $null
$opened = $false
$saved = $false
$tmp = $null

try {
    foreach ($progId in @("HWPFrame.HwpObject.2", "HWPFrame.HwpObject.1", "HWPFrame.HwpObject")) {
        try {
            $hwp = New-Object -ComObject $progId
            if ($null -ne $hwp) {
                break
            }
        }
        catch {
            $hwp = $null
        }
    }

    if ($null -eq $hwp) {
        throw "설치된 한글의 HwpObject 자동화 객체를 시작하지 못했습니다."
    }

    # 한컴 보안 승인 모듈이 등록돼 있으면 붙인다 — 레지스트리 **값 이름 그대로** 넘겨야 한다(어긋나면 조용히 실패).
    # 없는 환경에서는 Open 결과로 판단한다. (hwp/scripts/hwpcom.ps1 Register-HwpSecurity 와 같은 규칙)
    $mods = Get-ItemProperty -LiteralPath 'HKCU:\Software\HNC\HwpAutomation\Modules' -ErrorAction SilentlyContinue
    if ($mods) {
        foreach ($p in $mods.PSObject.Properties | Where-Object { $_.Name -like 'FilePathCheckerModule*' }) {   # 한컴 공식 모듈만
            try { if ($hwp.RegisterModule("FilePathCheckDLL", $p.Name)) { break } } catch {}
        }
    }

    try {
        $hwp.XHwpWindows.Item(0).Visible = $false
    }
    catch {
        # 구판에서 창 속성이 다르더라도 변환 가능 여부는 Open/SaveAs가 결정한다.
    }

    # ★ 한글에게는 ASCII 임시 폴더만 넘긴다 (2026-10-11) — 과업 폴더(H: · 한글 · [ ] 경로)를 직접 열고 쓰게 하면
    #   「접근 허용」 창이 뜬다. 복사·이동은 PowerShell 이 한다 (hwp/references/0-pitfalls.md B7)
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("gmconv_" + [guid]::NewGuid().ToString("N").Substring(0, 8))
    $null = New-Item -ItemType Directory -Path $tmp
    $tin = Join-Path $tmp ("in" + [System.IO.Path]::GetExtension($source))
    $tout = Join-Path $tmp ("out" + [System.IO.Path]::GetExtension($target))
    Copy-Item -LiteralPath $source -Destination $tin

    $opened = [bool]$hwp.Open($tin, "", "lock:false;forceopen:true;versionwarning:false;")
    if (-not $opened) {
        throw "한글이 입력 HWP 파일을 열지 못했습니다."
    }

    $saved = [bool]$hwp.SaveAs($tout, "HWPX", "")
    if (-not $saved -or -not [System.IO.File]::Exists($tout)) {
        throw "한글이 HWPX 파일을 저장하지 못했습니다."
    }
}
finally {
    if ($null -ne $hwp) {
        if ($opened) {
            try { $null = $hwp.Clear(1) } catch { }
        }
        try { $hwp.Quit() } catch { }
        try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($hwp) } catch { }
    }
    if ($tmp -and -not $saved) { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}

# 한글이 내려간 뒤에 옮긴다 — 열려 있는 동안은 한글이 방금 저장한 파일을 잡고 있어 옮겨지지 않는다(2026-10-11 실측)
try {
    for ($i = 1; ; $i++) {
        try { Move-Item -LiteralPath $tout -Destination $target -ErrorAction Stop; break }
        catch { if ($i -ge 20) { throw }; Start-Sleep -Milliseconds 500 }
    }
}
finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
Write-Output "OK HANCOM"
