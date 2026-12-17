// GolfCraft3D — Dispensador de pelotas para practicar putt (edición bastón de caramelo).
// Cargás 5 pelotas atrás; ruedan por dos rieles hasta el bolsillo de adelante, que está abierto hacia
// un costado: sacás la pelota con la punta del putter, pateás y la siguiente ya está lista.
// Todo son paredes verticales desde la cama (los rieles tienen el borde de arriba inclinado): sin soportes.
bola = 42.67;
L = 232;              // largo total
W = 60;               // ancho exterior
e = 2.4;              // paredes
sep = 26;             // separación entre rieles (la pelota apoya en los dos)
z_atras = 34;         // alto de los rieles atrás
z_adelante = 10;      // alto de los rieles en el bolsillo
bolsillo = 52;        // largo del bolsillo plano de adelante
function z_riel(x) = x < bolsillo ? z_adelante : z_adelante + (z_atras - z_adelante) * (x - bolsillo) / (L - e - bolsillo);
function alto_pared(x) = z_riel(x) + 22;   // paredes de afuera (guía), siguen la pendiente
function z_bola(x) = z_riel(x) + sqrt(pow(bola / 2, 2) - pow(sep / 2, 2));
module riel(y) {
    // pared con el borde de arriba inclinado
    translate([0, y - e / 2, 0]) rotate([90, 0, 0]) mirror([0, 0, 1])
        linear_extrude(e) polygon(concat([[0, 0], [L, 0]], [for (x = [L:-4:0]) [x, z_riel(x)]]));
}
module perfil_pared(desde = 0) { polygon(concat([[desde, 0], [L, 0]], [for (x = [L:-4:desde]) [x, alto_pared(x)]], [[desde, alto_pared(desde)]])); }
module pared_lado(y, desde = 0) {
    translate([0, y + e, 0]) rotate([90, 0, 0]) linear_extrude(e) perfil_pared(desde);
}
