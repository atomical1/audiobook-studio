# Run on a disposable Windows runner. Exercise the installed shell and WebView2.
param([Parameter(Mandatory)][string]$Installer)

$ErrorActionPreference = 'Stop'
$workspace = Join-Path $env:RUNNER_TEMP "Studio é $([guid]::NewGuid())"
$installDir = Join-Path $workspace 'Application'
$env:STUDIO_ROOT = Join-Path $workspace 'Library'
# The runner can supply an 8.3 alias for the temporary folder.
$env:STUDIO_ROOT = python -c "import os, pathlib; print(pathlib.Path(os.environ['STUDIO_ROOT']).resolve())"
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $workspace 'WebView'

function Wait-StudioLibrary([System.Diagnostics.Process]$Process, [int]$Port) {
    $deadline = [DateTime]::UtcNow.AddSeconds(90)
    while ([DateTime]::UtcNow -lt $deadline) {
        if ($Process.HasExited) { throw "Studio exited during startup ($($Process.ExitCode))" }
        Start-Sleep -Milliseconds 500
        try {
            $pages = Invoke-RestMethod "http://127.0.0.1:$Port/json/list" -TimeoutSec 3
        } catch {
            # WebView2 starts asynchronously.
            continue
        }
        foreach ($page in $pages) {
            if ($page.title -like 'Library *Audiobook Studio' -and
                $page.url -match '^(http://127\.0\.0\.1:\d+)/studio/$') {
                return $Matches[1]
            }
        }
    }
    throw 'WebView2 did not load the React library.'
}

$setup = Start-Process -FilePath $Installer -ArgumentList "/S /D=$installDir" -PassThru -Wait
if ($setup.ExitCode -ne 0) { throw "NSIS failed ($($setup.ExitCode))" }
$apps = @(Get-ChildItem -LiteralPath $installDir -Filter '*.exe' -File -Exclude 'uninstall.exe')
if ($apps.Count -ne 1) { throw 'Expected one installed application' }
foreach ($path in @("$installDir/runtime/python.exe", "$installDir/tools/ffmpeg.exe",
                    "$installDir/tools/ffprobe.exe", "$installDir/tools/sox.exe")) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing $path" }
}

foreach ($launch in 1, 2) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $listener.Start()
    $port = $listener.LocalEndpoint.Port
    $listener.Stop()
    $env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=$port"
    $studio = Start-Process -FilePath $apps[0].FullName -WorkingDirectory $installDir -PassThru
    try {
        $base = Wait-StudioLibrary $studio $port
        $library = Invoke-RestMethod "$base/api/library"
        if ($library.root -ne $env:STUDIO_ROOT) { throw 'Unexpected library directory' }
        if ($launch -eq 1) {
            $book = Invoke-RestMethod "$base/api/import" -Method Post -Headers @{'x-studio'='local'} `
                -Body @{title='First launch'; text='The studio opened.'}
            if (!$book.id) { throw 'Import failed' }
        } elseif ($book.id -notin $library.books.id) {
            throw 'Imported project missing after restart'
        }
        $studio.Refresh()
        if (!$studio.CloseMainWindow() -or !$studio.WaitForExit(20000) -or $studio.ExitCode -ne 0) {
            throw 'Native close failed'
        }
    } finally {
        if (!$studio.HasExited) { $studio.Kill($true) }
        $studio.Dispose()
    }
}
