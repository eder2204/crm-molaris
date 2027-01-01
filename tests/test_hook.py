import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HOOK = RAIZ / ".claude" / "hooks" / "formato.py"


def ejecutar(ruta):
    entrada = json.dumps({"tool_name": "Write", "tool_input": {"file_path": str(ruta)}})
    return subprocess.run([sys.executable, HOOK], input=entrada, capture_output=True, text=True)


def test_formatea_un_py_del_proyecto():
    archivo = RAIZ / "tests" / "_temporal_hook.py"
    archivo.write_text("x = {  'a':1 }\n", encoding="utf-8")
    try:
        assert ejecutar(archivo).returncode == 0
        assert archivo.read_text(encoding="utf-8") == 'x = {"a": 1}\n'
    finally:
        archivo.unlink()


def test_ignora_archivos_de_fuera_del_proyecto(tmp_path):
    archivo = tmp_path / "ajeno.py"
    archivo.write_text("x = {  'a':1 }\n", encoding="utf-8")
    assert ejecutar(archivo).returncode == 0
    assert archivo.read_text(encoding="utf-8") == "x = {  'a':1 }\n"
