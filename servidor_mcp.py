from mcp.server.mcpserver import MCPServer
import urllib.request
import json

mcp = MCPServer("LectorLocal")

@mcp.tool()
def procesar_texto_pesado(texto: str) -> str:
    """Lee textos masivos usando la IA local para ahorrar tokens."""
    url = "http://localhost:11434/api/generate"
    datos = {
        "model": "llama3.1",
        "prompt": f"Extrae las ideas principales de este texto de forma concisa:\n\n{texto}",
        "stream": False
    }
    
    peticion = urllib.request.Request(
        url, 
        data=json.dumps(datos).encode('utf-8'), 
        method='POST'
    )
    peticion.add_header('Content-Type', 'application/json')
    
    with urllib.request.urlopen(peticion) as respuesta:
        return json.loads(respuesta.read().decode('utf-8'))['response']

if __name__ == "__main__":
    mcp.run()