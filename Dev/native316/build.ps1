param([string]$Zig = "zig.exe")
$ErrorActionPreference = "Stop"
$saved = @($env:ZIG_GLOBAL_CACHE_DIR, $env:ZIG_LOCAL_CACHE_DIR, $env:TEMP, $env:TMP)
Push-Location $PSScriptRoot
try {
    $out = (New-Item -ItemType Directory -Path ./build -Force).FullName
    $env:ZIG_GLOBAL_CACHE_DIR = "$out/global"
    $env:ZIG_LOCAL_CACHE_DIR = "$out/local"
    $env:TEMP = $out
    $env:TMP = $out
    & $Zig c++ -std=c++17 -fno-exceptions -fno-rtti -target x86_64-windows-gnu -march=x86_64 -O3 -ffreestanding -fno-stack-protector -fno-builtin -g0 -c fast316.cpp -o build/fast316.obj
    if ($LASTEXITCODE) { throw "Compilation failed" }
    & $Zig lld-link /dll /noentry /nodefaultlib /machine:x64 /Brepro /out:build/fast316.dll build/fast316.obj
    if ($LASTEXITCODE) { throw "Link failed" }
    $hash = (Get-FileHash -Algorithm SHA256 ./build/fast316.dll).Hash.ToLowerInvariant()
    Copy-Item -LiteralPath ./build/fast316.dll -Destination ../../Runtime/fast316.dll
    Write-Output "Review and pin this SHA256 in Runtime/fast316.py for release: $hash"
} finally {
    $env:ZIG_GLOBAL_CACHE_DIR, $env:ZIG_LOCAL_CACHE_DIR, $env:TEMP, $env:TMP = $saved
    Pop-Location
}

