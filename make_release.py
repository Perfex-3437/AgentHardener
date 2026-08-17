#!/usr/bin/env python3
"""
Creates a clean distribution zip of AgentHardener for Gumroad.
Excludes git files, cache folders, and temp artifacts.
"""

import zipfile
import os

ZIP_NAME = "AgentHardener-v1.0.0.zip"
INCLUDE_FILES = [
    "agent_hardener.py",
    "test_suite.py",
    "README.md",
    "LICENSE",
    "setup.py"
]
INCLUDE_DIRS = [
    "examples"
]

def make_archive():
    print(f"Creating release archive: {ZIP_NAME}...")
    with zipfile.ZipFile(ZIP_NAME, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for f in INCLUDE_FILES:
            if os.path.exists(f):
                zipf.write(f)
                print(f"  Added file: {f}")
        for d in INCLUDE_DIRS:
            if os.path.exists(d):
                for root, _, files in os.walk(d):
                    for file in files:
                        full_path = os.path.join(root, file)
                        zipf.write(full_path)
                        print(f"  Added path: {full_path}")
    print(f"Archive created successfully: {os.path.abspath(ZIP_NAME)}")

if __name__ == "__main__":
    make_archive()
