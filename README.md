# Description
Este repositorio es una adaptación del increíble trabajo publicado en el [repositorio original del DMI](https://github.com/dmidk/dmi-danra-to-zarr) con el que se procesó el reanálisis DANRA a formato Zarr. Esta adaptación surge ante la necesidad de proporcionar a los usuarios el reanálisis IBERA en un formato fácil de manipular y distribuir a la vez que nos sirve a nosotros (AEMET) como monitorización de los campos producidos de una manera rápida a través de Jupyter Notebooks que serán alojados en [este repositorio](https://gitlab.aemet.es/iberaproject_amod/ibera-toolbox).

# Installation
Para poder usar el repositorio es necesario cargar los siguientes módulos:

- Cirrus:
```bash
module load udunits/2.2.28
```

Además, es necesario crear un entorno en el que instalar las dependencias. Leif Denby (DMI) recomienda encarecidamente el gestor de paquetes para Python `uv`, debido a que es rápido y ligero. Es muy sencillo de utilizar. Si no está instalado:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Posteriormente, crear un entorno con la versión de Python que se quiera. En nuestro caso, la 3.12:

```bash
uv venv -p 3.11
```

Finalmente, cargamos el entorno con `source .venv/bin/activate` e instalamos las dependencias en nuestro entorno virtual:

```bash
uv sync
```

# What's new vs dmi-danra-to-zarr

1. Los nombres de los módulos y clases han sido modificados para evitar confusión (TO DO).
2. Se han sustituido algunas funciones del módulo privado `dmidc` de forma que se adapten a IBERA.
3. Se ha aumentado la resolución temporal de los productos, pasando de 3H a 1H.
4. Se han añadido variables de tipo acumulado.
5. Se ha creado un nuevo dataset para los niveles de suelo.
6. Se ha eliminado el dataset `static_fields`.
7. Se han modificado los metadatos para ajustarse a IBERA.
8. Arreglado el renombre de las variables para la parte del dataset `single_levels`.

# Usage
**Nota: Para que el scripting funcione es necesario producir en un paso anterior los refs/*.jsons con gribscan.** Es posible encontrar toda la información en [este repositorio](https://gitlab.aemet.es/proyecto1_de330/nwp-forecast-zarr-creator#), que también ha sido adaptado de este otro [repositorio original del DMI](https://github.com/dmidk/nwp-forecast-zarr-creator/tree/main).

Una vez generados los archivos previos necesarios, se pueden generar los siguientes productos (**Nota2: No olvide ejecutar los programas en nodos de cómputo con al menos 8 GB de RAM**):

- Una parte del dataset (`single_levels`, `height_levels`, `pressure_levels` o `soil_levels`):
```bash
python -m luigi --module danra_to_zarr.pipeline DanraZarrCollection --part-id <part> --local-scheduler
```

- Full dataset:
```bash
python -m luigi --module danra_to_zarr.pipeline DanraCompleteZarrCollection --local-scheduler
```

# TO DO
La función `create_zarr_dataset` del [main.py](https://gitlab.aemet.es/iberaproject_amod/aemet-ibera-to-zarr/-/blob/develop/danra_to_zarr/main.py?ref_type=heads) sólo puede usarse ahora mismo a través del pipeline, que sí gestiona bien el formato de fechas que se introduce a través del config. Tengo (Antonio) que hacer pruebas para extender el uso como un módulo igual que en el repo original, aunque no es indispensable.
