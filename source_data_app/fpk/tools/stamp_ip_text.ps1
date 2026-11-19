# 在 make_icons 的超采样画布（768x768 BGRA 原始位图文件）上，用系统字体
# 渲染「IP」文字。文字必须用真实字体而不是手绘字形，保证是标准字而非艺术字。
#
# 用法（由 make_icons.py / make_icons.js 调用，也可手动执行）：
#   powershell -NoProfile -ExecutionPolicy Bypass -File stamp_ip_text.ps1 -Raw <canvas.bgra>
#
# 参数均为超采样画布（SS=3, 768x768）坐标系。
param(
    [Parameter(Mandatory = $true)][string]$Raw,
    [string]$Text = "IP",
    [double]$CenterX = 384,   # OLED 屏中心（SS 坐标）
    [double]$CenterY = 309,
    [double]$CapHeight = 150, # 目标大写字高（SS 坐标）
    [byte]$ColorR = 46,       # #2ED3EE
    [byte]$ColorG = 211,
    [byte]$ColorB = 238
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing

$size = 768
$bytes = [IO.File]::ReadAllBytes($Raw)
if ($bytes.Length -ne $size * $size * 4) { throw "raw 尺寸不符: $($bytes.Length)" }

# BGRA 原始字节 -> Bitmap（Format32bppArgb 的内存布局即 BGRA）
$ptr = [Runtime.InteropServices.Marshal]::AllocHGlobal($bytes.Length)
[Runtime.InteropServices.Marshal]::Copy($bytes, 0, $ptr, $bytes.Length)
$bmp = New-Object System.Drawing.Bitmap($size, $size, ($size * 4), [System.Drawing.Imaging.PixelFormat]::Format32bppArgb, $ptr)

try {
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias

    # 按顺序找第一个已安装的字体族（Black 重量最耐缩小，退回常规族加粗）
    $candidates = @(
        @{ Name = "Segoe UI Black"; Style = [System.Drawing.FontStyle]::Regular },
        @{ Name = "Arial Black";    Style = [System.Drawing.FontStyle]::Regular },
        @{ Name = "Segoe UI";       Style = [System.Drawing.FontStyle]::Bold },
        @{ Name = "Arial";          Style = [System.Drawing.FontStyle]::Bold }
    )
    $family = $null
    $style = [System.Drawing.FontStyle]::Regular
    foreach ($c in $candidates) {
        try { $family = New-Object System.Drawing.FontFamily($c.Name); $style = $c.Style; break } catch { }
    }
    if ($null -eq $family) { throw "未找到可用字体（Segoe UI Black / Arial Black / Segoe UI / Arial）" }

    $sf = New-Object System.Drawing.StringFormat

    # 第一遍：em=100 探测墨迹高度（"IP" 无降部，墨迹高度即大写字高），换算目标 em
    $probe = New-Object System.Drawing.Drawing2D.GraphicsPath
    $probe.AddString($Text, $family, $style, 100.0, (New-Object System.Drawing.PointF(0, 0)), $sf)
    $b0 = $probe.GetBounds()
    if ($b0.Height -le 0) { throw "字体墨迹探测失败" }
    $em = 100.0 * $CapHeight / $b0.Height
    $probe.Dispose()

    # 第二遍：按目标字高生成矢量路径，平移到屏幕中心后填充
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddString($Text, $family, $style, [float]$em, (New-Object System.Drawing.PointF(0, 0)), $sf)
    $b = $path.GetBounds()
    $mtx = New-Object System.Drawing.Drawing2D.Matrix
    $mtx.Translate([float]($CenterX - ($b.X + $b.Width / 2.0)), [float]($CenterY - ($b.Y + $b.Height / 2.0)))
    $path.Transform($mtx)
    $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, $ColorR, $ColorG, $ColorB))
    $g.FillPath($brush, $path)

    $g.Flush()
    $g.Dispose()

    $out = New-Object byte[] $bytes.Length
    [Runtime.InteropServices.Marshal]::Copy($ptr, $out, 0, $out.Length)
    [IO.File]::WriteAllBytes($Raw, $out)
    Write-Output ("stamped '{0}' with font '{1}' em={2:F1}" -f $Text, $family.Name, $em)
}
finally {
    $bmp.Dispose()
    [Runtime.InteropServices.Marshal]::FreeHGlobal($ptr)
}
