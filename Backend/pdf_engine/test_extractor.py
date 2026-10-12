
from pathlib import Path

from extractor import extraer_bloques


PDF_PATH = Path("test_files/Prueba.pdf")


def main():
    if not PDF_PATH.exists():
        raise FileNotFoundError(
            f"No se encontró el PDF: {PDF_PATH.resolve()}"
        )

    bloques = extraer_bloques(str(PDF_PATH))

    print(f"Bloques de texto encontrados: {len(bloques)}")

    for bloque in bloques:
        print("\n" + "=" * 70)
        print(f"Página: {bloque['pagina'] + 1}")
        print(f"Posición: {bloque['bbox']}")
        print(f"Texto:\n{bloque['texto']}")

        for span in bloque["spans"]:
            print(
                f"  Fuente: {span['fuente']} | "
                f"Tamaño: {span['tamaño']} | "
                f"Color: {span['color']}"
            )


if __name__ == "__main__":
    main()
