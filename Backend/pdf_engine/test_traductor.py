
from traductor import Traductor


def main():
    traductor = Traductor()

    textos = [
        "Plants require adequate sunlight and water.",
        (
            "Although most plants require regular watering, "
            "the amount of water depends on the species, "
            "the climate and the soil composition."
        ),
        (
            "Overwatering can damage the root system "
            "and prevent the plant from absorbing oxygen."
        ),
    ]

    for texto in textos:
        traduccion = traductor.traducir(texto)

        print("\nOriginal:", texto)
        print("Traducido:", traduccion)


if __name__ == "__main__":
    main()

