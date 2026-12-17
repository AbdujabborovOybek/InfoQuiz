# Двойной щелчок по этому файлу запускает InfoQuiz (Windows и macOS).
import os
import runpy
import sys

sys.dont_write_bytecode = True                      # не создавать папку __pycache__
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
runpy.run_path(os.path.join(HERE, "InfoQuiz.py"), run_name="__main__")
