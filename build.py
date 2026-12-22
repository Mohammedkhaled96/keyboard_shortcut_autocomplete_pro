"""Build the .nvda-addon package from the addon folder.

Run: python build.py

The add-on's name, version and description come from addon/manifest.ini. The guide NVDA
opens, addon/doc/en/readme.html, is rebuilt from addon/doc/en/readme.md when the markdown
package is installed (pip install -r requirements-dev.txt).
"""
import fnmatch
import html
import os
import re
import sys
import zipfile

import buildVars

MANIFEST = "addon/manifest.ini"
GUIDE_SOURCE = "addon/doc/en/readme.md"
GUIDE_PAGE = "addon/doc/en/readme.html"
REQUIRED_FILES = [
    MANIFEST,
    GUIDE_SOURCE,
    GUIDE_PAGE,
    "addon/globalPlugins/__init__.py",
    "addon/globalPlugins/keyboardShortcutAutocompletePro/__init__.py",
]


def read_manifest(path=MANIFEST):
    """Read the single-line `key = value` entries of the manifest."""
    values = {}
    in_multiline = False
    with open(path, encoding="utf-8") as file:
        for line in file:
            if in_multiline:
                in_multiline = '"""' not in line
                continue
            match = re.match(r"^(\w+)\s*=\s*(.*?)\s*$", line)
            if not match:
                continue
            key, value = match.groups()
            if value.startswith('"""'):
                # Skip multi-line values such as the description.
                in_multiline = value.count('"""') == 1
                continue
            values[key] = value
    return values


def check_versions(manifest):
    """Stop the build when the guides or the release tag disagree with the manifest's version."""
    version = manifest.get("version")
    problems = []
    for guide in (GUIDE_SOURCE, "README.md"):
        with open(guide, encoding="utf-8") as file:
            match = re.search(r"^\**Version:\**\s*(\S+)", file.read(), re.MULTILINE)
        found = match.group(1) if match else None
        if found != version:
            problems.append(f"{guide} gives version {found!r}, but {MANIFEST} gives {version!r}")
    # When GitHub Actions builds a release tag, the tag must match the add-on version.
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        tag = os.environ.get("GITHUB_REF_NAME", "")
        if tag.lstrip("vV") != version:
            problems.append(f"release tag {tag!r} does not match add-on version {version!r}")
    for problem in problems:
        print(f"Error: {problem}")
    return not problems


def build_guide_page():
    """Rebuild readme.html from readme.md, so the guide is written only once.

    The page's <head> and styles are kept. Without the markdown package the page is packaged as it is.
    """
    try:
        import markdown
    except ImportError:
        print(f"Note: {GUIDE_PAGE} was not rebuilt from {GUIDE_SOURCE}. To rebuild it, run: pip install markdown")
        return
    with open(GUIDE_SOURCE, encoding="utf-8") as file:
        body = markdown.markdown(file.read(), extensions=["tables"], output_format="html")
    with open(GUIDE_PAGE, encoding="utf-8", newline="") as file:
        page = file.read()
    newline = "\r\n" if "\r\n" in page else "\n"
    head = page.replace("\r\n", "\n").split("<body>")[0]
    # Web links open in a new browser tab.
    body = re.sub(r'<a href="(https?://[^"]+)">', r'<a href="\1" target="_blank">', body)
    # Markdown hides e-mail links behind character codes; write them plainly.
    body = re.sub(r'<a href="(&#[^"]+)">([^<]+)</a>',
                  lambda link: f'<a href="{html.unescape(link[1])}">{html.unescape(link[2])}</a>', body)
    # The title block, and the contact lines after the last rule, have their own styles.
    body = body.replace("<h1>", '<div class="hero">\n<h1>', 1).replace("<h2>", "</div>\n<h2>", 1)
    main, rule, footer = body.rpartition("<hr>")
    if rule:
        body = f'{main}<div class="footer">{footer}</div>'
    with open(GUIDE_PAGE, "w", encoding="utf-8", newline=newline) as file:
        file.write(f'{head}<body>\n<div class="container">\n{body}\n</div>\n</body>\n</html>\n')
    print(f"Rebuilt {GUIDE_PAGE} from {GUIDE_SOURCE}")


def _excluded(name):
    return any(fnmatch.fnmatch(name, pattern) for pattern in buildVars.excludedFiles)


def build_addon():
    """Build the package. Returns True on success."""
    missing = [path for path in REQUIRED_FILES if not os.path.exists(path)]
    for path in missing:
        print(f"Error: required file '{path}' not found")
    if missing:
        return False
    manifest = read_manifest()
    if not check_versions(manifest):
        return False
    build_guide_page()

    output_file = f"{buildVars.package_name}-{manifest['version']}.nvda-addon"
    print(f"Building {manifest['summary']} {manifest['version']}")
    print("-" * 50)
    with zipfile.ZipFile(output_file, "w", zipfile.ZIP_DEFLATED) as package:
        for root, dirs, files in os.walk("addon"):
            dirs[:] = sorted(name for name in dirs if not _excluded(name))
            for name in sorted(files):
                if _excluded(name):
                    continue
                path = os.path.join(root, name)
                arcname = os.path.relpath(path, "addon").replace(os.sep, "/")
                print(f"  Adding: {arcname}")
                package.write(path, arcname)

    size = os.path.getsize(output_file) / 1024
    print("-" * 50)
    print(f"Built {output_file} ({size:.2f} KB)")
    print(f"To install it, press Enter on {output_file} in File Explorer, or in NVDA open")
    print("Tools > Add-on Store and choose 'Install from external source', then restart NVDA.")
    return True


def main():
    # Windows consoles often cannot show every character; replace them instead of failing the build.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    sys.exit(0 if build_addon() else 1)


if __name__ == "__main__":
    main()
