param([Parameter(Mandatory)][string]$Request)
$ErrorActionPreference = 'Stop'
if ($Request -notmatch '^erpnexus-scan://capture/([a-f0-9-]{36})/?$') { exit 1 }
$id = $Matches[1]
$folder = Join-Path ([Environment]::GetFolderPath('MyPictures')) 'ERPnexus-Scanner'
$target = Join-Path $folder $id
$jpeg = '{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}'
try {
    $dialog = New-Object -ComObject WIA.CommonDialog
    $image = $dialog.ShowAcquireImage(1, 0, 0, $jpeg, $true, $true, $false)
    if (!$image) { throw 'Digitalizacao cancelada.' }
    if ($image.FormatID -ne $jpeg) {
        $process = New-Object -ComObject WIA.ImageProcess
        $process.Filters.Add($process.FilterInfos.Item('Convert').FilterID)
        $process.Filters.Item(1).Properties.Item('FormatID').Value = $jpeg
        $image = $process.Apply($image)
    }
    $image.SaveFile("$target.tmp")
    [IO.File]::Move("$target.tmp", "$target.jpg")
} catch {
    [IO.File]::WriteAllText("$target.error", 'Falha ou cancelamento no scanner.')
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'ERPnexus - Scanner')
} finally {
    if (Test-Path -LiteralPath "$target.tmp") { Remove-Item -LiteralPath "$target.tmp" }
}
