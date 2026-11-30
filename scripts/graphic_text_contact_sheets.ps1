param([ValidateSet('map','inventory','ui')][string]$Group='map')
# Reproducible preview montage only; never writes game resources.
Add-Type -AssemblyName System.Drawing
$taskRoot = Split-Path $PSScriptRoot -Parent
$taskOut = Join-Path $taskRoot 'analysis/graphics'
$taskNames = switch($Group) {
    'map' { @('TTBL_GLOBAL_DAT_12522','TTBL_GLOBAL_DAT_12523','TTBL_GLOBAL_DAT_12524','TTBL_GLOBAL_DAT_12535','TTBL_GLOBAL_DAT_12555','TTBL_INFO_DAT_12522','TEX_12573_TM2_12573') }
    'inventory' { @('IMENU_IMENU_PL01_DAT_29616','IMENU_IMENU_PL01_DAT_29620','IMENU_IMR_1_DAT_29620','IMENU_IMR_1_DAT_29621','TEX_12613_TM2_12613','TEX_12614_TM2_12614') }
    'ui' { @('TTBL_DETAIL_DAT_29402','TTBL_DETAIL_DAT_29408','NAVI_NAVI_DAT_29506','ATLAS_ATL0_DAT_13104','OPTION_OPTION_DAT_29800','OPTION_OPTION_DAT_29801','GAMERESULT_GAMERESULT_DAT_29850') }
}
$taskFiles = foreach($taskName in $taskNames) { foreach($taskEdition in @('jp','undub')) { Join-Path $taskOut ($taskEdition+'_'+$taskName+'.png') } }
$taskCanvas = New-Object System.Drawing.Bitmap(1200, ([int][Math]::Ceiling($taskFiles.Count/4)*260))
$taskGraphics = [System.Drawing.Graphics]::FromImage($taskCanvas)
$taskGraphics.Clear([System.Drawing.Color]::FromArgb(55,55,55))
$taskFont = New-Object System.Drawing.Font('Arial',8)
try {
    for($taskIndex=0;$taskIndex -lt $taskFiles.Count;$taskIndex++) {
        $taskImage=[System.Drawing.Image]::FromFile($taskFiles[$taskIndex])
        try {
            $taskX=($taskIndex%4)*300; $taskY=[int][Math]::Floor($taskIndex/4)*260
            $taskScale=[Math]::Min(290/$taskImage.Width,230/$taskImage.Height)
            $taskGraphics.DrawImage($taskImage,$taskX,$taskY,[int]($taskImage.Width*$taskScale),[int]($taskImage.Height*$taskScale))
            $taskGraphics.DrawString([IO.Path]::GetFileNameWithoutExtension($taskFiles[$taskIndex]),$taskFont,[System.Drawing.Brushes]::White,$taskX,$taskY+234)
        } finally { $taskImage.Dispose() }
    }
    $taskCanvas.Save((Join-Path $taskOut ($Group+'_comparison.png')))
} finally { $taskFont.Dispose(); $taskGraphics.Dispose(); $taskCanvas.Dispose() }
