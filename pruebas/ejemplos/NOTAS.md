# Notas de revisión del catálogo

Ejemplo inventado para las pruebas de LectorLocal: las notas de un equipo que mantiene la app de
préstamos de una biblioteca municipal. No es de ningún proyecto real.

## Qué se ha cambiado

### Préstamos

- El cupo diario baja de 5 a 3 libros por socio (`PRESTAMOS_MAX_DIA`): en septiembre hubo socios
  que se llevaban toda la sección de novedades el primer día.
- Un socio puede tener como mucho 8 libros en casa a la vez (`PRESTAMOS_MAX_ACTIVOS`).
- El préstamo dura 21 días. Se puede renovar 2 veces, 14 días cada vez, si nadie ha reservado el
  libro.

### Multas

- La multa es de 0,20 € por libro y día de retraso.
- Con 5 € de deuda el socio queda bloqueado: no puede llevarse libros hasta pagar.
- Las multas se apuntan al devolver el libro, no cada noche: así no hace falta una tarea
  programada.

### Catálogo

- La búsqueda ya no distingue acentos ni mayúsculas: «Garcia» encuentra «García».
- La búsqueda espera 300 ms desde la última tecla antes de preguntar al servidor.
- En el móvil, la lista pasa a una sola columna.

## Qué falta por hacer

1. Avisar por correo de verdad cuando vuelve un libro reservado (ahora solo se apunta en el
   registro).
2. Pagar las multas desde la app.
3. Que el mostrador pueda levantar un bloqueo a mano, con un motivo.
4. Exportar los préstamos del mes en CSV para el ayuntamiento.

## Decisiones

| Tema | Decisión | Por qué |
|---|---|---|
| Base de datos | SQLite | Una sola biblioteca y poco tráfico: no hace falta un servidor aparte |
| Fechas | ISO 8601 en UTC | Para comparar sin líos de horario de verano |
| Errores | Código fijo y texto para el socio | La app decide qué botón enseñar según el código |
| Reservas | Una por libro | Con cola de espera se complicaba el mostrador |

## Preguntas abiertas

- ¿Cuentan los días de cierre (festivos) para las multas?
- ¿Se puede renovar un libro que ya va con retraso?
