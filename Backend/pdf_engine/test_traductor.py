import unittest
from unittest.mock import patch

from pdf_engine.traductor import Traductor


class TraductorTests(unittest.TestCase):
    def test_carga_revision_fijada_con_pesos_safetensors(self):
        with (
            patch(
                "pdf_engine.traductor.torch.cuda.is_available",
                return_value=False,
            ),
            patch(
                "pdf_engine.traductor.AutoTokenizer.from_pretrained"
            ) as cargar_tokenizer,
            patch(
                "pdf_engine.traductor.AutoModelForSeq2SeqLM.from_pretrained"
            ) as cargar_modelo,
        ):
            traductor = Traductor()

        self.assertEqual(traductor.device.type, "cpu")
        cargar_tokenizer.assert_called_once_with(
            Traductor.MODEL_NAME,
            revision=Traductor.MODEL_REVISION,
        )
        cargar_modelo.assert_called_once_with(
            Traductor.MODEL_NAME,
            revision=Traductor.MODEL_REVISION,
            use_safetensors=True,
        )

    def test_reintenta_en_minusculas_las_frases_en_mayusculas(self):
        traductor = Traductor.__new__(Traductor)

        with patch.object(
            traductor,
            "_traducir_fragmento",
            side_effect=["NORTH GATE", "puerta norte"],
        ):
            resultado = traductor.traducir("NORTH GATE")

        self.assertEqual(resultado, "PUERTA NORTE")

    def test_reintenta_en_minusculas_un_bloque_sin_cambios(self):
        traductor = Traductor.__new__(Traductor)

        with patch.object(
            traductor,
            "_traducir_fragmento",
            side_effect=["Introduction", "introducción"],
        ):
            resultado = traductor.traducir("Introduction")

        self.assertEqual(resultado, "introducción")


if __name__ == "__main__":
    unittest.main()
