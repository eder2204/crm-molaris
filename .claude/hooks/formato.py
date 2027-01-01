"""Hook PostToolUse: da formato con ruff al archivo .py que se acaba de modificar."""

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def main() -> int:
    datos = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    ruta = (datos.get("tool_input") or {}).get("file_path")
    if not ruta:
        return 0

    archivo = Path(ruta).resolve()
    if archivo.suffix != ".py" or not archivo.is_file():
        return 0
    if not archivo.is_relative_to(RAIZ) or archivo.is_relative_to(RAIZ / ".venv"):
        return 0

    resultado = subprocess.run(
        [sys.executable, "-m", "ruff", "format", str(archivo)],
        cwd=RAIZ,
        capture_output=True,
        text=True,
    )
    if resultado.returncode:
        print(resultado.stderr, file=sys.stderr)
        return 2  # Claude recibe el error, por ejemplo si hay un fallo de sintaxis
    return 0


if __name__ == "__main__":
    sys.exit(main())
