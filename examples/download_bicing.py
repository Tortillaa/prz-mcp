"""Descarga el CSV real de uso de Bicing (enero de 2019) de Open Data BCN a examples/data/.

Uso: python examples/download_bicing.py
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "data"
FILENAME = "bicing_uso_2019_01.csv"
URL = (
    "https://opendata-ajuntament.barcelona.cat/data/dataset/4a469cf6-dbab-4aa1-b492-aa0af9af93c9"
    "/resource/453abff9-fb75-4f31-a699-23509bf0eca2/download"
)
SHA256 = "0c016379cce0542166a5aead49c67439b75eec3ff8e9f3894f776470f1bad353"
ATTRIBUTION = (
    "Datos: «Uso del servicio Bicing», Ajuntament de Barcelona, Open Data BCN, licencia CC BY 4.0 "
    "(https://opendata-ajuntament.barcelona.cat/data/es/dataset/us-del-servei-bicing)"
)


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def main(out_dir: Path = OUT_DIR) -> None:
    target = out_dir / FILENAME
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == SHA256:
        print(f"Ya descargado: {target}")
    else:
        data = fetch(URL)
        digest = hashlib.sha256(data).hexdigest()
        if digest != SHA256:
            sys.exit(f"SHA-256 inesperado ({digest}); no se escribe nada.")
        out_dir.mkdir(exist_ok=True)
        target.write_bytes(data)
        print(f"CSV escrito en {target}")
    print(ATTRIBUTION)


if __name__ == "__main__":
    main()
