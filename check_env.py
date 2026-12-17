import sys
import os
import subprocess

print(f"Python Executable: {sys.executable}")
print(f"Python Version: {sys.version}")

try:
    import torch
    print(f"✅ torch: {torch.__version__} (CUDA: {torch.cuda.is_available()})")
except ImportError:
    print("❌ torch: Not found")

try:
    import transformers
    print(f"✅ transformers: {transformers.__version__}")
except ImportError:
    print("❌ transformers: Not found")

try:
    import playwright
    print("✅ playwright: Found")
except ImportError:
    print("❌ playwright: Not found")

print("\nChecking common commands:")
for cmd in ["python", "py", "uv"]:
    try:
        res = subprocess.run([cmd, "--version"], capture_output=True, text=True)
        print(f"  {cmd}: {res.stdout.strip() or res.stderr.strip()}")
    except Exception as e:
        print(f"  {cmd}: Error ({e})")
