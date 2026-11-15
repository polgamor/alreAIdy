# Sustituto minimo del SDK de MCP para probar la logica sin instalarlo.
class MCPServer:
    def __init__(self, nombre, **kw):
        self.nombre = nombre
        self.herramientas = {}
    def tool(self, *a, **k):
        def registrar(f):
            self.herramientas[f.__name__] = f
            return f
        return registrar
    def run(self):
        pass
