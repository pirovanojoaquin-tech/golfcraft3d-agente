#!/usr/bin/env bash
# apt.sh <paquete>...  instala con tope de tiempo y 4 intentos (el 22/12/2026 una descarga colgada trabó 10 minutos la cola de ML)
O="-o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o Acquire::Retries=3 -o DPkg::Lock::Timeout=60"
for i in 1 2 3 4; do
  sudo timeout -k 10 90 apt-get $O update -qq &&
    sudo DEBIAN_FRONTEND=noninteractive timeout -k 10 300 apt-get $O install -y -qq --no-install-recommends "$@" && exit 0
  echo "apt: intento $i sin éxito" >&2; sudo dpkg --configure -a || true; sleep 5
done
exit 1
