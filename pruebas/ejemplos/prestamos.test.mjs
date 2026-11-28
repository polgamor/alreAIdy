// Pruebas de las reglas de préstamo de la biblioteca.
// Ejemplo inventado para las pruebas de LectorLocal: no es de ningún proyecto real.
import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { calcularMulta, fechaDevolucion, puedePrestar } from '../src/reglas.mjs';

const socio = (cambios = {}) => ({ id: 7, deuda: 0, prestadosHoy: 0, activos: 2, ...cambios });
const libro = (cambios = {}) => ({ id: 42, estado: 'disponible', reservadoPor: null, ...cambios });

describe('puedePrestar', () => {
  test('un socio sin deudas puede llevarse un libro disponible', () => {
    assert.deepEqual(puedePrestar(socio(), libro()), { ok: true });
  });

  test('con 5 euros de deuda queda bloqueado', () => {
    assert.deepEqual(puedePrestar(socio({ deuda: 5 }), libro()), { ok: false, codigo: 'socio_bloqueado' });
  });

  test('el cuarto libro del dia no se presta', () => {
    assert.deepEqual(puedePrestar(socio({ prestadosHoy: 3 }), libro()), { ok: false, codigo: 'cupo_agotado' });
  });

  test('con 8 libros en casa no se presta otro', () => {
    assert.deepEqual(puedePrestar(socio({ activos: 8 }), libro()), { ok: false, codigo: 'demasiados_activos' });
  });

  test('un libro prestado no se puede llevar', () => {
    assert.deepEqual(puedePrestar(socio(), libro({ estado: 'prestado' })), { ok: false, codigo: 'libro_prestado' });
  });

  test('un libro reservado solo se lo lleva quien lo reservo', () => {
    assert.equal(puedePrestar(socio(), libro({ reservadoPor: 9 })).codigo, 'libro_reservado');
    assert.deepEqual(puedePrestar(socio({ id: 9 }), libro({ reservadoPor: 9 })), { ok: true });
  });
});

describe('calcularMulta', () => {
  test('a tiempo, sin multa', () => {
    assert.equal(calcularMulta('2026-03-21', '2026-03-21'), 0);
  });

  test('20 centimos por dia de retraso', () => {
    assert.equal(calcularMulta('2026-03-21', '2026-03-28'), 1.4);
  });

  test('redondea a centimos', () => {
    assert.equal(calcularMulta('2026-03-01', '2026-03-04'), 0.6);
  });
});

describe('fechaDevolucion', () => {
  test('21 dias despues del prestamo', () => {
    assert.equal(fechaDevolucion('2026-03-01'), '2026-03-22');
  });

  test('cruza bien el cambio de mes', () => {
    assert.equal(fechaDevolucion('2026-01-20'), '2026-02-10');
  });
});
