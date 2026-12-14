// GolfCraft3D — Soporte de pared para 3 palos (diseño propio)
// Se atornilla a la pared; cada palo cuelga por la cabeza: el cuello del palo entra en la horquilla
// y la cabeza queda apoyada arriba. Ideal para los putters, el driver o los palos favoritos.
// Se imprime acostado (la cara de pared contra la cama), con las horquillas hacia arriba. Sin soportes.

largo    = 170;   // ancho de la placa (eje X)
alto     = 46;    // alto de la placa en la pared (eje Y)
placa    = 5;     // espesor de la placa
n_palos  = 3;
salida   = 52;    // cuánto sale cada horquilla de la pared (eje Z al imprimir)
ranura   = 16;    // abertura para el cuello del palo (eje ~ 9-15 mm)
diente   = 6;     // ancho de cada diente
grosor   = 14;    // alto de la horquilla en la pared
traba    = 4;     // topecito en la punta para que el palo no se salga
tornillo = 4.5;   // agujero para tornillo de 4 mm, avellanado
texto    = "GOLFCRAFT3D";

$fn = 48;
paso = largo / n_palos;

module horquilla(x) {
    ancho = ranura + 2 * diente;
    translate([x - ancho / 2, alto / 2 - grosor / 2, 0])
        difference() {
            union() {
                // brazo con refuerzo triangular contra la placa
                cube([ancho, grosor, salida]);
                hull() {
                    translate([0, 0, 0]) cube([ancho, grosor + 12, placa]);
                    translate([0, 0, 0]) cube([ancho, grosor, placa + 14]);
                }
                // topes en la punta (hacia arriba en la pared = +Y)
                translate([0, grosor, salida - 6]) cube([diente, traba, 6]);
                translate([ancho - diente, grosor, salida - 6]) cube([diente, traba, 6]);
            }
            // ranura abierta hacia adelante (punta)
            translate([diente, -1, placa + 10]) cube([ranura, grosor + traba + 14, salida]);
            translate([diente + ranura / 2, -1, placa + 10]) rotate([-90, 0, 0]) cylinder(d = ranura, h = grosor + 14);
        }
}

difference() {
    union() {
        // placa con esquinas redondeadas
        hull() for (x = [6, largo - 6], y = [6, alto - 6]) translate([x, y, 0]) cylinder(r = 6, h = placa);
        for (i = [0:n_palos - 1]) horquilla(paso / 2 + i * paso);
    }
    // agujeros avellanados (entre horquillas)
    for (i = [1:n_palos - 1]) translate([i * paso, alto / 2, -0.01]) {
        cylinder(d = tornillo, h = placa + 1);
        translate([0, 0, placa - 2.6]) cylinder(d1 = tornillo, d2 = tornillo + 5.4, h = 2.62);
    }
    // texto grabado abajo, en el frente de la placa
    translate([largo / 2, 7.5, placa - 0.8]) linear_extrude(1)
        text(texto, size = 5, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
}
