// pelota de golf con hoyuelos (solo para las fotos)
module pelota_golf(d = 42.67) {
    n = 300; ga = 137.508;
    difference() {
        sphere(d = d, $fn = 64);
        for (i = [0:n - 1]) let(z = 1 - 2 * (i + 0.5) / n, r = sqrt(1 - z * z), a = i * ga)
            translate(d / 2 * 1.035 * [r * cos(a), r * sin(a), z]) sphere(d = 4.2, $fn = 10);
    }
}
