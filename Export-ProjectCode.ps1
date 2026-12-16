param (
    [string]$FolderPath = ".",
    [string]$OutputPath = ".\all_code.txt",
    [string[]]$Extensions = @(".py", ".html", ".css"),
    [string[]]$ExcludeFolders = @(".venv")
)

$resolvedFolder = (Resolve-Path -Path $FolderPath).Path
$resolvedOut = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputPath)
$utf8Encoding = New-Object System.Text.UTF8Encoding($false)

$files = @(Get-ChildItem -LiteralPath $resolvedFolder -Recurse -File | Where-Object {
    if ($_.Extension -notin $Extensions -or $_.FullName -eq $resolvedOut) {
        return $false
    }

    $relPath = $_.FullName.Substring($resolvedFolder.Length).TrimStart('\', '/')
    $parts = $relPath -split '[\\/]'
    if ($parts.Length -gt 1) {
        foreach ($dir in $parts[0..($parts.Length - 2)]) {
            if ($dir -in $ExcludeFolders) {
                return $false
            }
        }
    }

    return $true
})

$writer = New-Object System.IO.StreamWriter($resolvedOut, $false, $utf8Encoding)

try {
    foreach ($file in $files) {
        $relativePath = $file.FullName.Substring($resolvedFolder.Length).TrimStart('\', '/')

        $header = @"
================================================================================
File name:     $($file.Name)
Relative path: $relativePath
Type:          $($file.Extension)
Size:          $($file.Length) bytes
Last modified: $($file.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss"))
================================================================================
"@
        $writer.WriteLine($header)

        $content = [System.IO.File]::ReadAllText($file.FullName, [System.Text.Encoding]::UTF8)
        $writer.WriteLine($content)
        $writer.WriteLine("")
    }
}
finally {
    $writer.Dispose()
}

Write-Host "Processed files: $($files.Count). Saved to: $resolvedOut"