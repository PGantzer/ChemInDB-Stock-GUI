"""
Download the pinned front-end libraries into the package's static folder:
npm packages into static/vendor, Ketcher's standalone build into static/standalone.

"""
import io
import shutil
import tarfile
import zipfile
import urllib.request
from pathlib import Path

VENDOR = Path(__file__).resolve().parent.parent / 'wui' / 'static' / 'vendor'

LIBRARIES = {
    'bootstrap': ('5.3.9', ['dist/css/bootstrap.min.css', 'dist/css/bootstrap.min.css.map',
                            'dist/js/bootstrap.bundle.min.js', 'dist/js/bootstrap.bundle.min.js.map']),
    'bootstrap5-toggle': ('5.5.1', ['css/bootstrap5-toggle.min.css', 'js/bootstrap5-toggle.ecmas.min.js']),
    'ag-grid-community': ('37.0.0', ['dist/ag-grid-community.min.js']),
}

# Ketcher's ready-to-serve build, from its GitHub releases (the npm package ketcher-standalone is only a library)
KETCHER_VERSION = '3.21.0'
KETCHER_DIR = VENDOR.parent / 'standalone'   # served as static/standalone/index.html
KETCHER_SKIP = ('duo', 'closable', 'popup', 'iframe')   # other page variants and their bundles, unused (~23 MB)


def fetch(name: str, version: str, files: list[str]) -> None:
    url = f'https://registry.npmjs.org/{name}/-/{name}-{version}.tgz'
    with urllib.request.urlopen(url) as response:
        archive = tarfile.open(fileobj=io.BytesIO(response.read()), mode='r:gz')
    target = VENDOR / name
    shutil.rmtree(target, ignore_errors=True)   # no files left over from an older version
    for file in files:
        member = archive.extractfile(f'package/{file}')
        if member is None:
            raise FileNotFoundError(f'{file} is not in {name} {version}')
        dest = target / Path(file).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(member.read())
    (target / 'VERSION').write_text(version + '\n')
    print(f'{name} {version}: {len(files)} files')


def fetch_ketcher(version: str) -> None:
    url = f'https://github.com/epam/ketcher/releases/download/v{version}/ketcher-standalone-{version}.zip'
    with urllib.request.urlopen(url) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    shutil.rmtree(KETCHER_DIR, ignore_errors=True)
    names = [n for n in archive.namelist() if not Path(n).name.startswith(KETCHER_SKIP)]
    archive.extractall(KETCHER_DIR, members=names)
    (KETCHER_DIR / 'VERSION').write_text(version + '\n')
    print(f'ketcher {version}: {len(names)} files')


if __name__ == '__main__':
    for name, (version, files) in LIBRARIES.items():
        fetch(name, version, files)
    fetch_ketcher(KETCHER_VERSION)