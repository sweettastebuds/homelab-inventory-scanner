"""
Homelab Inventory Scanner
A comprehensive tool for scanning and documenting homelab infrastructure via SSH.
"""

__version__ = "1.0.0"
__author__ = "Michael Fernandez"
__license__ = "GPL-3.0"

from .scanner import HomelabScanner

__all__ = ["HomelabScanner"]
