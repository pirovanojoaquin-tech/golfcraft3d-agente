// GolfCraft3D — Entrenador de línea de putt con 3 niveles (diseño propio, 23/12/2026)
// La bola sale del asiento y tiene que pasar entre dos topes. Hay tres pares de agujeros: cada nivel está
// más lejos y es más angosto. En los agujeros van tees clavados en el green, o los topes impresos si se
// practica en una alfombra. Se imprime acostada, sin soportes. Medidas en mm.
$fn = 96;
bola    = 42.67;
alto    = 2.6;
bisel   = 1.4;            // bordes en rampa: el putter pasa por arriba y la bola baja suave
atras   = 92;             // ancho del lado de la bola
adelante = 78;            // ancho de la punta
bola_y  = 27;             // centro de la bola desde el borde de atrás
largo   = 226;
hueco   = 0.9;            // profundidad del asiento: la bola no se mueve sola
tee     = 5.3;            // diámetro del tee (y del tope impreso) a la altura de la bola
agujero = 6.4;
// nivel: [distancia desde la bola, paso libre entre los topes]
niveles = [[120, 60], [145, 54.5], [170, 49.5]];
tinta   = 0.6;            // profundidad del segundo color, al ras de la cara de arriba

module contorno(d = 0) offset(delta = -d) hull() {
    for (s = [-1, 1]) {
        translate([s * (atras / 2 - 16), 16]) circle(16);
        translate([s * (adelante / 2 - 26), largo - 26]) circle(26);
    }
}
module agujeros(d = agujero) for (n = niveles, s = [-1, 1])
    translate([s * (n[1] + tee) / 2, bola_y + n[0]]) circle(d = d);

module grafica() {
    // aro del asiento
    translate([0, bola_y]) difference() { circle(d = 36); circle(d = 32.4); }
    // línea de apunte con flecha
    translate([-0.9, bola_y + 24]) square([1.8, 144]);
    translate([0, bola_y + 168]) polygon([[-5, 0], [5, 0], [0, 10]]);
    // aro de cada agujero y número de nivel
    difference() { agujeros(agujero + 3.4); agujeros(agujero + 0.6); }
    for (i = [0 : 2]) translate([-14, bola_y + niveles[i][0]])
        text(str(i + 1), size = 9, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
    translate([14, bola_y + 72]) rotate(90)
        text("GOLFCRAFT3D", size = 6.4, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
}
module asiento() translate([0, bola_y, alto - hueco + bola / 2]) sphere(d = bola, $fn = 160);

module placa() difference() {
    union() {
        linear_extrude(alto - bisel) contorno();
        translate([0, 0, alto - bisel]) hull() {
            linear_extrude(0.01) contorno();
            translate([0, 0, bisel - 0.01]) linear_extrude(0.01) contorno(bisel);
        }
    }
    asiento();
    translate([0, 0, -1]) linear_extrude(alto + 2) agujeros();
}
module tope() {           // se apoya en la placa y entra en el agujero: si la bola lo toca, se cae
    translate([0, 0, 2.3]) cylinder(d1 = 14, d2 = 12.4, h = 1.6);
    translate([0, 0, 3.8]) cylinder(d1 = 8, d2 = tee, h = 3);
    translate([0, 0, 3.8]) cylinder(d = tee, h = 32);
    translate([0, 0, 35.8]) sphere(d = 7.5);
    cylinder(d1 = 5.4, d2 = 6.1, h = 2.4);
}
