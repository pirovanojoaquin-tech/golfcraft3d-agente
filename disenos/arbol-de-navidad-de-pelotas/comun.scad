// GolfCraft3D — Árbol de Navidad de pelotas: medidas compartidas (cuerpo + acentos).
// Escalones 4-3-2-1 (10 pelotas) delante de un panel con forma de pino y estrella arriba.
// Se imprime parado tal cual, sin soportes: cada fila es una caja abierta abajo (paredes desde la cama)
// y la tapa es un puente de 44 mm entre la pared de adelante y la de atrás.
bola = 42.67;          // pelota de golf
paso = 48;             // separación entre pelotas
D = 44;                // profundidad de cada escalón
H = 26;                // alto entre escalones
z0 = 16;               // alto de la primera fila
pared = 2.4;
agujero = 32;          // asiento de la pelota
filas = 4;
function n(k) = filas - k;                // pelotas de la fila k
function ancho(k) = n(k) * paso + 10;
function z_fila(k) = z0 + k * H;
yp = filas * D;        // cara delantera del panel
ep = 4;                // espesor del panel
alto_arbol = 255;
// pino de 3 pisos (x, z), centrado en x
pino = [[-118, 0], [118, 0], [118, 12], [62, 70], [96, 70], [48, 140], [76, 140], [24, 205], [0, alto_arbol],
        [-24, 205], [-76, 140], [-48, 140], [-96, 70], [-62, 70], [-118, 12]];
module panel() {
    translate([0, yp + ep, 0]) rotate([90, 0, 0]) linear_extrude(ep)
        offset(r = 3) offset(delta = -3) polygon(pino);
}
module fila(k) {
    w = ancho(k);
    difference() {
        translate([-w / 2, k * D, 0]) cube([w, D + (k == filas - 1 ? 0.01 : pared), z_fila(k)]);
        translate([-w / 2 + pared, k * D + pared, -1]) cube([w - 2 * pared, D - pared, z_fila(k) - pared + 1]);
        for (i = [0:n(k) - 1]) translate([(i - (n(k) - 1) / 2) * paso, k * D + D / 2, z_fila(k) - pared - 1])
            cylinder(d = agujero, h = pared + 2, $fn = 64);
    }
}
function centro_bola(k, i) = [(i - (n(k) - 1) / 2) * paso, k * D + D / 2,
                              z_fila(k) + sqrt(pow(bola / 2, 2) - pow(agujero / 2, 2))];
// estrella de 5 puntas (perfil)
module estrella2d(r = 26) {
    polygon([for (i = [0:9]) let(a = 90 + i * 36, rr = i % 2 ? r * 0.45 : r) [rr * cos(a), rr * sin(a)]]);
}
