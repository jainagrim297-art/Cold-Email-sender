"""Smoke-test SMTP: sends one message to yourself."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src import config as C
from src.connectors import send_email

if __name__ == "__main__":
    C.TEST_MODE = True
    send_email(C.SMTP_USER, "SMTP test", "If you can read this, SMTP works.")
