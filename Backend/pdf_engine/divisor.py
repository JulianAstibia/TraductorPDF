from pathlib import Path

import pymupdf


def dividir_pdf(
    pdf_original: str | Path,
    pdf_salida: str | Path,
    pagina_inicio: int,
    pagina_fin: int,
) -> Path:
    """Guarda un rango inclusivo de páginas, numerado desde 1, en otro PDF."""
    if (
        not isinstance(pagina_inicio, int)
        or isinstance(pagina_inicio, bool)
        or not isinstance(pagina_fin, int)
        or isinstance(pagina_fin, bool)
    ):
        raise ValueError("Las páginas deben ser números enteros.")

    if pagina_inicio < 1:
        raise ValueError("La página inicial debe ser como mínimo 1.")

    if pagina_fin < pagina_inicio:
        raise ValueError(
            "La página final no puede ser anterior a la página inicial."
        )

    pdf_original = Path(pdf_original)
    pdf_salida = Path(pdf_salida)

    if pdf_original.resolve() == pdf_salida.resolve():
        raise ValueError("El archivo de salida no puede ser el original.")

    with pymupdf.open(pdf_original) as documento:
        if pagina_fin > len(documento):
            raise ValueError(
                f"El PDF tiene {len(documento)} páginas; "
                f"se solicitó hasta la página {pagina_fin}."
            )

        with pymupdf.open() as resultado:
            resultado.insert_pdf(
                documento,
                from_page=pagina_inicio - 1,
                to_page=pagina_fin - 1,
            )

            metadatos_permitidos = {
                "title",
                "author",
                "subject",
                "keywords",
                "creator",
                "producer",
                "creationDate",
                "modDate",
                "trapping",
            }
            resultado.set_metadata({
                clave: valor
                for clave, valor in documento.metadata.items()
                if clave in metadatos_permitidos and isinstance(valor, str)
            })

            pdf_salida.parent.mkdir(parents=True, exist_ok=True)
            resultado.save(
                pdf_salida,
                garbage=4,
                deflate=True,
            )

    return pdf_salida
