"""Founder Outreach Agent dashboard.   Run: streamlit run app.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import streamlit as st

st.set_page_config(page_title="Founder Outreach Agent", page_icon="📬", layout="wide", initial_sidebar_state="expanded")

from src.ui import pages, theme  # noqa: E402

theme.inject()
pages.render()
