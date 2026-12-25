import tempfile
import unittest
from pathlib import Path

import pymupdf

from pdf_engine.divisor import dividir_pdf


class DividirPdfTests(unittest.TestCase):
    def test_extrae_rango_inclusivo_y_conserva_imagenes(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            pdf_salida = Path(directorio) / "partes" / "paginas.pdf"

            documento = pymupdf.open()
            for _ in range(4):
                documento.new_page(width=200, height=200)

            for numero in range(4):
                pagina = documento[numero]
                pagina.insert_text(
                    (20, 30),
                    f"PAGINA {numero + 1}",
                )

            pixmap = pymupdf.Pixmap(
                pymupdf.csRGB,
                pymupdf.IRect(0, 0, 4, 4),
            )
            pixmap.clear_with(255)
            documento[1].insert_image(
                pymupdf.Rect(100, 100, 120, 120),
                pixmap=pixmap,
            )
            documento.set_metadata({"title": "PDF de prueba"})
            documento.save(pdf_original)
            documento.close()

            resultado = dividir_pdf(pdf_original, pdf_salida, 2, 3)

            self.assertEqual(resultado, pdf_salida)
            with pymupdf.open(pdf_salida) as pdf_dividido:
                self.assertEqual(len(pdf_dividido), 2)
                self.assertEqual(
                    pdf_dividido[0].get_text().strip(),
                    "PAGINA 2",
                )
                self.assertEqual(
                    pdf_dividido[1].get_text().strip(),
                    "PAGINA 3",
                )
                self.assertTrue(pdf_dividido[0].get_images())
                self.assertEqual(pdf_dividido.metadata["title"], "PDF de prueba")

    def test_rechaza_rangos_invalidos_o_fuera_del_pdf(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            documento = pymupdf.open()
            documento.new_page()
            documento.save(pdf_original)
            documento.close()

            rangos_invalidos = [
                (0, 1),
                (2, 1),
                (1, 2),
            ]

            for inicio, fin in rangos_invalidos:
                with self.subTest(inicio=inicio, fin=fin):
                    with self.assertRaises(ValueError):
                        dividir_pdf(
                            pdf_original,
                            Path(directorio) / "salida.pdf",
                            inicio,
                            fin,
                        )

    def test_no_permite_sobrescribir_el_original(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            documento = pymupdf.open()
            documento.new_page()
            documento.save(pdf_original)
            documento.close()

            with self.assertRaises(ValueError):
                dividir_pdf(pdf_original, pdf_original, 1, 1)


if __name__ == "__main__":
    unittest.main()
