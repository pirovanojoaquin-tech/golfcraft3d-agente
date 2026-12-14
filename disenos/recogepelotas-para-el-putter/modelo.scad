// GolfCraft3D — Recogepelotas para el putter (diseño propio)
// Se encastra en la punta del grip del putter. Apoyás la copa sobre la bola, apretás y la levantás
// sin agacharte: los 6 dedos de la copa se abren y la bola queda trabada.
// Se imprime tal cual: manga abajo (abierta contra la cama), copa arriba. Sin soportes.

bola      = 42.67;  // diámetro de la bola
holgura   = 0.7;    // la esfera interna es un poco más grande que la bola
traba     = 5.5;    // cuánto sube el borde por encima del centro de la bola (más = traba más fuerte)
pared_c   = 2.2;    // pared de la copa
dedos     = 6;      // ranuras de la copa
ranura    = 1.8;

grip_boca = 28;     // diámetro interno en la boca de la manga (punta del grip)
grip_fondo= 24.5;   // diámetro interno en el fondo (cónica: entra apretada en grips de 25-28 mm)
manga_h   = 32;
pared_m   = 2.2;
cortes    = 4;      // ranuras de la manga, para que abrace el grip
texto     = "GOLFCRAFT3D";

$fn = 96;
Ri = (bola + holgura) / 2;
copa_ext = Ri + pared_c;
z_fondo  = manga_h + 3;                 // piso entre manga y copa
z_centro = z_fondo + 2 + Ri;            // centro de la bola
z_borde  = z_centro + traba;

module manga() {
    difference() {
        cylinder(d1 = grip_boca + 2 * pared_m, d2 = grip_fondo + 2 * pared_m + 2, h = z_fondo);
        translate([0, 0, -0.01]) cylinder(d1 = grip_boca, d2 = grip_fondo, h = manga_h);
        for (i = [0:cortes - 1]) rotate(i * 360 / cortes + 45)
            translate([0, -ranura / 2, -0.01]) cube([grip_boca, ranura, manga_h * 0.7]);
    }
}

module copa() {
    difference() {
        union() {
            // cuello cónico: sin voladizos entre la manga y la copa
            translate([0, 0, z_fondo - 0.01]) cylinder(d1 = grip_fondo + 2 * pared_m + 2, d2 = copa_ext * 2, h = z_centro - Ri * 0.55 - z_fondo);
            translate([0, 0, z_centro - Ri * 0.55]) cylinder(r = copa_ext, h = z_borde - (z_centro - Ri * 0.55));
        }
        translate([0, 0, z_centro]) sphere(r = Ri);
        translate([0, 0, z_borde - 0.01]) cylinder(r = copa_ext + 1, h = 30);
        // ranuras: dedos que se abren
        for (i = [0:dedos - 1]) rotate(i * 360 / dedos)
            translate([0, -ranura / 2, z_centro - 9]) cube([copa_ext + 1, ranura, 40]);
    }
}

module letras() {
    // texto grabado a lo largo de la manga, entre dos ranuras
    translate([grip_boca / 2 + pared_m - 0.9, 0, manga_h / 2 + 1]) rotate([90, 0, 90]) rotate(90)
        linear_extrude(3) text(texto, size = 3.6, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
}

difference() { union() { manga(); copa(); } letras(); }
