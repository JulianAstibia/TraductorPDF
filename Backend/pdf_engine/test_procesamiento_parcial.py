import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pymupdf

from pdf_engine.procesador import ProcesadorPDF
from pdf_engine.reconstructor import ReconstructorPDF


class ProcesadorParcialTests(unittest.TestCase):
    def test_detiene_traduccion_y_reconstruye_solo_el_prefijo_exitoso(self):
        bloques = [
            {"texto": "uno"},
            {"texto": "falla"},
            {"texto": "tres"},
        ]

        class TraductorDePrueba:
            def __init__(self):
                self.textos = []

            def traducir(self, texto):
                self.textos.append(texto)
                if texto == "falla":
                    raise RuntimeError("error simulado")
                return f"traducido: {texto}"

        procesador = ProcesadorPDF.__new__(ProcesadorPDF)
        procesador.traductor = TraductorDePrueba()
        procesador.reconstructor = Mock()
        procesador.reconstructor.reconstruir.return_value = False

        with patch(
            "pdf_engine.procesador.extraer_bloques",
            return_value=bloques,
        ), contextlib.redirect_stdout(io.StringIO()):
            procesador.procesar("entrada.pdf", "salida.pdf")

        self.assertEqual(procesador.traductor.textos, ["uno", "falla"])
        procesador.reconstructor.reconstruir.assert_called_once()
        argumentos = procesador.reconstructor.reconstruir.call_args.kwargs
        self.assertEqual(argumentos["bloques"], bloques[:1])
        self.assertEqual(argumentos["traducciones"], ["traducido: uno"])


class ReconstructorParcialTests(unittest.TestCase):
    def test_reduce_la_fuente_hasta_tres_decimas_de_punto(self):
        documento = pymupdf.open()
        pagina = documento.new_page(width=100, height=100)
        trabajo = {
            "bloque": {
                "bbox": (10, 10, 12, 12),
                "spans": [{"tamaño": 2}],
                "alineacion": "izquierda",
            },
            "traduccion": "W" * 60,
        }

        resultado = ReconstructorPDF._insertar_traduccion(
            pagina,
            trabajo,
            {"izquierda": pymupdf.TEXT_ALIGN_LEFT},
            tamaño_minimo=0.3,
        )
        tamaños = [
            span["size"]
            for bloque in pagina.get_text("dict")["blocks"]
            if "lines" in bloque
            for linea in bloque["lines"]
            for span in linea["spans"]
        ]
        documento.close()

        self.assertGreaterEqual(resultado, 0)
        self.assertTrue(tamaños)
        self.assertAlmostEqual(min(tamaños), 0.3, places=2)

    def test_conserva_imagenes_y_fondo_al_reemplazar_texto(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            pdf_salida = Path(directorio) / "salida.pdf"

            documento = pymupdf.open()
            for _ in range(5):
                documento.new_page(width=400, height=300)
            paginas = [documento[numero] for numero in range(5)]
            pixmap = pymupdf.Pixmap(
                pymupdf.csRGB,
                pymupdf.IRect(0, 0, 40, 30),
            )
            for x in range(pixmap.width):
                for y in range(pixmap.height):
                    pixmap.set_pixel(x, y, (255, 0, 0))
            paginas[0].insert_image(
                pymupdf.Rect(15, 20, 160, 50),
                pixmap=pixmap,
                keep_proportion=False,
            )
            paginas[0].insert_text(
                (20, 40),
                "TEXTO_PRIMERO",
                fontsize=12,
            )
            paginas[1].draw_rect(
                pymupdf.Rect(0, 0, 400, 300),
                color=None,
                fill=(0, 0, 1),
                overlay=False,
            )
            paginas[1].insert_text(
                (20, 40),
                "TEXTO_SEGUNDO",
                fontsize=12,
            )
            paginas[2].insert_text((20, 40), "A", fontsize=12)
            paginas[3].insert_text(
                (20, 40),
                "TEXTO_FALLIDO",
                fontsize=12,
            )
            paginas[3].insert_text(
                (20, 80),
                "TEXTO_DESPUES",
                fontsize=12,
            )
            paginas[4].insert_text(
                (20, 40),
                "TEXTO_POSTERIOR",
                fontsize=12,
            )

            cajas = [
                tuple(pagina.search_for(texto)[0])
                for pagina, texto in (
                    (paginas[0], "TEXTO_PRIMERO"),
                    (paginas[1], "TEXTO_SEGUNDO"),
                    (paginas[3], "TEXTO_FALLIDO"),
                    (paginas[3], "TEXTO_DESPUES"),
                    (paginas[4], "TEXTO_POSTERIOR"),
                )
            ]
            documento.save(pdf_original)
            documento.close()

            bloques = [
                self._bloque("TEXTO_PRIMERO", cajas[0], pagina=0),
                self._bloque("TEXTO_SEGUNDO", cajas[1], pagina=1),
                self._bloque(
                    "A",
                    (20, 25, 70, 45),
                    pagina=2,
                ),
                self._bloque("TEXTO_FALLIDO", cajas[2], pagina=3),
                self._bloque("TEXTO_DESPUES", cajas[3], pagina=3),
                self._bloque("TEXTO_POSTERIOR", cajas[4], pagina=4),
            ]

            insertar_original = ReconstructorPDF._insertar_traduccion

            def insertar_con_bloque_que_no_cabe(
                pagina,
                trabajo,
                alineaciones,
                tamaño_minimo,
            ):
                if trabajo["traduccion"].startswith("X"):
                    return -1
                return insertar_original(
                    pagina,
                    trabajo,
                    alineaciones,
                    tamaño_minimo,
                )

            salida_consola = io.StringIO()
            with (
                contextlib.redirect_stdout(salida_consola),
                patch.object(
                    ReconstructorPDF,
                    "_insertar_traduccion",
                    new=staticmethod(insertar_con_bloque_que_no_cabe),
                ),
            ):
                reconstruccion_parcial = ReconstructorPDF().reconstruir(
                    pdf_original,
                    pdf_salida,
                    bloques,
                    [
                        "BIEN",
                        "SEGUNDO",
                        "UNA TRADUCCION QUE DEBE REDUCIRSE",
                        "X" * 10000,
                        "CONTINUAR",
                        "ULTIMO",
                    ],
                )

            self.assertFalse(reconstruccion_parcial)
            self.assertIn(
                "se conservó el texto original",
                salida_consola.getvalue(),
            )

            with pymupdf.open(pdf_salida) as resultado:
                self.assertEqual(len(resultado), 5)
                textos_finales = [
                    " ".join(pagina.get_text().split())
                    for pagina in resultado
                ]
                tamaños_pagina_tres = [
                    span["size"]
                    for bloque in resultado[2].get_text("dict")["blocks"]
                    if "lines" in bloque
                    for linea in bloque["lines"]
                    for span in linea["spans"]
                ]
                imagenes_primera_pagina = resultado[0].get_images()
                pixmap_primera_pagina = resultado[0].get_pixmap()
                pixel_imagen_bajo_texto = pixmap_primera_pagina.pixel(80, 30)
                pixel_imagen_preservada = pixmap_primera_pagina.pixel(
                    150,
                    30,
                )
                pixel_fondo_vectorial = resultado[1].get_pixmap().pixel(
                    300,
                    200,
                )

            self.assertIn("BIEN", textos_finales[0])
            self.assertNotIn("TEXTO_PRIMERO", textos_finales[0])
            self.assertIn("SEGUNDO", textos_finales[1])
            self.assertIn(
                "UNA TRADUCCION QUE DEBE REDUCIRSE",
                textos_finales[2],
            )
            self.assertLess(max(tamaños_pagina_tres), 7)
            self.assertIn("TEXTO_FALLIDO", textos_finales[3])
            self.assertIn("CONTINUAR", textos_finales[3])
            self.assertNotIn("TEXTO_DESPUES", textos_finales[3])
            self.assertIn("ULTIMO", textos_finales[4])
            self.assertNotIn("TEXTO_POSTERIOR", textos_finales[4])
            self.assertTrue(imagenes_primera_pagina)
            self.assertGreater(pixel_imagen_bajo_texto[0], 200)
            self.assertLess(pixel_imagen_bajo_texto[1], 30)
            self.assertLess(pixel_imagen_bajo_texto[2], 30)
            self.assertGreater(pixel_imagen_preservada[0], 200)
            self.assertLess(pixel_imagen_preservada[1], 30)
            self.assertLess(pixel_imagen_preservada[2], 30)
            self.assertLess(pixel_fondo_vectorial[0], 30)
            self.assertLess(pixel_fondo_vectorial[1], 30)
            self.assertGreater(pixel_fondo_vectorial[2], 240)

    @staticmethod
    def _bloque(texto, bbox, pagina):
        return {
            "pagina": pagina,
            "texto": texto,
            "bbox": bbox,
            "spans": [{"tamaño": 12}],
            "alineacion": "izquierda",
        }


if __name__ == "__main__":
    unittest.main()
