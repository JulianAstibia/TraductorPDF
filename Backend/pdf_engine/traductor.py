
import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM


class Traductor:
    """Traduce textos del inglés al español mediante OPUS-MT."""

    MODEL_NAME = "Helsinki-NLP/opus-mt-en-es"
    MODEL_REVISION = "fdaddf76f50fcc1583ba42f95965862a7ab30f97"

    def __init__(self):
        dispositivo = "cuda" if torch.cuda.is_available() else "cpu"

        self.device = torch.device(dispositivo)

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.MODEL_NAME,
            revision=self.MODEL_REVISION,
        )

        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            self.MODEL_NAME,
            revision=self.MODEL_REVISION,
            use_safetensors=True,
        )

        self.model.to(self.device)
        self.model.eval()

    def traducir(self, texto: str) -> str:
        """Traduce un texto individual del inglés al español."""

        if not texto or not texto.strip():
            return texto

        traduccion = self._traducir_fragmento(texto)

        if (
            any(caracter.isalpha() for caracter in texto)
            and traduccion.strip().casefold() == texto.strip().casefold()
        ):
            alternativa = self._traducir_fragmento(texto.lower()).strip()
            if alternativa.casefold() != texto.strip().casefold():
                return alternativa.upper() if texto.isupper() else alternativa

        return traduccion

    def _traducir_fragmento(self, texto: str) -> str:
        entradas = self.tokenizer(
            texto,
            return_tensors="pt",
            truncation=True,
            max_length=512,
        )

        entradas = {
            clave: valor.to(self.device)
            for clave, valor in entradas.items()
        }

        with torch.inference_mode():
            salida = self.model.generate(
                **entradas,
                max_new_tokens=256,
                num_beams=4,
                max_length=None,
            )

        return self.tokenizer.decode(
            salida[0],
            skip_special_tokens=True,
        )
