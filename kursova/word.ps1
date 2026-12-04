# Відкриває зібрані файли у Word: оновлює зміст, зберігає готові .docx і .pdf.
# Неактивований Word на цьому комп'ютері інколи зависає, тому кожна спроба має тайм-аут,
# а зависший власний екземпляр Word закривається (чужі вікна Word не зачіпаються).
param([string]$Dir = "$PSScriptRoot\out", [int]$Tries = 5)
$work = Join-Path $env:TEMP "kursova_word"
New-Item -ItemType Directory -Force $work | Out-Null

foreach ($pair in @(@("kursova_raw.docx", "Kursova_Buslyk_FEI-25s"), @("zavdannia_raw.docx", "Zavdannia_Buslyk_FEI-25s"))) {
  $ok = $false
  for ($i = 1; $i -le $Tries -and -not $ok; $i++) {
    # Унікальна назва: Word пам'ятає файли з обірваних сеансів і на них зависає.
    $tmp = "doc_" + [guid]::NewGuid().ToString("N").Substring(0, 8)
    Copy-Item (Join-Path $Dir $pair[0]) (Join-Path $work ($tmp + ".docx")) -Force
    $before = @(Get-Process WINWORD -ErrorAction SilentlyContinue | ForEach-Object Id)
    $job = Start-Job -ArgumentList $work, ($tmp + ".docx"), $tmp -ScriptBlock {
      param($work, $src, $name)
      $w = New-Object -ComObject Word.Application
      $w.Visible = $false
      $w.DisplayAlerts = 0
      try {
        $d = $w.Documents.Open((Join-Path $work $src), $false, $false, $false)
        foreach ($t in $d.TablesOfContents) { $t.Update() }
        $d.SaveAs2((Join-Path $work ($name + "_out.docx")), 16)
        $d.ExportAsFixedFormat((Join-Path $work ($name + "_out.pdf")), 17)
        "{0}: сторінок {1}" -f $src, $d.ComputeStatistics(2)
        $d.Close($false)
      } finally { $w.Quit() }
    }
    if (Wait-Job $job -Timeout 60) {
      Receive-Job $job
      $ok = Test-Path (Join-Path $work ($tmp + "_out.pdf"))
    } else {
      Stop-Job $job
      "спроба $i зависла"
    }
    Remove-Job $job -Force
    Get-Process WINWORD -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id } |
      Stop-Process -Force -Confirm:$false -ErrorAction SilentlyContinue
  }
  if (-not $ok) { "НЕ ВДАЛОСЯ: " + $pair[1]; exit 1 }
  Copy-Item (Join-Path $work ($tmp + "_out.docx")) (Join-Path $Dir ($pair[1] + ".docx")) -Force
  Copy-Item (Join-Path $work ($tmp + "_out.pdf")) (Join-Path $Dir ($pair[1] + ".pdf")) -Force
}
