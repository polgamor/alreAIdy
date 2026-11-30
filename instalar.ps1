# LectorLocal: se instala con una sola linea. Abre PowerShell y pega:
#
#   irm https://raw.githubusercontent.com/polgamor/lectorlocal/main/instalar.ps1 | iex
#
# Descarga LectorLocal en tu carpeta de usuario (%LOCALAPPDATA%\LectorLocal, sin permisos de
# administrador), instala Python si no lo tienes (te pregunta antes) y ejecuta instalar.py, que hace
# el resto: mira tu grafica, instala Ollama si falta (tambien preguntando) y descarga su modelo, lo
# registra en Claude Code y en Codex (en los que tengas) y lo prueba. Volver a pegar la misma linea sirve para actualizarlo: tus ajustes
# (lector.yaml) se quedan como estan.
#
# Para probar una version nueva sin tocar la instalacion que ya tienes: con otro nombre, en otra
# carpeta y desde un zip (por ejemplo, el de git archive):
#
#   & .\instalar.ps1 -Nombre lectorlocal-prueba -Carpeta "$env:TEMP\LectorLocal-prueba" -Origen copia.zip
#
# -Si responde que si a todas las preguntas, para usarlo sin nadie delante. Escrito para Windows
# PowerShell 5.1 (el que trae Windows) y sin acentos, para que se lea bien en cualquier consola.
param(
    [string]$Carpeta = (Join-Path $env:LOCALAPPDATA 'LectorLocal'),
    [string]$Nombre = 'lectorlocal',
    [string]$Origen = 'https://github.com/polgamor/lectorlocal/archive/refs/heads/main.zip',
    [switch]$Si
)

function Confirm-LectorLocal([string]$Texto, [bool]$Defecto) {
    # Si o no. Sin nadie delante (sin consola), el defecto; con -Si, si.
    if ($Si) { return $true }
    if ([Console]::IsInputRedirected) { return $Defecto }
    $opciones = if ($Defecto) { 'S/n' } else { 's/N' }
    $respuesta = (Read-Host "$Texto ($opciones)").Trim().ToLower()
    if (-not $respuesta) { return $Defecto }
    return @('s', 'si', 'y', 'yes') -contains $respuesta
}

function Find-PythonLector {
    # La ruta de un Python 3.10 o mas nuevo, o $null. El 'python' de la Microsoft Store (WindowsApps)
    # no cuenta: si Python no esta instalado, solo abre la tienda.
    $ErrorActionPreference = 'SilentlyContinue'
    $candidatos = @()
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        $ruta = & $py.Source -3 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $ruta) { $candidatos += "$ruta".Trim() }
    }
    foreach ($nombre in @('python', 'python3')) {
        $orden = Get-Command $nombre -ErrorAction SilentlyContinue
        if ($orden -and $orden.Source -notlike '*\WindowsApps\*') { $candidatos += $orden.Source }
    }
    $candidatos += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    foreach ($exe in $candidatos) {
        $vale = & $exe -c "import sys; print(sys.version_info >= (3, 10))" 2>$null
        if ($LASTEXITCODE -eq 0 -and "$vale".Trim() -eq 'True') { return $exe }
    }
    return $null
}

function Install-LectorLocal {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'  # en PowerShell 5.1, la barra de progreso hace muy lentas las descargas
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    Write-Host ''
    Write-Host 'LectorLocal: instalacion' -ForegroundColor Cyan
    Write-Host "  1. Descarga LectorLocal en $Carpeta"
    Write-Host '  2. Instala Python, si no lo tienes (te pregunto antes)'
    Write-Host '  3. Mira tu grafica, instala Ollama si no lo tienes (te pregunto antes) y descarga su modelo de IA'
    Write-Host '  4. Lo registra en Claude Code y en Codex (en los que tengas) y lo prueba'
    Write-Host "  5. Te deja el comando $Nombre, para ver el estado, cambiar el modelo o desinstalarlo"
    Write-Host ''
    if (-not (Confirm-LectorLocal 'Seguimos?' $true)) { Write-Host 'Cancelado: no se ha tocado nada.'; return }
    if (Test-Path -LiteralPath (Join-Path $Carpeta '.git')) {
        Write-Host "$Carpeta es una copia de desarrollo (tiene .git): no la sobrescribo. Usa otra carpeta con -Carpeta." -ForegroundColor Yellow
        return
    }

    # 1. Los archivos de LectorLocal, de GitHub o de un zip. Lo que no viene en el zip (tus ajustes,
    #    su entorno de Python) no se toca.
    $temporal = Join-Path $env:TEMP ('lectorlocal-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $temporal | Out-Null
    try {
        $zip = Join-Path $temporal 'lectorlocal.zip'
        if ($Origen -match '^https?://') {
            Write-Host 'Descargando LectorLocal ...'
            Invoke-WebRequest -UseBasicParsing -Uri $Origen -OutFile $zip
        } else {
            Copy-Item -LiteralPath $Origen -Destination $zip
        }
        $abierto = Join-Path $temporal 'archivos'
        Expand-Archive -LiteralPath $zip -DestinationPath $abierto -Force
        $raiz = $abierto
        if (-not (Test-Path -LiteralPath (Join-Path $raiz 'servidor_mcp.py'))) {  # el zip de GitHub trae una carpeta dentro
            $raiz = Get-ChildItem -LiteralPath $abierto -Directory | Select-Object -First 1 | ForEach-Object { $_.FullName }
        }
        if (-not $raiz -or -not (Test-Path -LiteralPath (Join-Path $raiz 'servidor_mcp.py'))) {
            throw 'lo descargado no es LectorLocal'
        }
        # archivo a archivo: Copy-Item -Recurse sobre carpetas que ya existen a veces anida (pruebas\pruebas)
        $raiz = (Get-Item -LiteralPath $raiz).FullName
        Get-ChildItem -LiteralPath $raiz -Recurse -File | ForEach-Object {
            $destino = Join-Path $Carpeta $_.FullName.Substring($raiz.Length).TrimStart('\')
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destino) | Out-Null
            Copy-Item -LiteralPath $_.FullName -Destination $destino -Force
        }
        Write-Host "LectorLocal esta en $Carpeta"
    } catch {
        Write-Host "No he podido descargar LectorLocal: $($_.Exception.Message)" -ForegroundColor Red
        Write-Host 'Comprueba tu conexion y vuelve a pegar el comando.'
        return
    } finally {
        Remove-Item -LiteralPath $temporal -Recurse -Force -ErrorAction SilentlyContinue
    }

    # 2. Python
    $python = Find-PythonLector
    if (-not $python) {
        Write-Host 'No tienes Python 3.10 o mas nuevo, y LectorLocal lo necesita.' -ForegroundColor Yellow
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Write-Host 'Instalalo desde https://www.python.org/downloads/ y vuelve a pegar el comando.'
            return
        }
        if (-not (Confirm-LectorLocal 'Lo instalo ahora con winget, el instalador de Windows (gratis, sin permisos de administrador)?' $true)) {
            Write-Host 'Sin Python no puedo seguir. Cuando lo tengas, vuelve a pegar el comando.'
            return
        }
        & winget install --exact --id Python.Python.3.13 --scope user --silent --accept-package-agreements --accept-source-agreements
        $python = Find-PythonLector
        if (-not $python) {
            Write-Host 'Python se ha instalado, pero esta ventana aun no lo ve: cierrala, abre otra y vuelve a pegar el comando.' -ForegroundColor Yellow
            return
        }
    }

    # 3 y 4. Lo demas lo hace instalar.py: entorno, grafica, Ollama, registro y prueba
    $env:LECTORLOCAL_NOMBRE = $Nombre
    if ($Si) { $env:LECTORLOCAL_SI = '1' }
    try {
        & $python -B (Join-Path $Carpeta 'instalar.py')
        $codigo = $LASTEXITCODE
    } finally {
        Remove-Item Env:LECTORLOCAL_NOMBRE, Env:LECTORLOCAL_SI -ErrorAction SilentlyContinue
    }
    if ($codigo -eq 0) {
        Write-Host "Para actualizarlo, vuelve a pegar el mismo comando." -ForegroundColor Cyan
    } else {
        Write-Host 'La instalacion no ha acabado bien: mira los mensajes de arriba y vuelve a pegar el comando.' -ForegroundColor Yellow
    }
}

Install-LectorLocal
