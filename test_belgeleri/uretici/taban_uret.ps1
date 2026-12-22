# Resmi EK-1 sablonundan bos PDF tabanlari uretir (Microsoft Word gerekir).
$ErrorActionPreference = 'Stop'
$taban = Join-Path $PSScriptRoot 'taban'
$word = New-Object -ComObject Word.Application
try {
  $word.Visible = $false
  Get-ChildItem $taban -Filter *.docx | ForEach-Object {
    $doc = $word.Documents.Open($_.FullName, $false, $true)
    $doc.ExportAsFixedFormat([IO.Path]::ChangeExtension($_.FullName, 'pdf'), 17)
    $doc.Close($false)
  }
} finally { $word.Quit() }
