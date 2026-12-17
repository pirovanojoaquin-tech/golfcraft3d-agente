// Cuerpo (color a elección): escalones + panel de pino
include <comun.scad>
union() {
    for (k = [0:filas - 1]) fila(k);
    panel();
}
