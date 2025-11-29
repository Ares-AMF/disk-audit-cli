### Disk Audit CLI: High-Performance Storage Analyzer
> *Zero-Dependency | Multiprocessing | Low-Level Optimization*

Una utilidad de línea de comandos (CLI) diseñada para auditar sistemas de archivos masivos, identificar "bloatware" (node_modules, venvs, logs) y detectar anomalías de almacenamiento con un enfoque centrado en la velocidad de I/O y la eficiencia de memoria.

### Motivación Técnica
Muchos scripts de limpieza utilizan os.walk o librerías externas pesadas que sufren de cuellos de botella en el I/O, especialmente en discos grandes o de red. Este proyecto es una Prueba de Concepto (PoC) sobre cómo maximizar el rendimiento de Python utilizando la librería estándar para tareas intensivas de sistema de archivos.

### Características Clave
Arquitectura Paralela (Map-Reduce): Implementa multiprocessing.Pool para eludir el GIL (Global Interpreter Lock) de Python, permitiendo que cada núcleo de la CPU procese subárboles de directorios de forma independiente.

Optimización de Syscalls: Reemplaza el tradicional os.listdir + os.path.getsize (que requiere dos llamadas al sistema por archivo) por os.scandir. Esto recupera los metadatos del archivo en la primera llamada, reduciendo la sobrecarga del sistema operativo en un 50% por iteración.

Zero-Dependencies: Construido 100% con Python nativo (os, sys, multiprocessing, pathlib). Sin pip install, sin conflictos de versiones, máxima portabilidad.

Heurística de "Bloatware": Detección inteligente de patrones de desperdicio comunes en desarrollo de software (carpetas build, node_modules, __pycache__, etc.).

### Instalación y Uso
No requiere instalación de librerías. Solo clona y ejecuta.

1. git clone https://github.com/tu-usuario/disk-audit-cli.git
2. cd disk-audit-cli
3. Ejecución Básica: Analiza el directorio actual:
python disk_audit.py


4. Ejecución Avanzada: Analiza una ruta específica utilizando 8 hilos de procesamiento (workers):
python disk_audit.py /ruta/al/proyecto --workers 8

### Decisiones de Arquitectura
1. ¿Por qué os.scandir sobre os.walk?
En benchmarks internos, os.scandir demostró ser significativamente más rápido (2x-8x dependiendo del SO) al iterar directorios grandes. os.walk realiza llamadas stat() adicionales implícitamente. Al manejar DirEntry objects directamente, evitamos overhead innecesario en el bus de I/O.

2. Estrategia de Paralelización
El script identifica los directorios de primer nivel en la ruta objetivo ("Entry Points"). Estos se distribuyen a un Pool de procesos workers.

Worker: Calcula recursivamente estadísticas de su subárbol.

Main Process: Actúa como agregador (Reducer), sumando las métricas retornadas por los workers y ordenando los resultados finales.

Esto es especialmente efectivo en almacenamiento NVMe moderno, donde la latencia de búsqueda es baja y el ancho de banda permite múltiples lecturas simultáneas.

### Estructura del Reporte
El script genera un reporte de terminal limpio priorizando la información accionable:

==================================================
RESUMEN FINAL (0.45 segundos)
==================================================
Tamaño Total: 1.24 GB
Archivos escaneados: 14,502

Top Directorios Pesados:
[850.00 MB] /proyectos/app-react/node_modules
[120.50 MB] /proyectos/backend-api/.venv

Top Archivos > 100MB:
[250.00 MB] /proyectos/db_dump.sql
Ares AMF Arquitecto de Software