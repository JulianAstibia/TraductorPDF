
import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

MODEL_NAME = "Helsinki-NLP/opus-mt-en-es"

print("Dispositivo:", "CUDA" if torch.cuda.is_available() else "CPU")
print("Descargando/cargando tokenizer...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

print("Descargando/cargando modelo...")
model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
model.eval()

textos = [
    (
        "Plants require adequate sunlight and water. "
        "The roots absorb water and nutrients from the soil. "
        "Proper maintenance is essential for healthy plant growth."
    ),
    (
        "Although most plants require regular watering, the amount of water "
        "depends on the species, the climate, the soil composition and the "
        "amount of sunlight received throughout the day."
    ),
    (
        "Overwatering can damage the root system and prevent the plant from "
        "absorbing oxygen. To avoid this problem, ensure that the soil has "
        "adequate drainage and allow the surface to dry when appropriate."
    ),
]

for texto in textos:
    entradas = tokenizer(
        texto,
        return_tensors="pt",
        truncation=True,
        max_length=512,
    )

    with torch.no_grad():
        salida = model.generate(
            **entradas,
            max_new_tokens=150,
            num_beams=4,
             max_length=None,
        )

    traduccion = tokenizer.decode(
        salida[0],
        skip_special_tokens=True,
    )

    print("\nOriginal:", texto)
    print("Traducido:", traduccion)

print("\nPrueba finalizada.")
