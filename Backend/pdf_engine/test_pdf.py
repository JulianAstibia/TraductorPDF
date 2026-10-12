import pymupdf

PDF_PATH = "test_files/Certificado.pdf"

def analizar_pdf(pdf_path):
    documento= pymupdf.open(pdf_path)

    print(f"Cantidad de páginas: {len(documento)}")
    print("=" * 70)

    for numero_pagina, pagina in enumerate(documento):

        print(f"\nPÁGINA {numero_pagina + 1}")
        print("-" * 70)

        bloques = pagina.get_text("dict")["blocks"]

        for bloque in bloques:

            # Los bloques que tienen "lines" contienen texto.
            if "lines" not in bloque:
                continue

            for linea in bloque["lines"]:

                for span in linea["spans"]:

                    print({
                        "texto": span["text"],
                        "posicion": span["bbox"],
                        "fuente": span["font"],
                        "tamaño": span["size"],
                        "color": span["color"],
                    })

    documento.close()

analizar_pdf(PDF_PATH)