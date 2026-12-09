# Prueba Alreaidy en un Windows limpio y desechable (Windows Sandbox), como lo haria cualquier persona.
# Sin grafica (vGPU desactivada): tiene que salir el aviso de que la grafica no llega para la IA.
# Al cerrar la ventana de Sandbox se borra todo: este PC no se toca.
#
# Uso, desde la carpeta del proyecto:
#   powershell -ExecutionPolicy Bypass -File pruebas\sandbox\abrir.ps1             (la ultima de TestPyPI)
#   powershell -ExecutionPolicy Bypass -File pruebas\sandbox\abrir.ps1 -Desde pypi (la publicada, como dice el README)
param([ValidateSet("testpypi", "pypi")] [string]$Desde = "testpypi")

if (-not (Test-Path "$env:WINDIR\System32\WindowsSandbox.exe")) {
    Write-Host "Falta Windows Sandbox. Para activarlo (hace falta administrador y reiniciar):"
    Write-Host "  Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All"
    Write-Host "o en 'Activar o desactivar las caracteristicas de Windows' > 'Espacio aislado de Windows'."
    exit 1
}

# La configuracion lleva la ruta entera de esta carpeta, que se comparte con Sandbox (solo lectura).
$carpeta = [System.Security.SecurityElement]::Escape($PSScriptRoot)
$wsb = Join-Path $env:TEMP "alreaidy-sandbox.wsb"
$xml = @"
<Configuration>
  <vGPU>Disable</vGPU>
  <Networking>Enable</Networking>
  <MemoryInMB>4096</MemoryInMB>
  <MappedFolders>
    <MappedFolder>
      <HostFolder>$carpeta</HostFolder>
      <SandboxFolder>C:\Prueba</SandboxFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
  </MappedFolders>
  <LogonCommand>
    <Command>cmd.exe /c start powershell.exe -NoExit -ExecutionPolicy Bypass -File C:\Prueba\preparar.ps1 -Desde $Desde</Command>
  </LogonCommand>
</Configuration>
"@
[System.IO.File]::WriteAllText($wsb, $xml)
Write-Host "Abriendo Windows Sandbox (Alreaidy desde $Desde)..."
Start-Process $wsb
