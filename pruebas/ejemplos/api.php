<?php
/**
 * API de préstamos de la Biblioteca Municipal.
 * Ejemplo inventado para las pruebas de LectorLocal: no es de ningún proyecto real.
 *
 * Rutas:
 *   GET  /api/libros                    catálogo, con búsqueda por título o autor
 *   GET  /api/libros/{id}               ficha de un libro
 *   POST /api/prestamos                 prestar un libro a un socio
 *   POST /api/devoluciones              devolver un libro (y apuntar la multa si llega tarde)
 *   POST /api/renovaciones              alargar un préstamo, si nadie ha reservado el libro
 *   GET  /api/socios/{id}/prestamos     préstamos activos de un socio
 *
 * Todo responde en JSON: {"ok": true, ...} o {"ok": false, "codigo": "...", "error": "texto para el socio"}.
 */

declare(strict_types=1);

const PRESTAMOS_MAX_DIA = 3;        // préstamos que puede hacer un socio en un mismo día
const PRESTAMOS_MAX_ACTIVOS = 8;    // libros que puede tener en casa a la vez
const DIAS_PRESTAMO = 21;
const DIAS_RENOVACION = 14;
const MAX_RENOVACIONES = 2;
const MULTA_POR_DIA = 0.20;         // euros por libro y día de retraso
const MULTA_BLOQUEO = 5.00;         // con esta deuda, el socio no puede llevarse más libros

# ---------------------------------------------------------------- textos

/**
 * El texto que ve el socio para cada error. Los códigos no cambian: la app los usa para
 * decidir qué botón enseñar (por ejemplo, "pagar multa").
 */
function biblioteca_texto_error(string $codigo): string
{
    $textos = [
        'socio_desconocido'  => 'No encontramos tu carné. Revisa el número o pásate por el mostrador.',
        'socio_bloqueado'    => 'Tienes multas pendientes. Págalas para volver a llevarte libros.',
        'cupo_agotado'       => 'Hoy ya te has llevado el máximo de libros. Vuelve mañana.',
        'demasiados_activos' => 'Ya tienes el máximo de libros en casa. Devuelve alguno primero.',
        'libro_desconocido'  => 'Ese libro no está en el catálogo.',
        'libro_prestado'     => 'Ese libro está prestado. Puedes reservarlo y te avisamos.',
        'libro_reservado'    => 'Ese libro está reservado para otro socio.',
        'sin_prestamo'       => 'No tienes ese libro en préstamo.',
        'sin_renovaciones'   => 'Ya has renovado este préstamo el máximo de veces.',
        'entrada_invalida'   => 'Faltan datos o no tienen el formato correcto.',
    ];
    return $textos[$codigo] ?? 'Ha habido un problema. Inténtalo de nuevo en un rato.';
}

/**
 * La respuesta de error de todas las acciones: el código, para la app, y el texto, para el socio.
 */
function biblioteca_error(string $codigo): array
{
    return ['ok' => false, 'codigo' => $codigo, 'error' => biblioteca_texto_error($codigo)];
}

# ---------------------------------------------------------------- base de datos

function biblioteca_conectar(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $pdo = new PDO(getenv('BIBLIOTECA_DSN') ?: 'sqlite:' . __DIR__ . '/biblioteca.db');
        $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
        $pdo->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
    }
    return $pdo;
}

function biblioteca_uno(string $sql, array $parametros = []): ?array
{
    $consulta = biblioteca_conectar()->prepare($sql);
    $consulta->execute($parametros);
    $fila = $consulta->fetch();
    return $fila === false ? null : $fila;
}

function biblioteca_todos(string $sql, array $parametros = []): array
{
    $consulta = biblioteca_conectar()->prepare($sql);
    $consulta->execute($parametros);
    return $consulta->fetchAll();
}

function biblioteca_socio(int $id): ?array
{
    return biblioteca_uno('SELECT id, nombre, carne, correo, alta FROM socios WHERE id = ?', [$id]);
}

function biblioteca_libro(int $id): ?array
{
    return biblioteca_uno('SELECT id, titulo, autor, isbn, estado, reservado_por FROM libros WHERE id = ?', [$id]);
}

function biblioteca_deuda(int $socio): float
{
    $fila = biblioteca_uno('SELECT COALESCE(SUM(importe), 0) AS total FROM multas WHERE socio_id = ? AND pagada = 0', [$socio]);
    return (float) ($fila['total'] ?? 0);
}

function biblioteca_prestamos_activos(int $socio): array
{
    return biblioteca_todos(
        'SELECT p.id, p.libro_id, l.titulo, p.desde, p.hasta, p.renovaciones'
        . ' FROM prestamos p JOIN libros l ON l.id = p.libro_id'
        . ' WHERE p.socio_id = ? AND p.devuelto IS NULL ORDER BY p.hasta',
        [$socio]
    );
}

# ---------------------------------------------------------------- límites

/**
 * Cuenta los préstamos que el socio ha hecho hoy. Si llega a PRESTAMOS_MAX_DIA, el cupo del día
 * está agotado y no puede llevarse más libros hasta mañana.
 */
function biblioteca_cupo_del_dia(int $socio): bool
{
    $hoy = date('Y-m-d');
    $fila = biblioteca_uno('SELECT COUNT(*) AS hechos FROM prestamos WHERE socio_id = ? AND date(desde) = ?', [$socio, $hoy]);
    $hechos = (int) ($fila['hechos'] ?? 0);
    return $hechos < PRESTAMOS_MAX_DIA;
}

# ---------------------------------------------------------------- préstamos

/**
 * Presta un libro. Comprueba, por este orden: que el socio existe, que no debe tanto como para
 * estar bloqueado, que no ha agotado el cupo del día ni tiene demasiados libros en casa, y que el
 * libro existe, no está prestado y no está reservado para otro socio.
 */
function biblioteca_prestar(int $socio, int $libro): array
{
    $datos_socio = biblioteca_socio($socio);
    if ($datos_socio === null) {
        return biblioteca_error('socio_desconocido');
    }
    if (biblioteca_deuda($socio) >= MULTA_BLOQUEO) {
        return biblioteca_error('socio_bloqueado');
    }
    if (!biblioteca_cupo_del_dia($socio)) {
        return biblioteca_error('cupo_agotado');
    }
    if (count(biblioteca_prestamos_activos($socio)) >= PRESTAMOS_MAX_ACTIVOS) {
        return biblioteca_error('demasiados_activos');
    }
    $datos_libro = biblioteca_libro($libro);
    if ($datos_libro === null) {
        return biblioteca_error('libro_desconocido');
    }
    if ($datos_libro['estado'] === 'prestado') {
        return biblioteca_error('libro_prestado');
    }
    if ($datos_libro['reservado_por'] !== null && (int) $datos_libro['reservado_por'] !== $socio) {
        return biblioteca_error('libro_reservado');
    }

    $desde = new DateTimeImmutable('now');
    $hasta = $desde->modify('+' . DIAS_PRESTAMO . ' days');
    $pdo = biblioteca_conectar();
    $pdo->beginTransaction();
    try {
        $pdo->prepare('INSERT INTO prestamos (socio_id, libro_id, desde, hasta, renovaciones) VALUES (?, ?, ?, ?, 0)')
            ->execute([$socio, $libro, $desde->format('c'), $hasta->format('c')]);
        $pdo->prepare('UPDATE libros SET estado = ?, reservado_por = NULL WHERE id = ?')
            ->execute(['prestado', $libro]);
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        biblioteca_registrar('error', 'No se ha podido guardar el préstamo: ' . $e->getMessage());
        return biblioteca_error('error_interno');
    }
    biblioteca_registrar('info', "Préstamo: socio $socio, libro $libro, hasta " . $hasta->format('Y-m-d'));
    return ['ok' => true, 'titulo' => $datos_libro['titulo'], 'hasta' => $hasta->format('Y-m-d')];
}

/**
 * Devuelve un libro. Si llega tarde, apunta una multa de MULTA_POR_DIA por cada día de retraso, y
 * si alguien lo había reservado, le avisa.
 */
function biblioteca_devolver(int $socio, int $libro): array
{
    $prestamo = biblioteca_uno('SELECT id, hasta FROM prestamos WHERE socio_id = ? AND libro_id = ? AND devuelto IS NULL', [$socio, $libro]);
    if ($prestamo === null) {
        return biblioteca_error('sin_prestamo');
    }
    $hoy = new DateTimeImmutable('today');
    $multa = biblioteca_calcular_multa(new DateTimeImmutable($prestamo['hasta']), $hoy);
    $pdo = biblioteca_conectar();
    $pdo->beginTransaction();
    $pdo->prepare('UPDATE prestamos SET devuelto = ? WHERE id = ?')->execute([$hoy->format('c'), $prestamo['id']]);
    $pdo->prepare('UPDATE libros SET estado = ? WHERE id = ?')->execute(['disponible', $libro]);
    if ($multa > 0) {
        $pdo->prepare('INSERT INTO multas (socio_id, prestamo_id, importe, pagada) VALUES (?, ?, ?, 0)')
            ->execute([$socio, $prestamo['id'], $multa]);
    }
    $pdo->commit();
    biblioteca_avisar_reserva($libro);
    return ['ok' => true, 'multa' => $multa];
}

function biblioteca_calcular_multa(DateTimeImmutable $hasta, DateTimeImmutable $devuelto): float
{
    if ($devuelto <= $hasta) {
        return 0.0;
    }
    $dias = (int) $hasta->diff($devuelto)->format('%a');
    return round($dias * MULTA_POR_DIA, 2);
}

/**
 * Alarga un préstamo DIAS_RENOVACION días, como mucho MAX_RENOVACIONES veces y solo si nadie ha
 * reservado el libro.
 */
function biblioteca_renovar(int $socio, int $libro): array
{
    $prestamo = biblioteca_uno('SELECT id, hasta, renovaciones FROM prestamos WHERE socio_id = ? AND libro_id = ? AND devuelto IS NULL', [$socio, $libro]);
    if ($prestamo === null) {
        return biblioteca_error('sin_prestamo');
    }
    if ((int) $prestamo['renovaciones'] >= MAX_RENOVACIONES) {
        return biblioteca_error('sin_renovaciones');
    }
    $datos_libro = biblioteca_libro($libro);
    if ($datos_libro !== null && $datos_libro['reservado_por'] !== null) {
        return biblioteca_error('libro_reservado');
    }
    $hasta = (new DateTimeImmutable($prestamo['hasta']))->modify('+' . DIAS_RENOVACION . ' days');
    biblioteca_conectar()
        ->prepare('UPDATE prestamos SET hasta = ?, renovaciones = renovaciones + 1 WHERE id = ?')
        ->execute([$hasta->format('c'), $prestamo['id']]);
    return ['ok' => true, 'hasta' => $hasta->format('Y-m-d')];
}

/**
 * Si alguien había reservado el libro que acaba de volver, le avisa.
 */
function biblioteca_avisar_reserva(int $libro): void
{
    $datos_libro = biblioteca_libro($libro);
    if ($datos_libro === null || $datos_libro['reservado_por'] === null) {
        return;
    }
    $socio = biblioteca_socio((int) $datos_libro['reservado_por']);
    if ($socio !== null) {
        biblioteca_registrar('info', "Aviso de reserva para {$socio['nombre']}: {$datos_libro['titulo']}");
    }
}

# ---------------------------------------------------------------- catálogo

function biblioteca_buscar_libros(string $texto): array
{
    $texto = trim($texto);
    if ($texto === '') {
        $libros = biblioteca_todos('SELECT id, titulo, autor, estado FROM libros ORDER BY titulo LIMIT 50');
    } else {
        $patron = '%' . $texto . '%';
        $libros = biblioteca_todos('SELECT id, titulo, autor, estado FROM libros WHERE titulo LIKE ? OR autor LIKE ? ORDER BY titulo LIMIT 50', [$patron, $patron]);
    }
    return ['ok' => true, 'libros' => $libros];
}

function biblioteca_ficha(int $id): array
{
    $libro = biblioteca_libro($id);
    if ($libro === null) {
        return biblioteca_error('libro_desconocido');
    }
    $libro['disponible'] = $libro['estado'] === 'disponible' && $libro['reservado_por'] === null;
    unset($libro['reservado_por']);
    return ['ok' => true, 'libro' => $libro];
}

# ---------------------------------------------------------------- registro

function biblioteca_registrar(string $nivel, string $mensaje): void
{
    $linea = sprintf("[%s] %s %s\n", date('Y-m-d H:i:s'), strtoupper($nivel), $mensaje);
    file_put_contents(__DIR__ . '/biblioteca.log', $linea, FILE_APPEND | LOCK_EX);
}

# ---------------------------------------------------------------- rutas

/**
 * Un enrutador mínimo: cada ruta es un método, un patrón con {parámetros} y la función que la
 * atiende.
 */
class Rutas
{
    private array $rutas = [];

    public function agregar(string $metodo, string $patron, callable $accion): void
    {
        $expresion = '#^' . preg_replace('#\{(\w+)\}#', '(?P<$1>[^/]+)', $patron) . '$#';
        $this->rutas[] = ['metodo' => $metodo, 'expresion' => $expresion, 'accion' => $accion];
    }

    public function atender(string $metodo, string $ruta): void
    {
        foreach ($this->rutas as $r) {
            if ($r['metodo'] !== $metodo || !preg_match($r['expresion'], $ruta, $partes)) {
                continue;
            }
            $parametros = array_filter($partes, 'is_string', ARRAY_FILTER_USE_KEY);
            biblioteca_responder(($r['accion'])($parametros, biblioteca_entrada()));
            return;
        }
        biblioteca_responder(['ok' => false, 'error' => 'Esa dirección no existe.'], 404);
    }
}

/**
 * Todas las rutas de la API. Cada acción recibe los parámetros de la ruta y el cuerpo JSON.
 */
function biblioteca_registrar_rutas(Rutas $rutas): void
{
    $rutas->agregar('GET', '/api/libros', fn(array $p, array $e) => biblioteca_buscar_libros($_GET['q'] ?? ''));
    $rutas->agregar('GET', '/api/libros/{id}', fn(array $p, array $e) => biblioteca_ficha((int) $p['id']));
    $rutas->agregar('POST', '/api/prestamos', fn(array $p, array $e) => biblioteca_con_entrada($e, 'biblioteca_prestar'));
    $rutas->agregar('POST', '/api/devoluciones', fn(array $p, array $e) => biblioteca_con_entrada($e, 'biblioteca_devolver'));
    $rutas->agregar('POST', '/api/renovaciones', fn(array $p, array $e) => biblioteca_con_entrada($e, 'biblioteca_renovar'));
    $rutas->agregar('GET', '/api/socios/{id}/prestamos', fn(array $p, array $e) => [
        'ok' => true,
        'prestamos' => biblioteca_prestamos_activos((int) $p['id']),
    ]);
}

# ---------------------------------------------------------------- entrada y salida

function biblioteca_entrada(): array
{
    $cuerpo = file_get_contents('php://input') ?: '';
    $datos = json_decode($cuerpo, true);
    return is_array($datos) ? $datos : [];
}

/**
 * Las acciones de préstamo reciben socio y libro: si falta alguno o no es un número, error.
 */
function biblioteca_con_entrada(array $entrada, callable $accion): array
{
    $socio = filter_var($entrada['socio'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]);
    $libro = filter_var($entrada['libro'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]);
    if ($socio === false || $libro === false) {
        return biblioteca_error('entrada_invalida');
    }
    return $accion($socio, $libro);
}

function biblioteca_responder(array $respuesta, int $estado = 0): void
{
    if ($estado === 0) {
        $estado = ($respuesta['ok'] ?? false) ? 200 : 400;
    }
    http_response_code($estado);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    echo json_encode($respuesta, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
}

# ---------------------------------------------------------------- arranque

if (PHP_SAPI !== 'cli') {
    $rutas = new Rutas();
    biblioteca_registrar_rutas($rutas);
    $ruta = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
    try {
        $rutas->atender($_SERVER['REQUEST_METHOD'] ?? 'GET', $ruta);
    } catch (Throwable $e) {
        biblioteca_registrar('error', $e->getMessage());
        biblioteca_responder(biblioteca_error('error_interno'), 500);
    }
}
