# Optional Windows x64 acceleration

Both accelerators have Python fallbacks. The normal desktop, command line and MCP entry points work with Python and Pillow alone. The version command reports the active ranking backend. The source checkout includes the C and C++ sources, and the Windows release ZIP also includes the two verified DLLs.

To rebuild, use PowerShell at the repository root with **Zig 0.14.1 for Windows x64** available on PATH. The scripts create temporary build directories next to the source files and replace the corresponding DLLs under `Runtime`.

```powershell
.\Dev\native316\build.ps1 -Zig zig.exe
.\Dev\simd315\build.ps1 -Zig zig.exe
Get-FileHash -Algorithm SHA256 .\Runtime\fast316.dll, .\Runtime\scan315.dll
.\.venv\Scripts\python.exe -I -B -X utf8 .\Runtime\start319.py --version
```

| File | Expected SHA-256 |
| --- | --- |
| `fast316.dll` | `a5338c6c6b8731b15f4db7b319b50811c8082c33895be472c78d7efa43ebdfa0` |
| `scan315.dll` | `5534ff05e98e09727ce6c351edeabdf22485949d4cf7ee984a8df90399db0c82` |

The wrappers check the DLL size and SHA-256 before loading, then choose AVX2 or SSE2 based on processor and OS support. A missing DLL or a digest mismatch leaves the fallback active. If the hashes differ, verify the Zig version and source checkout before using the output. Keep the digest checks intact.

`fast316.cpp` accelerates candidate ranking, exact pixel comparisons and evidence window selection. `scan315.c` searches the aligned RGB24 stream for an individual color. File names reflect earlier interfaces retained in 3.19.0.
