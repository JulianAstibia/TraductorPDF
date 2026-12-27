import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np
import pymupdf

from pdf_engine.extractor import extraer_bloques
from pdf_engine.reconstructor import ReconstructorPDF


class OCRTests(unittest.TestCase):
    def test_ocr_agrega_texto_de_imagen_sin_duplicar_texto_nativo(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            documento = pymupdf.open()
            pagina = documento.new_page(width=400, height=300)
            imagen = np.full((600, 800, 3), 255, dtype=np.uint8)
            codificado, datos_png = cv2.imencode(".png", imagen)
            self.assertTrue(codificado)
            pagina.insert_image(
                pagina.rect,
                stream=datos_png.tobytes(),
            )
            pagina.insert_text((20, 40), "NATIVE", fontsize=12)
            caja_nativa = pagina.search_for("NATIVE")[0]
            documento.save(pdf_original)
            documento.close()

            caja_ocr_nativa = [
                [caja_nativa.x0 * 2, caja_nativa.y0 * 2],
                [caja_nativa.x1 * 2, caja_nativa.y0 * 2],
                [caja_nativa.x1 * 2, caja_nativa.y1 * 2],
                [caja_nativa.x0 * 2, caja_nativa.y1 * 2],
            ]
            lector = lambda imagen: SimpleNamespace(
                boxes=np.array([
                    caja_ocr_nativa,
                    [[400, 300], [600, 300], [600, 340], [400, 340]],
                ]),
                txts=("NATIVE", "SCANNED"),
                scores=(0.99, 0.99),
            )

            with patch(
                "pdf_engine.extractor._crear_lector_ocr",
                return_value=lector,
            ):
                bloques = extraer_bloques(str(pdf_original))

            nativos = [
                bloque for bloque in bloques if not bloque.get("texto_en_imagen")
            ]
            ocr = [
                bloque for bloque in bloques if bloque.get("texto_en_imagen")
            ]
            self.assertEqual([bloque["texto"] for bloque in nativos], ["NATIVE"])
            self.assertEqual([bloque["texto"] for bloque in ocr], ["SCANNED"])
            self.assertEqual(ocr[0]["bbox"], (200.0, 150.0, 300.0, 170.0))
            self.assertEqual(len(nativos[0]["regiones_imagen"]), 1)
            for valor, esperado in zip(
                nativos[0]["regiones_imagen"][0],
                caja_nativa,
            ):
                self.assertAlmostEqual(valor, esperado)

    def test_reconstruye_fondo_y_reemplaza_texto_rasterizado(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            pdf_salida = Path(directorio) / "salida.pdf"

            imagen = np.full((150, 300, 3), 180, dtype=np.uint8)
            cv2.putText(
                imagen,
                "HELLO",
                (30, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.4,
                (0, 0, 0),
                2,
            )
            self.assertLess(int(imagen[60, 115, 0]), 50)
            codificado, datos_png = cv2.imencode(".png", imagen)
            self.assertTrue(codificado)

            documento = pymupdf.open()
            pagina = documento.new_page(width=300, height=150)
            pagina.insert_image(pagina.rect, stream=datos_png.tobytes())
            documento.save(pdf_original)
            documento.close()

            bloque_ocr = {
                "pagina": 0,
                "texto": "HELLO",
                "bbox": (25, 35, 155, 88),
                "spans": [{"tamaño": 14}],
                "alineacion": "izquierda",
                "texto_en_imagen": True,
                "escala_ocr": 2.0,
            }

            with patch("sys.stdout"):
                ReconstructorPDF().reconstruir(
                    pdf_original,
                    pdf_salida,
                    [bloque_ocr],
                    ["HOLA"],
                )

            with pymupdf.open(pdf_salida) as resultado:
                pagina_final = resultado[0]
                texto_final = pagina_final.get_text().strip()
                pixmap = pagina_final.get_pixmap()
                fondo_restaurado = pixmap.pixel(115, 60)

            self.assertEqual(texto_final, "HOLA")
            self.assertGreater(min(fondo_restaurado), 150)

    def test_elimina_tinta_rasterizada_de_bajo_contraste(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            pdf_salida = Path(directorio) / "salida.pdf"
            imagen = np.full((150, 300, 3), 220, dtype=np.uint8)
            cv2.putText(
                imagen,
                "FAINT",
                (30, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.4,
                (175, 175, 175),
                2,
                cv2.LINE_AA,
            )
            recorte_texto = imagen[35:88, 25:155, 0]
            y_tinta, x_tinta = np.unravel_index(
                int(np.argmin(recorte_texto)),
                recorte_texto.shape,
            )
            self.assertLess(int(recorte_texto[y_tinta, x_tinta]), 190)

            documento = pymupdf.open()
            pagina = documento.new_page(width=300, height=150)
            codificado, datos_png = cv2.imencode(".png", imagen)
            self.assertTrue(codificado)
            pagina.insert_image(pagina.rect, stream=datos_png.tobytes())
            documento.save(pdf_original)
            documento.close()

            bloque = {
                "pagina": 0,
                "texto": "FAINT",
                "bbox": (25, 35, 155, 88),
                "spans": [{"tamaño": 14}],
                "alineacion": "izquierda",
                "texto_en_imagen": True,
            }
            with patch("sys.stdout"):
                ReconstructorPDF().reconstruir(
                    pdf_original,
                    pdf_salida,
                    [bloque],
                    ["CLARO"],
                )

            with pymupdf.open(pdf_salida) as resultado:
                pixel_texto = resultado[0].get_pixmap().pixel(
                    25 + int(x_tinta),
                    35 + int(y_tinta),
                )
                pixel_fondo = resultado[0].get_pixmap().pixel(200, 40)

            self.assertGreater(min(pixel_texto[:3]), 205)
            self.assertLess(
                max(abs(canal - 220) for canal in pixel_fondo[:3]),
                5,
            )

    def test_overlay_no_reintroduce_texto_nativo_de_otros_bloques(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            documento = pymupdf.open()
            pagina = documento.new_page(width=300, height=150)
            imagen = np.full((150, 300, 3), 180, dtype=np.uint8)
            cv2.putText(
                imagen,
                "HELLO",
                (30, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.4,
                (0, 0, 0),
                2,
            )
            codificado, datos_png = cv2.imencode(".png", imagen)
            self.assertTrue(codificado)
            pagina.insert_image(pagina.rect, stream=datos_png.tobytes())
            pagina.insert_text((205, 115), "ORIGINAL", fontsize=20)
            caja_nativa = pagina.search_for("ORIGINAL")[0]
            pixmap_original = pagina.get_pixmap()
            pixeles_originales = np.frombuffer(
                pixmap_original.samples,
                dtype=np.uint8,
            ).reshape(
                pixmap_original.height,
                pixmap_original.width,
                pixmap_original.n,
            )
            recorte_original = pixeles_originales[
                int(caja_nativa.y0):int(caja_nativa.y1),
                int(caja_nativa.x0):int(caja_nativa.x1),
                :3,
            ]
            coordenadas_tinta = np.argwhere(
                np.any(recorte_original < 80, axis=2)
            )
            self.assertGreater(len(coordenadas_tinta), 0)
            y_tinta, x_tinta = coordenadas_tinta[0]
            punto_tinta = (
                int(caja_nativa.x0) + int(x_tinta),
                int(caja_nativa.y0) + int(y_tinta),
            )
            documento.save(pdf_original)
            documento.close()

            trabajos = [
                {
                    "bloque": {
                        "bbox": (25, 35, 155, 88),
                        "texto_en_imagen": True,
                        "regiones_imagen": [(25, 35, 155, 88)],
                    },
                    "traduccion": "HOLA",
                },
                {
                    "bloque": {"bbox": tuple(caja_nativa)},
                    "traduccion": "TRADUCIDO",
                },
            ]
            with pymupdf.open(pdf_original) as resultado:
                pagina_final = resultado[0]
                ReconstructorPDF._redactar_bloques(pagina_final, trabajos)
                texto_final = pagina_final.get_text()
                pixel_final = pagina_final.get_pixmap().pixel(*punto_tinta)

            self.assertNotIn("ORIGINAL", texto_final)
            self.assertLess(max(abs(canal - 180) for canal in pixel_final[:3]), 20)

    def test_oculta_texto_raster_bajo_una_capa_de_texto_seleccionable(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            pdf_salida = Path(directorio) / "salida.pdf"

            imagen = np.full((150, 300, 3), 180, dtype=np.uint8)
            cv2.putText(
                imagen,
                "HELLO",
                (30, 80),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.4,
                (0, 0, 0),
                2,
            )
            codificado, datos_png = cv2.imencode(".png", imagen)
            self.assertTrue(codificado)

            documento = pymupdf.open()
            pagina = documento.new_page(width=300, height=150)
            pagina.insert_image(pagina.rect, stream=datos_png.tobytes())
            pagina.insert_text((30, 80), "HELLO", fontsize=28)
            caja_nativa = pagina.search_for("HELLO")[0]
            documento.save(pdf_original)
            documento.close()

            caja_ocr = [
                [50, 90],
                [440, 90],
                [440, 170],
                [50, 170],
            ]
            lector = lambda imagen: SimpleNamespace(
                boxes=np.array([caja_ocr]),
                txts=("HELLO",),
                scores=(0.99,),
            )
            with patch(
                "pdf_engine.extractor._crear_lector_ocr",
                return_value=lector,
            ):
                bloques = extraer_bloques(str(pdf_original))

            self.assertEqual(len(bloques), 1)
            self.assertEqual(len(bloques[0]["regiones_imagen"]), 1)
            region_combinada = pymupdf.Rect(
                bloques[0]["regiones_imagen"][0]
            )
            self.assertLessEqual(region_combinada.x0, 25)
            self.assertGreaterEqual(region_combinada.x1, 220)

            x0, y0, x1, y1 = map(int, caja_nativa)
            filas, columnas = np.where(
                np.any(imagen[y0:y1, x0:x1] < 50, axis=2)
            )
            self.assertGreater(len(columnas), 0)
            indice = int(np.argmax(columnas))
            pixel_original = (
                x0 + int(columnas[indice]),
                y0 + int(filas[indice]),
            )
            self.assertLess(
                int(imagen[pixel_original[1], pixel_original[0], 0]),
                50,
            )

            with patch("sys.stdout"):
                ReconstructorPDF().reconstruir(
                    pdf_original,
                    pdf_salida,
                    bloques,
                    ["HI"],
                )

            with pymupdf.open(pdf_salida) as resultado:
                pagina_final = resultado[0]
                texto_final = pagina_final.get_text().strip()
                estilo_final = next(
                    span
                    for bloque in pagina_final.get_text("dict")["blocks"]
                    if "lines" in bloque
                    for linea in bloque["lines"]
                    for span in linea["spans"]
                )
                pixel_final = pagina_final.get_pixmap().pixel(*pixel_original)

            self.assertEqual(texto_final, "HI")
            self.assertEqual(estilo_final["font"], "Helvetica")
            self.assertLess(
                max(abs(canal - 180) for canal in pixel_final[:3]),
                20,
            )

    def test_reconstruccion_conserva_detalles_finos_del_fondo(self):
        with tempfile.TemporaryDirectory() as directorio:
            pdf_original = Path(directorio) / "original.pdf"
            pdf_salida = Path(directorio) / "salida.pdf"

            gradiente = np.tile(
                np.linspace(100, 200, 300, dtype=np.uint8),
                (100, 1),
            )
            imagen = np.repeat(gradiente[:, :, None], 3, axis=2)
            cv2.putText(
                imagen,
                "HI",
                (30, 60),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (0, 0, 0),
                2,
            )
            codificado, datos_png = cv2.imencode(".png", imagen)
            self.assertTrue(codificado)

            documento = pymupdf.open()
            pagina = documento.new_page(width=300, height=100)
            pagina.insert_image(pagina.rect, stream=datos_png.tobytes())
            documento.save(pdf_original)
            documento.close()

            bloque = {
                "pagina": 0,
                "texto": "HI",
                "bbox": (25, 35, 75, 65),
                "spans": [{"tamaño": 14, "fuente": "Helvetica"}],
                "alineacion": "izquierda",
                "texto_en_imagen": True,
                "escala_ocr": 2.0,
            }
            with patch("sys.stdout"):
                ReconstructorPDF().reconstruir(
                    pdf_original,
                    pdf_salida,
                    [bloque],
                    ["OK"],
                )

            with pymupdf.open(pdf_salida) as resultado:
                pixel_fondo = resultado[0].get_pixmap().pixel(70, 40)

            pixel_original = tuple(int(canal) for canal in imagen[40, 70])
            self.assertLess(
                max(
                    abs(pixel_fondo[indice] - pixel_original[indice])
                    for indice in range(3)
                ),
                3,
            )


if __name__ == "__main__":
    unittest.main()
