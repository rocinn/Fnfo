# 重新生成 index.html 内嵌的三个零件几何数据(build_data.py 的 PowerShell 移植,
# 本机无 Python 时用: powershell -ExecutionPolicy Bypass -File build_data.ps1)
# 读取 ../stl/ 下的 ASCII STL(OpenSCAD 导出),按装配关系变换到设备坐标系,
# 量化为 0.01mm 精度的 int16 后 base64 内嵌进 index.html 的 var DATA = {...};
$ErrorActionPreference = 'Stop'

$stlDir = Join-Path $PSScriptRoot '..\stl'
$index  = Join-Path $PSScriptRoot 'index.html'

# 装配坐标(设备系): X 0..40, Y 0..48(前为 +Y), Z 0..42, 整体再减去 (20, 24, 21) 居中
#   base : 原样(X 0..40, Y 0..45, Z 0..6.3)
#   cover: 原样(Z 6.3..42, Y 0..44.8,立于 base 顶面)
#   shim : 局部 (x, y, z) -> 设备 (x, 48 - z, y)  竖立为前面板,背面贴 Y=44.8
$CENTER = @(20.0, 24.0, 21.0)
$PARTS  = @(
    ,@('cover', 'esp32c3_cover.stl')
    ,@('base',  'esp32c3_base.stl')
    ,@('shim',  'display_shim.stl')
)

$data = [ordered]@{}
foreach ($p in $PARTS) {
    $part = $p[0]; $name = $p[1]
    $coords = New-Object 'System.Collections.Generic.List[double]'
    foreach ($ln in [IO.File]::ReadAllLines((Join-Path $stlDir $name))) {
        $t = $ln.Trim()
        if ($t.StartsWith('vertex ')) {
            $c = $t.Substring(7) -split '\s+'
            $coords.Add([double]$c[0]); $coords.Add([double]$c[1]); $coords.Add([double]$c[2])
        }
    }
    $n = $coords.Count / 3
    if ($n -ne [int]$n) { throw "${name}: 顶点数 $n 不是 3 的倍数" }

    $bytes = New-Object byte[] ($coords.Count * 2)
    $i = 0
    for ($j = 0; $j -lt $coords.Count; $j += 3) {
        if ($part -eq 'shim') { $d = @($coords[$j], (48.0 - $coords[$j + 2]), $coords[$j + 1]) }
        else                  { $d = @($coords[$j], $coords[$j + 1], $coords[$j + 2]) }
        for ($k = 0; $k -lt 3; $k++) {
            $q = [math]::Round(($d[$k] - $CENTER[$k]) * 100) -band 0xFFFF
            $bytes[$i++] = [byte]($q -band 0xFF)
            $bytes[$i++] = [byte](($q -shr 8) -band 0xFF)
        }
    }
    $data[$part] = [Convert]::ToBase64String($bytes)
}

$json = ($data.Keys | ForEach-Object { '"{0}": "{1}"' -f $_, $data[$_] }) -join ', '
$json = '{' + $json + '}'

$html = [IO.File]::ReadAllText($index)
$rx = [regex]'var DATA = \{.*?\};'
if (-not $rx.IsMatch($html)) { throw 'index.html 中未找到 var DATA = {...} 占位' }
[IO.File]::WriteAllText($index, $rx.Replace($html, 'var DATA = ' + $json + ';', 1),
                        [Text.UTF8Encoding]::new($false))
Write-Host ("已更新 {0} ({1})" -f (Split-Path $index -Leaf),
            (($data.Keys | ForEach-Object { '{0}: {1}KB' -f $_, [int]($data[$_].Length / 1024) }) -join ', '))
