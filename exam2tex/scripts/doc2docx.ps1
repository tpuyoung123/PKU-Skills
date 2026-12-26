param(
    [Parameter(Mandatory = $true)][string]$Source,
    [Parameter(Mandatory = $true)][string]$Dest
)
$ErrorActionPreference = 'Stop'
$src = (Resolve-Path -LiteralPath $Source).Path
$destFull = [System.IO.Path]::GetFullPath($Dest)
$destDir = [System.IO.Path]::GetDirectoryName($destFull)
if (-not (Test-Path -LiteralPath $destDir)) {
    New-Item -ItemType Directory -Path $destDir -Force | Out-Null
}
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($src, $false, $true)
    # 16 = wdFormatDocumentDefault (.docx)
    $doc.SaveAs2($destFull, 16)
    $doc.Close($false)
}
finally {
    $word.Quit()
}
Write-Output "OK $destFull"
