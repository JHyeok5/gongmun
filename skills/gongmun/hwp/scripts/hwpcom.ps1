# hwpcom.ps1 — 한글(HWP) COM 도우미. 설치 없이 PowerShell 만으로 한글을 부린다.
#
#   . "<SKILL_DIR>\scripts\hwpcom.ps1"
#   $h = Start-Hwp
#   Invoke-HwpAction $h InsertText @{ Text = '가나다' }
#   Invoke-HwpAction $h CharShape  @{ Bold = 1; Height = 1200 }      # 항목 이름은 catalog 로 검증된다
#   Save-Hwp $h 'C:\out\가.hwpx'                                      # 확장자로 형식을 고른다
#   Stop-Hwp $h
#
# 윈도우 로컬에서만 돈다. 코워크(가상머신)·클라우드에서는 한글이 없다 — references/2-control.md §0.
# 실측 판은 catalog/VERSION.

$script:HwpCatalog = Join-Path (Split-Path $PSScriptRoot -Parent) 'catalog'
$script:HwpSets = $null     # "v<주버전>|SetID" → 항목 이름 집합 (처음 쓸 때 읽는다). "*|SetID" 는 모든 판 합집합
$script:HwpIID = $null      # "v<주버전>|SetID" → 그 판 tlb 의 인터페이스 GUID

$script:HwpPids = @{}       # COM 객체 → 그 객체가 띄운 Hwp.exe 의 PID
$script:HwpTemps = @()      # Open-Hwp·Save-Hwp 가 한글에게 넘긴 임시 폴더 — Stop-Hwp 가 치운다

function Get-HwpComExe {
    <#  COM(HWPFrame.HwpObject)이 기본으로 띄우는 Hwp.exe — 레지스트리 CLSID 의 LocalServer32 #>
    $clsid = (Get-ItemProperty 'Registry::HKEY_CLASSES_ROOT\HWPFrame.HwpObject\CLSID' -EA SilentlyContinue).'(default)'
    if (-not $clsid) { return $null }
    foreach ($k in "CLSID\$clsid", "WOW6432Node\CLSID\$clsid") {
        $v = (Get-ItemProperty "Registry::HKEY_CLASSES_ROOT\$k\LocalServer32" -EA SilentlyContinue).'(default)'
        if ($v) { return ($v -replace '"', '' -replace '\s+-Automation.*$', '') }
    }
}

function Get-HwpInstalls {
    <#  이 PC 에 깔린 한글 전부 — 판(폴더 이름)·주 버전·파일 버전·경로·COM 기본 여부.
        주 버전: 11 = 2020 · 12 = 2022 · 13 = 2024 (파일 버전의 첫 수) #>
    $com = Get-HwpComExe
    # ★ C:\ 맨 위에서 와일드카드(`C:\Program Files*\…`)로 찾지 않는다 — 어사이드 샌드박스는 C:\ 목록 보기를
    #   막아 빈 결과가 나오고, 렌더가 「한글이 깔려 있지 않다」로 끝났다(2026-10-11). 두 폴더를 직접 본다.
    $found = @(foreach ($pf in (@($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432) | Where-Object { $_ } | Select-Object -Unique)) {
        foreach ($o in @(Get-ChildItem -LiteralPath (Join-Path $pf 'Hnc') -Directory -EA SilentlyContinue)) {
            foreach ($h in @(Get-ChildItem -LiteralPath $o.FullName -Directory -Filter 'HOffice*' -EA SilentlyContinue)) {
                Get-Item -LiteralPath (Join-Path $h.FullName 'Bin\Hwp.exe') -EA SilentlyContinue } } })
    if ($com -and ($found.FullName -notcontains $com)) { $found += @(Get-Item -LiteralPath $com -EA SilentlyContinue) }
    foreach ($e in ($found | Sort-Object FullName -Unique)) {
        $vi = $e.VersionInfo
        [pscustomobject]@{
            Name   = ($e.FullName -split '\\')[-4]          # 'Office 2020'
            Major  = $vi.FileMajorPart
            Ver    = $vi.FileVersion
            Path   = $e.FullName
            Com    = ($com -and ($e.FullName -eq $com))
        }
    }
}

function Register-HwpSecurity {
    <#  한컴 보안 승인 모듈을 붙인다 — 없으면 파일을 열고 쓸 때마다(쪽 이미지 p1.bmp 등) 「접근 허용」 창이 뜬다.
        「모두 허용」은 **그 한글 프로세스 안에서만** 유효해서, 렌더마다 새로 뜨는 자동화 한글에서는 다시 묻는다(B7).
        모듈은 사용자가 한컴디벨로퍼의 「보안모듈(Automation).zip」을 받아 HKCU\Software\HNC\HwpAutomation\Modules 에
        문자열 값(이름 = 모듈 이름, 데이터 = DLL 전체 경로)으로 등록한다. **값 이름을 그대로** 넘긴다 — 이름이 어긋나면
        RegisterModule 이 조용히 실패하는 것이 가장 흔한 실패다(한컴 포럼). 등록이 없으면 $false — 동작은 예전 그대로.
        ★ 한컴 공식 모듈(FilePathCheckerModule*)만 쓴다 — 같은 키에 다른 프로그램의 모듈(예: 전자결재 편집기의 raonkhwp)이
          있을 수 있고, 그 검사 규칙은 그 프로그램 것이라 우리 경로를 막을 수 있다(2026-10-11 실측). #>
    param($Hwp)
    $k = 'HKCU:\Software\HNC\HwpAutomation\Modules'
    $vals = Get-ItemProperty -LiteralPath $k -EA SilentlyContinue
    if (-not $vals) { return $false }
    foreach ($p in $vals.PSObject.Properties | Where-Object { $_.Name -like 'FilePathCheckerModule*' -and (Test-Path -LiteralPath "$($_.Value)") }) {
        try { if ($Hwp.RegisterModule('FilePathCheckDLL', $p.Name)) { return $true } } catch {}
    }
    $false
}

function Start-Hwp {
    <#  한글을 (숨겨서) 띄워 COM 객체를 돌려준다.
        -Version 2020|2024|11|13  여러 판이 깔려 있을 때 그 판을 고른다. COM 이 기본으로 붙는 판이
              아니면 그 판의 Hwp.exe 를 `-Automation` 으로 먼저 띄워 두고 붙는다 — **레지스트리를 안 바꾼다**
              (2026-10-11 실측: 2020 을 먼저 띄우자 New-Object 가 2020 에 붙었다).
        ★ 붙은 판을 Version 으로 **검증**한다. 다른 판의 자동화 한글이 떠 있으면 판을 안 골라도 그쪽에 붙는다.
        ★ 방금 Quit 한 한글이 아직 내려가는 중이면 New-Object 가 80010108 RPC_E_DISCONNECTED 로 죽는다 — 다시 시도한다. #>
    param([switch]$Visible, [string]$Version)
    $exe = $null; $want = $null
    if ($Version) {
        $inst = Get-HwpInstalls | Where-Object { $_.Name -match [regex]::Escape($Version) -or "$($_.Major)" -eq $Version } | Select-Object -First 1
        if (-not $inst) { throw "이 PC 에 없는 판: $Version — Get-HwpInstalls 로 확인한다" }
        $exe = $inst.Path; $want = $inst.Major
    }
    $before = @(Get-Process Hwp -EA SilentlyContinue | ForEach-Object Id)
    $pre = $null
    if ($exe -and -not $inst.Com) {
        $pre = Start-Process $exe -ArgumentList '-Automation' -WindowStyle Hidden -PassThru
        Start-Sleep -Seconds 3                                   # 클래스 등록 전에 붙으면 COM 기본 판이 뜬다
    }
    try {
        for ($i = 1; ; $i++) {
            $h = $null
            try { $h = New-Object -ComObject HWPFrame.HwpObject } catch { if ($i -ge 8) { throw }; Start-Sleep -Milliseconds 800; continue }
            $got = [int](("$($h.Version)" -split ',')[0])
            if (-not $want -or $got -eq $want) { break }
            # 다른 판에 붙었다 — 그 한글을 내리고 다시 붙는다
            try { $h.Clear(1); $h.Quit() } catch {}
            [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($h)
            if ($i -ge 8) { throw "판 $want 에 붙지 못했다(계속 $got 에 붙음)" }
            Start-Sleep -Seconds 1
        }
    }
    catch { if ($pre) { Stop-Process -Id $pre.Id -Force -EA SilentlyContinue }; throw }
    $script:HwpSecure = Register-HwpSecurity $h
    try { $h.XHwpWindows.Item(0).Visible = [bool]$Visible } catch {}
    $new = @(Get-Process Hwp -EA SilentlyContinue | Where-Object { $before -notcontains $_.Id } | ForEach-Object Id)
    if ($pre) { $script:HwpPids[$h.GetHashCode()] = $pre.Id }
    elseif ($new.Count -eq 1) { $script:HwpPids[$h.GetHashCode()] = $new[0] }
    $h
}

function Stop-Hwp {
    <#  저장하지 않고 닫는다. 띄운 Hwp.exe 가 실제로 내려갈 때까지(최대 10초) 기다린다 —
        곧바로 Start-Hwp 를 부르는 반복 실험에서 RPC_E_DISCONNECTED 를 막는다. #>
    param($Hwp)
    if (-not $Hwp) { return }
    $procId = $script:HwpPids[$Hwp.GetHashCode()]
    try { $Hwp.Clear(1) } catch {}          # 1 = 저장하지 않고 비운다
    try { $Hwp.Quit() } catch {}
    try { [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($Hwp) } catch {}
    if ($procId) { try { Wait-Process -Id $procId -Timeout 10 -EA Stop } catch {} }
    foreach ($d in $script:HwpTemps) { Remove-Item -LiteralPath $d -Recurse -Force -EA SilentlyContinue }   # Save-Hwp 의 임시 폴더
    $script:HwpTemps = @()
}

function Get-HwpAutomationPids {
    <#  지금 떠 있는 **자동화** 한글의 PID — 실행 인자에 -Automation/-Embedding 이 있는 것만.
        사용자가 직접 연 한글(인자 없음·파일 경로)은 들어가지 않는다. #>
    # ★ 샌드박스(어사이드)는 CIM 조회를 막을 수 있다 — 막히면 빈 목록(정리할 것을 모른다 = 아무것도 안 끈다)
    try {
        @(Get-CimInstance Win32_Process -Filter "Name='Hwp.exe'" -EA Stop |
            Where-Object { $_.CommandLine -match '(?i)-(Automation|Embedding)\b' } | ForEach-Object ProcessId)
    } catch { @() }
}

function Stop-HwpOrphans {
    <#  시간 초과로 남은 한글을 정리한다 — **$Before 이후 새로 뜬 자동화 한글만** 끈다.
        ★ 「한글 전부 강제 종료」는 쓰지 않는다. 사용자가 작업 중인 한글까지 저장 없이 닫힌다
          (2026-10-11 실제로 그렇게 짠 정리 명령이 있었다). #>
    param([int[]]$Before = @())
    foreach ($id in (Get-HwpAutomationPids)) { if ($Before -notcontains $id) { Stop-Process -Id $id -Force -EA SilentlyContinue } }
}

function Get-HwpCatalog {
    <#  catalog/raw/v<주버전>/paramsets.tsv 를 판마다 읽는다 — 항목 이름은 **실행 중인 판** 기준으로 검증한다. #>
    if ($script:HwpSets) { return }
    $script:HwpSets = @{}; $script:HwpIID = @{}; $script:HwpItemIds = @{}
    $ids = Join-Path $script:HwpCatalog 'itemids.tsv'
    if (Test-Path $ids) { foreach ($r in Import-Csv $ids -Delimiter "`t" -Encoding utf8) { if ($r.ItemID) { $script:HwpItemIds["$($r.SetID)|$($r.TypedName)"] = $r.ItemID } } }
    foreach ($d in Get-ChildItem (Join-Path $script:HwpCatalog 'raw') -Directory -EA SilentlyContinue) {
        $p = Join-Path $d.FullName 'paramsets.tsv'
        if (-not (Test-Path $p)) { continue }
        foreach ($r in Import-Csv $p -Delimiter "`t" -Encoding utf8) {
            foreach ($k in "$($d.Name)|$($r.SetID)", "*|$($r.SetID)") {
                if (-not $script:HwpSets.ContainsKey($k)) { $script:HwpSets[$k] = [Collections.Generic.HashSet[string]]::new() }
                [void]$script:HwpSets[$k].Add($r.Item)
            }
            $script:HwpIID["$($d.Name)|$($r.SetID)"] = $r.IID
        }
    }
}

function Get-HwpMajor { param($Hwp) [int](("$($Hwp.Version)" -split ',')[0]) }

function Invoke-HwpAction {
    <#
      액션 하나를 실행한다. 파라미터셋이 없는 액션은 Run, 있으면 GetDefault → 항목 설정 → Execute.
      -Items  @{ 항목=값 } — 이름이 **실행 중인 판**의 그 셋에 없으면 예외다. SetItem 은 아무 이름이나 받아서
              조용히 무시되기 때문이다(가장 나쁜 실패). 그 판의 카탈로그가 없으면 모든 판 합집합으로 검증한다.
      -With   { param($p) ... } — 하위 셋은 형식 속성으로 쓴다: $p.FillAttr.WinBrushFaceColor = …
              $p.PageDef.TopMargin = … · 배열은 $p.HSet.CreateItemArray(이름, 개수)

      경로 (2026-10-11 실측):
      ⓪ 값도 하위 셋도 없으면 — 범용 경로 GetDefault→Execute (문자열 호출만 · 어느 판에서도 같다).
      ① 값이 있으면 — 한컴 예제 경로 HAction + HParameterSet.H<셋>, 값은 **형식 속성으로 대입**($p.Bold = 1).
         형식 이름과 한글 내부 이름이 다른 항목이 있다 — `OutLineType`(형식) ↔ `OutlineType`(내부).
         SetItem('OutLineType') 은 새 항목을 만들고 **조용히 무시**됐고, 형식 대입은 먹었다.
         셀 배경(FillAttr)도 이 경로에서만 먹었다.
      ② 형식 셋이 엉뚱하게 오면 — 여러 판이 깔린 PC 에서 **등록 안 된 판**에 붙으면 판 사이에 끼워 넣은
         셋 뒤로 다른 셋이 온다(2020 에서 211개 중 131개). 그 판 tlb 의 GUID 와 대조해 다르면
         범용 경로(CreateAction→CreateSet→SetItem)로 가되, 기본값에 없는 이름이면 멈춘다(내부 이름 불일치 방지).
         하위 셋(-With)은 범용 경로로 못 하므로 그때는 멈춘다.
    #>
    param($Hwp, [Parameter(Mandatory)][string]$Name, [hashtable]$Items = @{}, [scriptblock]$With)
    Get-HwpCatalog
    $v = "v$(Get-HwpMajor $Hwp)"
    $a = $Hwp.CreateAction($Name)
    if (-not $a) { throw "없는 액션: $Name ($v) — catalog/actions.tsv 에서 이름과 판 열을 본다" }
    $s = $a.CreateSet()
    if (-not $s) {
        if ($Items.Count -or $With) { throw "$Name 은 파라미터셋이 없는 액션이다 — 항목을 받지 않는다" }
        return [bool]$a.Run()
    }
    $sid = $s.SetID
    $known = $script:HwpSets["$v|$sid"]; $scope = $v
    if (-not $known) { $known = $script:HwpSets["*|$sid"]; $scope = "모든 판 합집합 — $v 카탈로그가 없다(build_catalog.ps1 -Version 으로 뽑는다)" }
    foreach ($k in $Items.Keys) {
        if ($known -and -not $known.Contains($k)) {
            throw "$Name($sid) 에 없는 항목: $k [$scope] — 있는 항목: $(($known | Sort-Object) -join ', ')"
        }
    }
    if (-not $Items.Count -and -not $With) {                         # 값 없이 실행 — 문자열 호출만 (가장 안전)
        [void]$a.GetDefault($s)                                      # ★ 2020 은 TableTreatAsChar 를 형식 경로로 부르면
        return [bool]$a.Execute($s)                                  #   서버 오류(RPC_E_SERVERFAULT)를 냈다 (2026-10-11)
    }
    $p = $null
    try { $p = $Hwp.HParameterSet."H$sid" } catch {}
    $typedOk = $false
    if ($p) {
        $want = $script:HwpIID["$v|$sid"]
        $got = (Get-Member -InputObject $p | Select-Object -First 1).TypeName -replace '.*\{|\}', ''
        $typedOk = (-not $want) -or ($got -eq $want)
    }
    if ($typedOk) {                                                  # ① 형식 경로
        [void]$Hwp.HAction.GetDefault($Name, $p.HSet)
        foreach ($k in $Items.Keys) { $p.$k = $Items[$k] }           # 형식 이름으로 대입 → 한글이 내부 이름으로 바꾼다
        if ($With) { & $With $p }
        return [bool]$Hwp.HAction.Execute($Name, $p.HSet)
    }
    if ($With) {
        throw "H$sid 를 형식 셋으로 쓸 수 없다($v) — " + $(if ($p) { '이 PC 에 한글이 여러 판 깔려 있고, 붙은 판이 등록된 판의 정의로 해석돼 엉뚱한 셋이 왔다. COM 등록 판(Get-HwpInstalls 의 Com)으로 한다' } else { '형식 셋이 없는 셋이다' })
    }
    [void]$a.GetDefault($s)                                          # ② 범용 경로
    foreach ($k in $Items.Keys) {
        $id = $script:HwpItemIds["$sid|$k"]                          # 형식 이름 ≠ 내부 이름인 것 (catalog/itemids.tsv)
        if (-not $id) { $id = $k }
        $s.SetItem($id, $Items[$k])
    }
    [bool]$a.Execute($s)
}

function Save-Hwp {
    <#  확장자로 형식을 고른다 — .hwpx HWPX · .hwp HWP · .pdf PDF · .txt TEXT · .html HTML
        이미 있는 파일은 -Force 없이는 덮지 않는다. #>
    param($Hwp, [Parameter(Mandatory)][string]$Path, [string]$Format, [switch]$Force)
    $Path = [IO.Path]::GetFullPath($Path)
    # ★ 경로는 늘 글자 그대로 다룬다 — 공문 과업 폴더 이름의 [ ] 가 와일드카드로 읽히면 「없다」로 실패한다(함정 C1)
    if ([IO.File]::Exists($Path) -and -not $Force) { throw "이미 있다: $Path (-Force 로 덮는다)" }
    if (-not $Format) {
        $Format = @{ '.hwpx' = 'HWPX'; '.hwp' = 'HWP'; '.pdf' = 'PDF'; '.txt' = 'TEXT'; '.html' = 'HTML'; '.htm' = 'HTML' }[[IO.Path]::GetExtension($Path).ToLower()]
        if (-not $Format) { throw "확장자로 형식을 모르겠다: $Path — -Format 을 준다" }
    }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    # ★ 한글은 임시 폴더에 쓰고 옮긴다 — 과업 폴더(H: · 한글 · [ ] 경로)에 직접 쓰게 하면 「접근 허용」 창이 뜬다(B7)
    $dir = Join-Path ([IO.Path]::GetTempPath()) ('hwpcom_' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    [void][IO.Directory]::CreateDirectory($dir)
    $tmp = Join-Path $dir ('out' + [IO.Path]::GetExtension($Path))
    if (-not $Hwp.SaveAs($tmp, $Format, '')) { throw "저장 실패: $Path ($Format)" }
    # 문서는 한글에 열린 채라 그 파일을 잡고 있다 — 옮기지 말고 복사한다. 임시 폴더는 Stop-Hwp 가 치운다
    Copy-Item -LiteralPath $tmp -Destination $Path -Force
    $script:HwpTemps += $dir
    $Path
}

function Open-Hwp {
    <#  기본은 **임시 사본**을 연다. 한글은 연 파일을 다른 형식으로 SaveAs 할 때
        원본까지 다시 쓰는 일이 있었다(_개선 2026-09-19). 원본에 바로 쓰려면 -InPlace.
        돌려주는 값은 실제로 연 경로다. #>
    param($Hwp, [Parameter(Mandatory)][string]$Path, [switch]$InPlace)
    $Path = [IO.Path]::GetFullPath($Path)
    if (-not [IO.File]::Exists($Path)) { throw "없다: $Path" }        # [ ] 든 경로도 글자 그대로
    $target = $Path
    if (-not $InPlace) {
        $dir = Join-Path ([IO.Path]::GetTempPath()) ('hwpcom_' + [guid]::NewGuid().ToString('N').Substring(0, 8))
        New-Item -ItemType Directory $dir | Out-Null
        $script:HwpTemps += $dir                                       # Stop-Hwp 가 치운다 (전에는 렌더마다 쌓였다)
        $target = Join-Path $dir ([IO.Path]::GetFileName($Path))
        [IO.File]::Copy($Path, $target)
    }
    if (-not $Hwp.Open($target, '', 'lock:false;forceopen:true;versionwarning:false')) { throw "한글이 열지 못했다: $Path" }
    $target
}

function Invoke-HwpExperiment {
    <#  실험 한 번 — 준비 → before 저장 → 조작 → after 저장 → 차이.
        한글이 실제로 쓰는 XML 을 배우는 장비다. 결과는 <Out>\<Name>.diff #>
    param([Parameter(Mandatory)][string]$Name, [scriptblock]$Setup, [Parameter(Mandatory)][scriptblock]$Act,
          [Parameter(Mandatory)][string]$Out, [string]$Version)
    $h = Start-Hwp -Version $Version
    try {
        if ($Setup) { & $Setup $h }
        $b = Save-Hwp $h (Join-Path $Out "$Name.before.hwpx") -Force
        & $Act $h
        $a = Save-Hwp $h (Join-Path $Out "$Name.after.hwpx") -Force
    }
    finally { Stop-Hwp $h }
    $py = Get-Command python -EA SilentlyContinue
    if (-not $py) { $py = Get-Command py -EA SilentlyContinue }      # Windows PowerShell 5 에는 ?? 가 없다
    $enc = [Console]::OutputEncoding
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)     # 안 맞추면 파이썬 출력의 한글이 CP949 로 깨진다
    try { & $py.Source -X utf8 (Join-Path $PSScriptRoot 'hwpxdiff.py') $b $a | Set-Content -LiteralPath (Join-Path $Out "$Name.diff") -Encoding utf8 }
    finally { [Console]::OutputEncoding = $enc }
    Join-Path $Out "$Name.diff"
}
