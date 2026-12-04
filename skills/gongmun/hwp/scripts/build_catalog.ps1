# build_catalog.ps1 — 설치된 한글에서 자동화 사전(catalog/)을 뽑는다. 판마다 뽑아 하나로 합친다.
#
#   pwsh -NoProfile -File build_catalog.ps1 [-Version 2020]     # 그 판을 뽑고 전체를 다시 합친다
#   pwsh -NoProfile -File build_catalog.ps1 -MergeOnly           # 이미 뽑은 판들만 다시 합친다
#
# 판마다 catalog/raw/v<주버전>/ 에 둔다 (주 버전: 11 = 2020 · 12 = 2022 · 13 = 2024).
#   actions.tsv    실재하는 액션 — **살아 있는 한글**에 CreateAction 으로 하나씩 물어 걸렀다.
#                  후보는 그 판 실행 파일의 문자열 + 다른 판에서 이미 찾은 이름 전부(판마다 DLL 이 달라서).
#   tlb.tsv        그 판 설치 폴더의 HwpObject.tlb 를 **파일로** 읽은 전체 정의(인터페이스·멤버·DISPID·형식·GUID)
#   paramsets.tsv  tlb.tsv 에서 — 파라미터셋(HParameterSet 의 H<셋>)별 항목·형식·쓰기 가능·GUID
#   api.tsv        tlb.tsv 에서 — 자동화 객체(IHwpObject 등)의 메서드·속성
# ★ 파라미터셋·API 를 살아 있는 한글의 Get-Member 로 읽지 않는 이유 — 여러 판이 깔린 PC 에서 등록되지 않은 판에
#   붙으면 그 판이 **등록된 판의 tlb** 로 호출을 해석해, 판 사이에 끼워 넣은 자리부터 엉뚱한 셋이 돌아온다
#   (2026-10-11: 2020 에 붙었더니 셋 211개 중 80개만 맞았다 — 2024 가 75번째에 HViewColorTheme 을 끼웠다).
param([string]$Version, [string]$Out = (Join-Path (Split-Path $PSScriptRoot -Parent) 'catalog'), [switch]$MergeOnly)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'hwpcom.ps1')
$utf8 = [Text.UTF8Encoding]::new($false)
function W($path, $lines) { [IO.File]::WriteAllLines($path, [string[]]$lines, $utf8) }

if (-not $MergeOnly) {
    $hwp = Start-Hwp -Version $Version
    try {
        $verStr = "$($hwp.Version)"
        $major = [int](($verStr -split ',')[0])
        $exe = if ($Version) { (Get-HwpInstalls | Where-Object Major -eq $major | Select-Object -First 1).Path } else { Get-HwpComExe }
        $bin = Split-Path $exe
        $raw = Join-Path $Out "raw\v$major"
        New-Item -ItemType Directory -Force $raw | Out-Null

        # ── 1. 액션 — 살아 있는 한글에 묻는다(CreateAction 은 문자열 호출이라 판이 섞여도 안전) ─────
        $cand = [Collections.Generic.HashSet[string]]::new()
        foreach ($f in 'HwpAppModule.dll', 'Hwp.exe', 'HwpAutomation.dll', 'Hwp.Dlg.dll', 'HwpDialogModule.dll', 'HwpUIFilter.dll', 'Hwp.UxXml.dll', 'shdk.dll') {
            $p = Join-Path $bin $f
            if (-not (Test-Path $p)) { continue }
            $b = [IO.File]::ReadAllBytes($p)
            foreach ($m in [regex]::Matches([Text.Encoding]::Latin1.GetString($b), '(?<![A-Za-z0-9_])[A-Z][A-Za-z0-9]{2,47}(?![A-Za-z0-9_])')) { [void]$cand.Add($m.Value) }
            foreach ($shift in 0, 1) {
                $u = [Text.Encoding]::Unicode.GetString($b, $shift, $b.Length - $shift - (($b.Length - $shift) % 2))
                foreach ($m in [regex]::Matches($u, '(?<![A-Za-z0-9_])[A-Z][A-Za-z0-9]{2,47}(?![A-Za-z0-9_])')) { [void]$cand.Add($m.Value) }
            }
        }
        foreach ($d in Get-ChildItem (Join-Path $Out 'raw') -Directory -EA SilentlyContinue) {
            $f = Join-Path $d.FullName 'actions.tsv'
            if (Test-Path $f) { foreach ($r in Import-Csv $f -Delimiter "`t" -Encoding utf8) { [void]$cand.Add($r.ActID) } }
        }
        $acts = foreach ($n in ($cand | Sort-Object)) {
            $a = $null; try { $a = $hwp.CreateAction($n) } catch {}
            if ($a) { $set = ''; try { $s = $a.CreateSet(); if ($s) { $set = $s.SetID } } catch {}; "$n`t$set" }
        }
        W (Join-Path $raw 'actions.tsv') (@("ActID`tSetID") + $acts)
    }
    finally { Stop-Hwp $hwp }

    # ── 2. 타입 라이브러리 — 파일로 읽는다 ─────────────────────────────────────
    $tlb = Join-Path $bin 'HwpObject.tlb'
    $dump = & (Join-Path $PSScriptRoot 'read_tlb.ps1') $tlb
    W (Join-Path $raw 'tlb.tsv') (@("Interface`tMember`tKind`tDispID`tType`tIID") + $dump)
    $t = $dump | ForEach-Object { $c = $_ -split "`t"; [pscustomobject]@{ I = $c[0]; M = $c[1]; K = $c[2]; D = $c[3]; T = $c[4]; G = $c[5] } }
    $byI = $t | Group-Object I -AsHashTable -AsString
    $ps = foreach ($prop in ($byI['HParameterSet'] | Where-Object K -eq 'get')) {
        $mem = $byI[$prop.M]
        if (-not $mem) { continue }
        $sid = $prop.M -replace '^H', ''
        $puts = @($mem | Where-Object K -in 'put', 'putref' | ForEach-Object M)
        foreach ($m in ($mem | Where-Object { $_.K -eq 'get' -and $_.M -ne 'HSet' })) {
            "$sid`t$($m.M)`t$($m.T)`t$(if ($puts -contains $m.M) { 'get/set' } else { 'get' })`t$($m.G)"
        }
    }
    W (Join-Path $raw 'paramsets.tsv') (@("SetID`tItem`tType`tAccess`tIID") + $ps)
    $objs = 'IHwpObject', 'IXHwpDocuments', 'IXHwpDocument', 'IXHwpWindows', 'IXHwpWindow', 'IDHwpAction', 'IDHwpParameterSet', 'IDHwpParameterArray', 'IDHwpCtrlCode'
    $api = foreach ($o in $objs) { foreach ($m in $byI[$o]) { "$o`t$($m.K)`t$($m.M)`t$($m.T)" } }
    W (Join-Path $raw 'api.tsv') (@("Object`tKind`tName`tType") + $api)
    W (Join-Path $raw 'VERSION') @("hwp=$verStr", "built=$(Get-Date -Format 'yyyy-MM-dd')", "exe=$exe", "tlb=$tlb",
        "actions=$(@($acts).Count)", "paramset_items=$(@($ps).Count)", "api=$(@($api).Count)")
    "한글 $verStr — 액션 $(@($acts).Count) · 파라미터셋 항목 $(@($ps).Count) · API $(@($api).Count) → $raw"
}

# ── 합치기 — 판마다 있나(✓)를 열로 단다 ───────────────────────────────────────
$vers = @(Get-ChildItem (Join-Path $Out 'raw') -Directory | Where-Object Name -match '^v\d+$' | Sort-Object { [int]($_.Name.Substring(1)) })
$cols = $vers.Name
function Merge($file, [string[]]$keyCols, [string[]]$drop = @()) {
    $all = [ordered]@{}; $head = $null
    foreach ($v in $vers) {
        $p = Join-Path $v.FullName $file
        if (-not (Test-Path $p)) { continue }
        $rows = @(Import-Csv $p -Delimiter "`t" -Encoding utf8)
        if (-not $head) { $head = @($rows[0].PSObject.Properties.Name | Where-Object { $drop -notcontains $_ }) }
        foreach ($r in $rows) {
            $k = ($keyCols | ForEach-Object { $r.$_ }) -join "`t"
            if (-not $all.Contains($k)) { $all[$k] = @{ row = $r; in = @{} } }
            $all[$k].in[$v.Name] = $true
        }
    }
    $lines = @((@($head) + $cols) -join "`t")
    foreach ($k in $all.Keys) {
        $r = $all[$k].row
        $lines += ((@($head | ForEach-Object { $r.$_ }) + ($cols | ForEach-Object { if ($all[$k].in[$_]) { '✓' } else { '' } })) -join "`t")
    }
    W (Join-Path $Out $file) $lines
    $only = foreach ($c in $cols) { "$c 에만 $(@($all.Values | Where-Object { $_.in.Count -eq 1 -and $_.in[$c] }).Count)" }
    "{0}: 전체 {1} · {2}" -f $file, $all.Count, ($only -join ' · ')
}
Merge 'actions.tsv' @('ActID')
Merge 'paramsets.tsv' @('SetID', 'Item') @('IID')
Merge 'api.tsv' @('Object', 'Kind', 'Name')
W (Join-Path $Out 'VERSION') @($vers | ForEach-Object { "[$($_.Name)]"; Get-Content (Join-Path $_.FullName 'VERSION') })
