param([Parameter(Mandatory)][string]$Request)
$ErrorActionPreference = 'Stop'
if ($Request -cmatch '^erpnexus-scan://capture/[a-f0-9-]{36}/?$') {
    $legacyFolder = Join-Path ([Environment]::GetFolderPath('MyPictures')) 'ERPnexus-Scanner'
    New-Item -ItemType Directory -Path $legacyFolder -Force | Out-Null
    & (Join-Path $PSScriptRoot 'ScannerLegado.ps1') -Request $Request
    exit
}
# O endereço de destino é formado exclusivamente a partir de origens conhecidas do ERP.
if ($Request -cnotmatch '^erpnexus-scan://direct/(prod|local-[0-9]{1,5}|localhost-[0-9]{1,5})/([a-f0-9]{32})/([A-Za-z0-9_-]{43})/?$') { exit 1 }
$site, $job, $token = $Matches[1], $Matches[2], $Matches[3]
$origin = 'https://erp.universoeletronica.com'
if ($site -ne 'prod') {
    $name, $port = $site.Split('-')
    if ([int]$port -lt 1 -or [int]$port -gt 65535) { exit 1 }
    $address = if ($name -eq 'localhost') { 'localhost' } else { '127.0.0.1' }
    $origin = 'http://{0}:{1}' -f $address,$port
}
Add-Type -AssemblyName System.Net.Http
Add-Type -AssemblyName System.Windows.Forms
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$handler = New-Object Net.Http.HttpClientHandler
$handler.AllowAutoRedirect = $false
$client = New-Object Net.Http.HttpClient($handler)
$client.DefaultRequestHeaders.Authorization = New-Object Net.Http.Headers.AuthenticationHeaderValue('Bearer', $token)
$url = "$origin/api/laboratory/scans/$job"
$jpeg = '{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}'
$form = $null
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
    [byte[]]$data = $image.FileData.BinaryData
    if (!$data.Length -or $data.Length -gt 15MB) { throw 'Use uma resolucao menor. O limite por pagina e de 15 MB.' }
    $form = [Net.Http.MultipartFormDataContent]::new()
    $part = [Net.Http.ByteArrayContent]::new($data)
    $part.Headers.ContentType = [Net.Http.Headers.MediaTypeHeaderValue]::new('image/jpeg')
    $form.Add($part, 'file', ('Digitalizacao-{0}.jpg' -f (Get-Date -Format 'yyyyMMdd-HHmmss')))
    $reply = $client.PostAsync("$url/image", $form).GetAwaiter().GetResult()
    try { $null = $reply.EnsureSuccessStatusCode() } finally { $reply.Dispose() }
} catch {
    $detail = $_.Exception.Message
    try { $client.PostAsync("$url/failed", $null).GetAwaiter().GetResult().Dispose() } catch {}
    [void][Windows.Forms.MessageBox]::Show($detail, 'ERPnexus - Scanner')
} finally {
    if ($form) { $form.Dispose() }
    $client.Dispose()
}
