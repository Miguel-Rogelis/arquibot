# Documentos locales (no redistribuibles)

Aquí van los documentos cuya licencia no permite publicarlos en el repositorio.
Git ignora todo en esta carpeta excepto este archivo.

| Archivo | Fuente | Cómo obtenerlo |
|---|---|---|
| `CMU-SEI-2000-TR-004.pdf` | Kazman, Klein y Clements (2000). *ATAM: Method for Architecture Evaluation*. SEI, CMU. | Descargar el PDF desde https://www.sei.cmu.edu/library/atam-method-for-architecture-evaluation/ |
| `kruchten-4mas1-1995.pdf` (opcional) | Kruchten (1995). *The 4+1 View Model of Software Architecture*. IEEE Software 12(6). | IEEE Xplore con el acceso de la biblioteca: https://doi.org/10.1109/52.469759 |
| `iso-42010-2022.pdf` (opcional) | ISO/IEC/IEEE 42010:2022 *Architecture description*. | Solo si la universidad tiene acceso a normas: https://www.iso.org/standard/74393.html |

Después de copiarlos, vuelve a ejecutar la sección 4 del notebook. En el VPS, cópialos con `scp` a esta misma carpeta y ejecuta `docker compose exec bot python -m app.rag`.
