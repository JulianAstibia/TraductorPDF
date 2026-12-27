import tempfile
import sys
from types import ModuleType
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from run import main


class CliTests(unittest.TestCase):
    def test_dividir_usa_ruta_predeterminada(self):
        with tempfile.TemporaryDirectory() as directorio:
            entrada = Path(directorio) / "documento.pdf"
            entrada.touch()

            with patch("pdf_engine.divisor.dividir_pdf") as dividir_pdf:
                resultado = main([
                    "dividir",
                    str(entrada),
                    "--desde",
                    "2",
                    "--hasta",
                    "4",
                ])

            self.assertEqual(resultado, 0)
            dividir_pdf.assert_called_once_with(
                entrada,
                Path(__file__).resolve().parents[2]
                / "salida"
                / "documento_paginas_2-4.pdf",
                2,
                4,
            )

    def test_traducir_usa_ruta_predeterminada(self):
        with tempfile.TemporaryDirectory() as directorio:
            entrada = Path(directorio) / "documento.pdf"
            entrada.touch()

            procesador = Mock()
            modulo_procesador = ModuleType("pdf_engine.procesador")
            modulo_procesador.ProcesadorPDF = Mock(return_value=procesador)

            with patch.dict(
                sys.modules,
                {"pdf_engine.procesador": modulo_procesador},
            ):
                resultado = main(["traducir", str(entrada)])

            self.assertEqual(resultado, 0)
            procesador.procesar.assert_called_once_with(
                entrada,
                Path(__file__).resolve().parents[2]
                / "salida"
                / "documento_traducido.pdf",
            )

    def test_busca_por_nombre_en_la_carpeta_entrada(self):
        with tempfile.TemporaryDirectory() as directorio:
            carpeta_entrada = Path(directorio)
            entrada = carpeta_entrada / "manual.pdf"
            entrada.touch()

            with (
                patch("run.CARPETA_ENTRADA", carpeta_entrada),
                patch("pdf_engine.divisor.dividir_pdf") as dividir_pdf,
            ):
                resultado = main([
                    "dividir",
                    entrada.name,
                    "--desde",
                    "1",
                    "--hasta",
                    "2",
                ])

            self.assertEqual(resultado, 0)
            self.assertEqual(
                dividir_pdf.call_args.args[0],
                entrada,
            )

    def test_unir_usa_carpetas_y_salida_predeterminadas(self):
        with (
            patch("run.CARPETA_UNIR", Path("unir")),
            patch("run.CARPETA_SALIDA", Path("salida")),
            patch("pdf_engine.unir.unir_pdfs") as unir_pdfs,
        ):
            resultado = main(["unir"])

        self.assertEqual(resultado, 0)
        unir_pdfs.assert_called_once_with(
            Path("unir"),
            Path("salida") / "unido.pdf",
        )


if __name__ == "__main__":
    unittest.main()
