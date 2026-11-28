import { useEffect, useMemo, useState } from 'react';
import FichaLibro from './FichaLibro.jsx';

// Catálogo de la biblioteca: busca libros, enseña si están disponibles y deja llevarse uno.
// Ejemplo inventado para las pruebas de LectorLocal: no es de ningún proyecto real.

const ESTADOS = {
  disponible: 'Disponible',
  prestado: 'Prestado',
  reservado: 'Reservado',
};

function normalizar(texto) {
  return texto
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '');
}

async function pedir(ruta, opciones = {}) {
  const respuesta = await fetch(ruta, {
    headers: { 'Content-Type': 'application/json' },
    ...opciones,
  });
  const datos = await respuesta.json();
  if (!datos.ok) {
    throw new Error(datos.error || 'Ha habido un problema.');
  }
  return datos;
}

export default function Catalogo({ socio }) {
  const [texto, setTexto] = useState('');
  const [libros, setLibros] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [aviso, setAviso] = useState(null);
  const [elegido, setElegido] = useState(null);

  useEffect(() => {
    let cancelado = false;
    setCargando(true);
    const espera = setTimeout(() => {
      pedir('/api/libros?q=' + encodeURIComponent(texto))
        .then((datos) => {
          if (!cancelado) setLibros(datos.libros);
        })
        .catch((error) => {
          if (!cancelado) setAviso({ tipo: 'error', texto: error.message });
        })
        .finally(() => {
          if (!cancelado) setCargando(false);
        });
    }, 300);
    return () => {
      cancelado = true;
      clearTimeout(espera);
    };
  }, [texto]);

  const visibles = useMemo(() => {
    const buscado = normalizar(texto.trim());
    if (!buscado) return libros;
    return libros.filter(
      (libro) => normalizar(libro.titulo).includes(buscado) || normalizar(libro.autor).includes(buscado),
    );
  }, [libros, texto]);

  async function prestar(libro) {
    setAviso(null);
    try {
      const datos = await pedir('/api/prestamos', {
        method: 'POST',
        body: JSON.stringify({ socio: socio.id, libro: libro.id }),
      });
      setAviso({ tipo: 'ok', texto: 'Te lo puedes llevar hasta el ' + datos.hasta + '.' });
      setLibros((anteriores) =>
        anteriores.map((l) => (l.id === libro.id ? { ...l, estado: 'prestado' } : l)),
      );
    } catch (error) {
      setAviso({ tipo: 'error', texto: error.message });
    }
  }

  return (
    <section className="catalogo">
      <header className="catalogo__cabecera">
        <h1>Catálogo</h1>
        <input
          type="search"
          value={texto}
          onChange={(evento) => setTexto(evento.target.value)}
          placeholder="Busca por título o autor"
          aria-label="Buscar en el catálogo"
        />
      </header>

      {aviso && (
        <p className={'aviso aviso--' + aviso.tipo} role="status">
          {aviso.texto}
        </p>
      )}

      {cargando ? (
        <p className="catalogo__cargando">Buscando…</p>
      ) : visibles.length === 0 ? (
        <p className="catalogo__vacio">No hay libros con ese título o autor.</p>
      ) : (
        <ul className="catalogo__lista">
          {visibles.map((libro) => (
            <li key={libro.id} className={'libro libro--' + libro.estado}>
              <button type="button" className="libro__titulo" onClick={() => setElegido(libro)}>
                {libro.titulo}
              </button>
              <span className="libro__autor">{libro.autor}</span>
              <span className="libro__estado">{ESTADOS[libro.estado] ?? libro.estado}</span>
              {libro.estado === 'disponible' && (
                <button type="button" className="boton" onClick={() => prestar(libro)}>
                  Llévatelo
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {elegido && <FichaLibro id={elegido.id} onCerrar={() => setElegido(null)} />}
    </section>
  );
}
