# Traductor de PDF

Herramientas locales de línea de comandos para traducir PDF del inglés al
español, extraer rangos de páginas y unir varios PDF. No necesita Django, un
frontend ni un servidor.

## Preparación en Windows

Desde la carpeta del proyecto, crea y activa un entorno virtual e instala las
dependencias:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Uso

Coloca tus PDF en `entrada` y ejecuta el comando con el nombre del archivo.
Por defecto, el resultado queda en la carpeta `salida` del proyecto:

```powershell
python Backend\run.py traducir "manual.pdf"
```

También puedes indicar una ruta de salida distinta:

```powershell
python Backend\run.py traducir "manual.pdf" --salida "salida\manual_es.pdf"
```

Extraer páginas 15 a 20, inclusive:

```powershell
python Backend\run.py dividir "manual.pdf" --desde 15 --hasta 20
```

El resultado predeterminado también se guarda en `salida`, con un nombre como
`manual_paginas_15-20.pdf`.
Si el PDF está en otra ubicación, puedes indicar su ruta completa o relativa.

Para unir varios PDF, colócalos en la carpeta `unir` y ejecuta:

```powershell
python Backend\run.py unir
```

Se combinarán en orden natural por nombre de archivo (por ejemplo,
`parte1.pdf`, `parte2.pdf`, `parte10.pdf`) y el resultado se guardará como
`salida\unido.pdf`. También puedes indicar otra ruta con `--salida`.

La división no carga el modelo de traducción. La primera traducción necesita
conexión a internet para descargar el modelo OPUS; después se utiliza desde la
caché local. El checkpoint se carga en formato SafeTensors para evitar usar
archivos pickle heredados.

La traducción procesa texto seleccionable del PDF. Las palabras que formen
parte de una imagen se detectan con OCR. Sus letras se eliminan mediante
reconstrucción local del fondo, no con rectángulos de color sólido; el
resultado puede modificar ligeramente los detalles cercanos. Se reutilizan
la fuente, el tamaño, el estilo y el color del texto seleccionable. Para texto
que solo existe como imagen, esos rasgos se estiman y pueden no coincidir
exactamente con la tipografía original.
El tamaño de fuente se reduce hasta un mínimo de 0,3 puntos. Si aun así una
traducción no cabe, se conserva el texto original de ese bloque y se continúa
con los demás.

Para ver las opciones disponibles:

```powershell
python Backend\run.py --help
python Backend\run.py traducir --help
python Backend\run.py dividir --help
python Backend\run.py unir --help
```

## Pruebas

Desde la carpeta `Backend`:

```powershell
python -m unittest discover -s pdf_engine
```
