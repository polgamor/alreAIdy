# Se ejecuta dentro de Windows Sandbox (lo arranca abrir.ps1): instala Python como lo haria cualquier persona
# y despues Alreaidy. El resto lo escribe quien prueba, como en el README.
param([ValidateSet("testpypi", "pypi")] [string]$Desde = "testpypi")
$ProgressPreference = "SilentlyContinue"
$Host.UI.RawUI.WindowTitle = "Prueba de Alreaidy"
$python = "3.13.17"

function Fallo($que) {
    Write-Host ""
    Write-Host "FALLO: $que" -ForegroundColor Red
    exit 1
}

Write-Host "1/3 Descargando Python $python..."
$instalador = "$env:TEMP\python-$python-amd64.exe"
try {
    Invoke-WebRequest -UseBasicParsing "https://www.python.org/ftp/python/$python/python-$python-amd64.exe" -OutFile $instalador
} catch { Fallo "no se pudo descargar Python: $($_.Exception.Message)" }

Write-Host "2/3 Instalando Python..."
$p = Start-Process $instalador -Wait -PassThru -ArgumentList "/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_launcher=1", "Include_test=0"
if ($p.ExitCode -ne 0) { Fallo "el instalador de Python acabo con el codigo $($p.ExitCode)" }
$env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { Fallo "PowerShell no encuentra 'py' despues de instalar Python" }

if ($Desde -eq "pypi") {
    Write-Host "3/3 Python listo. Alreaidy lo instalas tu, como dice el README."
    $primero = "py -m pip install alreaidy"
} else {
    Write-Host "3/3 Instalando Alreaidy desde TestPyPI..."
    # mcp (y lo que necesita) de PyPI; Alreaidy de TestPyPI, sin dependencias, para no traer copias raras de alli.
    py -m pip install --disable-pip-version-check -q mcp
    if ($LASTEXITCODE -ne 0) { Fallo "pip no pudo instalar mcp" }
    py -m pip install --disable-pip-version-check -q --no-deps --pre --index-url https://test.pypi.org/simple/ alreaidy
    if ($LASTEXITCODE -ne 0) { Fallo "pip no pudo instalar Alreaidy desde TestPyPI" }
    py -m pip show alreaidy | Select-String "^Version"
    $primero = $null
}

Write-Host ""
Write-Host "Listo. Ahora haz lo mismo que haria cualquier persona:" -ForegroundColor Green
$n = 1
if ($primero) { Write-Host "  $n. Aqui:  $primero"; $n++ }
Write-Host "  $n. Aqui:  py -m alreaidy instalar"; $n++
Write-Host "  $n. Abre OTRA ventana de PowerShell (menu Inicio) y prueba:  alreaidy"; $n++
Write-Host "  $n. Y para acabar:  alreaidy desinstalar"
Write-Host ""
