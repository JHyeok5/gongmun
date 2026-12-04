# read_tlb.ps1 — 한글 타입 라이브러리(.tlb) 파일을 직접 읽는다. 한글을 띄우지 않는다.
#
#   pwsh -NoProfile -File read_tlb.ps1 <HwpObject.tlb> [-Out <tsv>]
#
# 출력 열: 인터페이스 · 멤버 · 종류(get/put/putref/method/var) · DISPID · 형식 · 인터페이스 GUID
# 왜 파일을 읽나 — 여러 판이 깔린 PC 에서 살아 있는 한글에 Get-Member 를 하면 **COM 에 등록된 판의
# 형식 정보**가 섞여 들어온다(2026-10-11: 2020 에 붙었는데 Style 셋 항목이 파일 열기 셋 항목으로 나왔다).
# 판마다 설치 폴더의 .tlb 를 읽으면 그 판의 정의가 섞임 없이 나온다.
param([Parameter(Mandatory, Position = 0)][string]$Path, [string]$Out)

if (-not ('HwpTlb' -as [type])) {
    Add-Type -TypeDefinition @'
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Runtime.InteropServices.ComTypes;
public static class HwpTlb {
    [DllImport("oleaut32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void LoadTypeLibEx(string file, int regKind, out ITypeLib lib);   // 2 = REGKIND_NONE (등록 안 함)
    static string TypeName(ITypeInfo ti, TYPEDESC td) {
        VarEnum vt = (VarEnum)td.vt;
        if (vt == VarEnum.VT_PTR) return TypeName(ti, (TYPEDESC)Marshal.PtrToStructure(td.lpValue, typeof(TYPEDESC)));
        if (vt == VarEnum.VT_USERDEFINED) {
            ITypeInfo r; ti.GetRefTypeInfo((int)(long)td.lpValue, out r);
            string n, d, h; int c; r.GetDocumentation(-1, out n, out d, out c, out h); return n;
        }
        return vt.ToString().Replace("VT_", "");
    }
    public static List<string> Dump(string path) {
        ITypeLib lib; LoadTypeLibEx(path, 2, out lib);
        var res = new List<string>();
        for (int i = 0; i < lib.GetTypeInfoCount(); i++) {
            ITypeInfo ti; lib.GetTypeInfo(i, out ti);
            string name, doc, help; int ctx; ti.GetDocumentation(-1, out name, out doc, out ctx, out help);
            IntPtr pa; ti.GetTypeAttr(out pa);
            TYPEATTR a = (TYPEATTR)Marshal.PtrToStructure(pa, typeof(TYPEATTR));
            for (int f = 0; f < a.cFuncs; f++) {
                IntPtr pf; ti.GetFuncDesc(f, out pf);
                FUNCDESC fd = (FUNCDESC)Marshal.PtrToStructure(pf, typeof(FUNCDESC));
                string[] nm = new string[1]; int cn; ti.GetNames(fd.memid, nm, 1, out cn);
                string kind = fd.invkind == INVOKEKIND.INVOKE_PROPERTYGET ? "get" : fd.invkind == INVOKEKIND.INVOKE_PROPERTYPUT ? "put"
                            : fd.invkind == INVOKEKIND.INVOKE_PROPERTYPUTREF ? "putref" : "method";
                string type = TypeName(ti, fd.elemdescFunc.tdesc);
                if (kind == "put" && fd.cParams > 0) {
                    ELEMDESC e = (ELEMDESC)Marshal.PtrToStructure(fd.lprgelemdescParam, typeof(ELEMDESC));
                    type = TypeName(ti, e.tdesc);
                }
                res.Add(name + "\t" + nm[0] + "\t" + kind + "\t" + fd.memid + "\t" + type + "\t" + a.guid.ToString());
                ti.ReleaseFuncDesc(pf);
            }
            for (int v = 0; v < a.cVars; v++) {
                IntPtr pv; ti.GetVarDesc(v, out pv);
                VARDESC vd = (VARDESC)Marshal.PtrToStructure(pv, typeof(VARDESC));
                string[] nm = new string[1]; int cn; ti.GetNames(vd.memid, nm, 1, out cn);
                res.Add(name + "\t" + nm[0] + "\tvar\t" + vd.memid + "\t" + TypeName(ti, vd.elemdescVar.tdesc) + "\t" + a.guid.ToString());
                ti.ReleaseVarDesc(pv);
            }
            ti.ReleaseTypeAttr(pa);
        }
        return res;
    }
}
'@
}
$rows = [HwpTlb]::Dump([IO.Path]::GetFullPath($Path))
if ($Out) { [IO.File]::WriteAllLines($Out, [string[]](@("Interface`tMember`tKind`tDispID`tType`tIID") + $rows), [Text.UTF8Encoding]::new($false)); "$($rows.Count)행 → $Out" }
else { $rows }
