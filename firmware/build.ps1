$ErrorActionPreference = "Stop"
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $tools = $env:FC60_TOOLS
    if (-not $tools) { $tools = Join-Path $PWD.Path '..\FC-Cartridge-Dumper.local\tools' }
    $avr = Join-Path $tools 'avr\bin'
    function Get-FC60AvrTool([string]$Name) {
        $path = Join-Path $avr "$Name.exe"
        if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
        return (Get-Command $Name -CommandType Application -ErrorAction Stop).Source
    }
    $compiler = Get-FC60AvrTool 'avr-gcc'
    $copy = Get-FC60AvrTool 'avr-objcopy'
    $size = Get-FC60AvrTool 'avr-size'
    New-Item -ItemType Directory -Path .\build -Force | Out-Null
    & $compiler -mmcu=atmega328p -DF_CPU=16000000UL -std=gnu11 -Wall -Wextra -Werror -Os -ffunction-sections -fdata-sections "-Wl,--gc-sections" -o build\fc60.elf firmware\fc60.c
    if ($LASTEXITCODE) {throw "avr-gcc failed"}
    & $copy -O ihex -R .eeprom build\fc60.elf build\fc60.hex
    if ($LASTEXITCODE) {throw "HEX export failed"}
    & $size build\fc60.elf
    if ($LASTEXITCODE) {throw "avr-size failed"}
    if ((Get-FileHash -LiteralPath .\build\fc60.hex).Hash -eq (Get-FileHash -LiteralPath .\firmware\fc60.hex).Hash) {
        Write-Output "PASS: build/fc60.hex matches firmware/fc60.hex"
    } else {
        Write-Warning "New build differs from firmware/fc60.hex. Review build/fc60.hex before replacing the release."
    }
} finally {
    Pop-Location
}
