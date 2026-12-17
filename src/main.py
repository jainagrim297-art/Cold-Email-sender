"""Compatibility entry point:  python src/main.py <command>   (same as: python -m src <command>)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
