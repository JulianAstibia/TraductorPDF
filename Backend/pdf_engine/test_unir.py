import tempfile
import unittest
from pathlib import Path

import pymupdf

from pdf_engine.unir import unir_pdfs


class UnirPdfsTests(unittest.TestCase):
    def test_une_archivos_en_orden_natural_por_nombre(self):
        with tempfile.TemporaryDirectory() as directorio:
            carpeta_entrada = Path(directorio) / "unir"
            carpeta_entrada.mkdir()
            pdf_salida = Path(directorio) / "salida" / "unido.pdf"

            for nombre, texto in [
                ("parte10.pdf", "PARTE 10"),
                ("parte2.pdf", "PARTE 2"),
                ("parte1.pdf", "PARTE 1"),
            ]:
                documento = pymupdf.open()
                pagina = documento.new_page()
                pagina.insert_text((72, 72), texto)
                documento.save(carpeta_entrada / nombre)
                documento.close()

            resultado = unir_pdfs(carpeta_entrada, pdf_salida)

            self.assertEqual(resultado, pdf_salida)
            with pymupdf.open(pdf_salida) as documento_unido:
                self.assertEqual(
                    [
                        pagina.get_text().strip()
                        for pagina in documento_unido
                    ],
                    ["PARTE 1", "PARTE 2", "PARTE 10"],
                )

    def test_falla_si_no_hay_pdf_en_la_carpeta(self):
        with tempfile.TemporaryDirectory() as directorio:
            carpeta_entrada = Path(directorio) / "unir"
            carpeta_entrada.mkdir()
            (carpeta_entrada / "nota.txt").touch()

            with self.assertRaisesRegex(ValueError, "No se encontraron"):
                unir_pdfs(carpeta_entrada, Path(directorio) / "unido.pdf")


if __name__ == "__main__":
    unittest.main()
