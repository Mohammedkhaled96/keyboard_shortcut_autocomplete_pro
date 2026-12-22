"""Settings used by build.py.

The add-on's name, version, description and NVDA versions are kept only in addon/manifest.ini.
"""

# The package file is named <package_name>-<version>.nvda-addon.
package_name = "keyboardShortcutsPro"

# Files and folders left out of the package: shell-style patterns matched against each name.
excludedFiles = [
    "*.pyc",
    "*.pyo",
    "__pycache__",
    ".git",
    ".gitignore",
    ".github",
    "*.md",
    ".vscode",
    ".idea",
    "*.sublime-*",
    "tests",
    "docs",
    "*.log",
    "*.tmp",
    "*.bak",
    "*~",
    "desktop.ini",
    "Thumbs.db",
    ".DS_Store",
]
