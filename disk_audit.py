import os
import sys
import argparse
import time
from pathlib import Path
from multiprocessing import Pool, cpu_count
from typing import List, Tuple, Dict

# CONFIGURACIÓN "SENIOR":
# Definimos umbrales y patrones de "bloatware" comunes en desarrollo.
BLOAT_PATTERNS = {
    'dirs': {'node_modules', 'venv', '.venv', '__pycache__', 'target', 'dist', 'build'},
    'extensions': {'.log', '.tmp', '.bak', '.iso'}
}
LARGE_FILE_THRESHOLD_MB = 100

def format_bytes(size: float) -> str:
    """Convierte bytes a formato legible por humanos (B, KB, MB, GB)."""
    power = 2**10
    n = 0
    power_labels = {0: '', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB'}
    while size > power:
        size /= power
        n += 1
    return f"{size:.2f} {power_labels.get(n, 'TB')}"

def analyze_subtree(root_path: str) -> Dict:
    """
    Función Worker: Se ejecuta en un proceso separado.
    Analiza recursivamente un subárbol específico.
    """
    stats = {
        'total_size': 0,
        'file_count': 0,
        'bloat_dirs': [], # Lista de tuplas (path, size)
        'large_files': [] # Lista de tuplas (path, size)
    }
    
    try:
        # TRUCO PRO: os.scandir es mucho más rápido que os.walk u os.listdir
        # porque recupera los atributos del archivo en la misma llamada al sistema,
        # evitando un stat() adicional por cada archivo.
        for entry in os.scandir(root_path):
            if entry.is_symlink():
                continue
            
            try:
                if entry.is_dir():
                    # Si es un directorio "bloat" conocido, calculamos su tamaño total y paramos de profundizar
                    if entry.name in BLOAT_PATTERNS['dirs']:
                        # Aquí hacemos una caminata rápida solo para sumar
                        dir_size = 0
                        for root, _, files in os.walk(entry.path):
                            for f in files:
                                try:
                                    dir_size += os.path.getsize(os.path.join(root, f))
                                except OSError:
                                    pass
                        stats['bloat_dirs'].append((entry.path, dir_size))
                        stats['total_size'] += dir_size
                    else:
                        # Recursión manual para seguir explorando
                        sub_stats = analyze_subtree(entry.path)
                        stats['total_size'] += sub_stats['total_size']
                        stats['file_count'] += sub_stats['file_count']
                        stats['bloat_dirs'].extend(sub_stats['bloat_dirs'])
                        stats['large_files'].extend(sub_stats['large_files'])

                elif entry.is_file():
                    size = entry.stat().st_size
                    stats['total_size'] += size
                    stats['file_count'] += 1
                    
                    # Detección de archivos grandes
                    if size > (LARGE_FILE_THRESHOLD_MB * 1024 * 1024):
                        stats['large_files'].append((entry.path, size))
            
            except PermissionError:
                # El manejo silencioso de errores es clave en herramientas de sistema
                pass
                
    except PermissionError:
        pass

    return stats

def main():
    parser = argparse.ArgumentParser(description="High-Performance Disk Audit Tool")
    parser.add_argument("path", help="Directorio raíz para analizar", type=str)
    parser.add_argument("--workers", help="Número de procesos paralelos", type=int, default=cpu_count())
    args = parser.parse_args()

    target_path = os.path.abspath(args.path)
    
    if not os.path.exists(target_path):
        print(f"Error: La ruta {target_path} no existe.")
        sys.exit(1)

    print(f"--- Iniciando análisis en: {target_path} ---")
    print(f"--- Usando {args.workers} núcleos (Multiprocessing) ---")
    
    start_time = time.time()

    # ESTRATEGIA DE PARALELIZACIÓN:
    # Obtenemos los directorios de primer nivel para repartirlos entre los workers.
    # No paralelizamos archivo por archivo (overhead excesivo), sino por ramas del árbol.
    try:
        top_level_items = [e.path for e in os.scandir(target_path) if e.is_dir() and not e.is_symlink()]
    except PermissionError:
        print("Error: No tienes permisos para leer el directorio raíz.")
        sys.exit(1)

    # El Pool maneja la creación y gestión de procesos hijos
    with Pool(processes=args.workers) as pool:
        # map ejecuta analyze_subtree en cada item de top_level_items
        results = pool.map(analyze_subtree, top_level_items)

    # AGREGACIÓN DE RESULTADOS (Reduce)
    final_stats = {
        'total_size': 0,
        'file_count': 0,
        'bloat_dirs': [],
        'large_files': []
    }

    # Procesar también los archivos sueltos en la raíz (no capturados por los workers)
    root_files_size = 0
    with os.scandir(target_path) as it:
        for entry in it:
            if entry.is_file() and not entry.is_symlink():
                root_files_size += entry.stat().st_size
                final_stats['file_count'] += 1

    final_stats['total_size'] += root_files_size

    for res in results:
        final_stats['total_size'] += res['total_size']
        final_stats['file_count'] += res['file_count']
        final_stats['bloat_dirs'].extend(res['bloat_dirs'])
        final_stats['large_files'].extend(res['large_files'])

    end_time = time.time()

    # REPORTING
    # Ordenamos para mostrar lo más pesado primero
    final_stats['bloat_dirs'].sort(key=lambda x: x[1], reverse=True)
    final_stats['large_files'].sort(key=lambda x: x[1], reverse=True)

    print("\n" + "="*50)
    print(f"RESUMEN FINAL ({end_time - start_time:.2f} segundos)")
    print("="*50)
    print(f"Tamaño Total: {format_bytes(final_stats['total_size'])}")
    print(f"Archivos escaneados: {final_stats['file_count']:,}")
    
    print("\nTop Directorios Pesados (Node_modules, venvs, etc):")
    for path, size in final_stats['bloat_dirs'][:5]:
        print(f"[{format_bytes(size)}] {path}")

    print(f"\nTop Archivos > {LARGE_FILE_THRESHOLD_MB}MB:")
    for path, size in final_stats['large_files'][:5]:
        print(f"[{format_bytes(size)}] {path}")

if __name__ == "__main__":
    main()