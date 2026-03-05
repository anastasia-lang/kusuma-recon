#!/usr/bin/env python3
"""Launcher script that adds local libs to path and starts uvicorn."""
import sys
import os

# Add local libs and project root to path
libs_dir = os.path.join(os.path.dirname(__file__), "libs")
sys.path.insert(0, libs_dir)
sys.path.insert(0, os.path.dirname(__file__))

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        loop="asyncio",
        http="h11",
    )
