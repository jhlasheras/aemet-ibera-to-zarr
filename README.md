# Description
Este repositorio es una adaptación del increíble trabajo publicado en el [repositorio original del DMI](https://github.com/dmidk/dmi-danra-to-zarr) con el que se procesó el reanálisis DANRA a formato Zarr. Esta adaptación surge ante la necesidad de proporcionar a los usuarios el reanálisis IBERA en un formato fácil de manipular y distribuir a la vez que nos sirve a nosotros (AEMET) como monitorización de los campos producidos de una manera rápida a través de Jupyter Notebooks que serán alojados en [este repositorio](https://gitlab.aemet.es/iberaproject_amod/ibera-explorer).

# Installation
Para poder usar el repositorio es necesario cargar los siguientes módulos:

- Cirrus:
```bash
module load udunits/2.2.28
```

Además, es necesario crear un entorno en el que instalar las dependencias. Puesto que se requieren dependencias que dependen de librerías compiladas en el sistema (e.g. eccodes), lo más fácil es emplear un gestor de paquetes multiplataforma como conda. Sin embargo, este paquete es demasiado lento y ya no está disponible en cirrus. Es por ello que una alternativa ligera y rápida es el gestor de paquetes [pixi](https://pixi.prefix.dev/latest/). Para instalarlo, ejecutar:

```bash
curl -fsSL https://pixi.sh/install.sh | sh
```

Alternativamente, puede instalarse manualmente:

```bash
curl -fsSL https://github.com/prefix-dev/pixi/releases/download/v0.66.0/pixi-x86_64-unknown-linux-musl.tar.gz -o /tmp/pixi.tar.gz
tar xf /tmp/pixi.tar.gz -C /tmp/
mv /tmp/pixi ~/.local/bin/pixi
chmod u+x ~/.local/bin/pixi
```

Asegúrate de que el path `$HOME/.local/bin` está incluído en tu variable de entorno `$PATH`. Establece la siguiente variable de entorno para evitar problemas de almacenamiento en el `$HOME` (o usa un directorio similar de gran capacidad):

```bash
export RATTLER_CACHE_DIR="/home/spred/${USER}/.rattler"
```

Clona el repositorio en un directorio con gran capacidad ya que los entornos pueden llegar a exceder 1 GB. Después navega dentro del directorio y ejecuta:

```bash
pixi install
```

# What's new vs dmi-danra-to-zarr

1. Los nombres de los módulos y clases serán modificados para evitar confusión (TO DO).
2. Se han sustituido algunas funciones del módulo privado `dmidc` de forma que se adapten a IBERA.
3. Se ha aumentado la resolución temporal de los productos, pasando de 3H a 1H.
4. Se han añadido variables de tipo acumulado resultando en que dataset de niveles únicos se divide en dos: `single_levels_inst` y `single_levels_accum`.
5. Se ha creado un nuevo dataset para los niveles de suelo: `soil_levels`.
6. Se ha eliminado el dataset `static_fields`.
7. Se han modificado los metadatos para ajustarse a IBERA.
8. Arreglado el renombre de las variables para la parte del dataset `single_levels`.

# Usage
**Nota: Para que el scripting funcione es necesario producir en un paso anterior los refs/*.jsons con gribscan.** Es posible encontrar toda la información en [este repositorio](https://gitlab.aemet.es/iberaproject_amod/nwp-forecast-zarr-creator), que también ha sido adaptado de este otro [repositorio original del DMI](https://github.com/dmidk/nwp-forecast-zarr-creator/tree/main) (aunque se encuentra desactualizado).

Una vez generados los archivos previos necesarios, se pueden generar los siguientes productos (**Nota2: No olvide ejecutar los programas en nodos de cómputo con al menos 6 GB de RAM**):

- Una parte del dataset (`single_levels_inst`, `single_levels_accum`, `height_levels`, `pressure_levels` o `soil_levels`):
```bash
python -m luigi --module danra_to_zarr.pipeline DanraZarrCollection --part-id <part> --local-scheduler
```

- Full dataset:
```bash
python -m luigi --module danra_to_zarr.pipeline DanraCompleteZarrCollection --local-scheduler
```

Como en el repositorio original, las fechas, variables y niveles a guardar vienen determinados en `danra_to_zarr/pipeline/config.py`.

## Production stage
Con el fin de llevar una ejecución simultánea y parecida a la producción del reanálisis, se propone la misma división en _streams_ y con un control de la fecha que se va a procesar similar a la de Harmonie, a través de los `progress<id>.log`, por ejemplo:

```
STEP=3
DTG=1990050100
DTGBEG=1990010100
```

El `<id>` hace referencia al indicativo del _stream_ que se va a recopilar. Para más información sobre el estado actual de los _streams_ consultar el siguiente [Excel](https://aemet2020.sharepoint.com/:x:/r/sites/Nuevasobservaciones/_layouts/15/Doc.aspx?sourcedoc=%7BB10D3F3B-3A2F-4BA9-82CF-DE5418239528%7D&file=streams_ibera%20obs_download.xlsx&action=default&mobileredirect=true). Los productos finales se almacenan como `IBERA<id>_<STEP>`, y contiene todos los datasets con un intervalo temporal de 60 días, de modo que `STEP` indica el número de la iteración en el tiempo. `DTG` es la fecha inicial (en formato `%Y%m%d%H`) a procesar en la siguiente iteración, que coincide con el último paso temporal de la iteración anterior (ojo, no se produce ningún tipo de solape temporal, ya está solucionado dentro del código). `DTGBEG` es la fecha de inicio desde donde se empezaron a recopilar los diferentes zarr de 60 días. Nótese que no coincide con los inicios de los diferentes _streams_ sino que se trata de la primera fecha válida (debe evitar los periodos de _warm-up_) que no rompe con los bloques de 60 días.

Con todo esto en mente, se pueden lanzar ejecuciones simultáneas con `launch_parallel.sh` si dentro de la variable `STREAMS` se encuentran indicados los diferentes `id` de cada _stream_ a procesar y se encuentran disponibles los diferentes `progress<id>.log`. Es posible que el lanzamiento en paralelo falle si varios _streams_ caen sobre el mismo nodo. En ese caso, tratar de relanzarlo con `launch.sh <id>`.
