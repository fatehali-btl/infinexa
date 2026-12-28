"""Builds the program for Windows and proves that the result works: python scripts/package.py

The results are the program in dist/Infinexa and the installer dist/Infinexa-Setup.exe, which contains exactly that program. All names come
from src/infinexa/brand.json. n8n is not part of it. Its licence does not allow that.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from importlib import metadata
from pathlib import Path

import quiet

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from infinexa import __version__, brand
from infinexa.persistence.database import MIGRATIONS

NAME = brand.EXECUTABLE
RESOURCE = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable('040904B0', [
{company}      StringStruct('FileDescription', '{description}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{internal}'),
      StringStruct('OriginalFilename', '{internal}.exe'),
      StringStruct('ProductName', '{product}'),
      StringStruct('ProductVersion', '{version}'),
    ])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])]),
  ],
)
"""


def resource(internal: str, description: str) -> str:
    numbers = tuple(([int(n) for n in __version__.split('.')] + [0] * 4)[:4])
    company = f"      StringStruct('CompanyName', '{brand.PUBLISHER}'),\n" if brand.PUBLISHER else ''
    return RESOURCE.format(numbers=numbers, version=__version__, company=company, internal=internal, description=description, product=brand.NAME)


def licences() -> str:
    """What the package contains of others, with their own licence texts."""
    needed = [line.split('==')[0].strip() for line in (ROOT / 'requirements/runtime.txt').read_text(encoding='utf-8').splitlines() if '==' in line]
    parts = ['Libraries in this program and their licences.\nPySide6 and Qt are used under the LGPL version 3. Their files are separate and can be replaced.\n']
    for name in needed:
        try:
            found = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue  # For another system.
        kind = found.metadata.get('License-Expression') or found.metadata.get('License') or ''
        parts.append(f'\n{"=" * 70}\n{found.metadata["Name"]} {found.version}  {kind.splitlines()[0][:120] if kind else ""}\n')
        for file in found.files or []:
            if any(word in Path(str(file)).name.upper() for word in ('LICENSE', 'LICENCE', 'COPYING', 'NOTICE')):
                place = Path(str(found.locate_file(file)))
                if place.is_file():
                    parts.append(place.read_text(encoding='utf-8', errors='replace'))
    parts.append('\n' + '=' * 70 + '\nLibraries of the interface\n\n' + (ROOT / 'web/dist/licences.md').read_text(encoding='utf-8'))
    return '\n'.join(parts)


def build(work: Path) -> Path:
    subprocess.run([shutil.which('npm') or 'npm', 'run', 'build'], cwd=ROOT / 'web', check=True)
    (work / 'version.txt').write_text(resource(NAME, brand.NAME), encoding='utf-8')
    (work / 'start.py').write_text('import sys\nfrom infinexa.__main__ import main\nsys.exit(main())\n', encoding='utf-8')
    assets = ROOT / 'src/infinexa/ui/toolkit/assets'
    flags = ['--icon', str(ROOT / 'packaging' / brand.ICON), '--version-file', str(work / 'version.txt'), '--paths', str(ROOT / 'src')]
    flags += ['--add-data', f'{assets};infinexa/ui/toolkit/assets', '--collect-submodules', 'infinexa']
    flags += ['--add-data', f'{ROOT / "web/dist"};infinexa/server/interface']
    flags += ['--add-data', f'{ROOT / "src/infinexa/extensions/samples"};infinexa/extensions/samples']
    flags += ['--add-data', f'{ROOT / "src/infinexa/brand.json"};infinexa']
    # LangChain loads modules by name and reads the versions of its parts.
    for name in ('langchain_core', 'langgraph', 'ormsgpack', 'xxhash'):
        flags += ['--collect-submodules', name]
    for name in ('langchain-core', 'langsmith', 'pydantic', 'langgraph', 'langgraph-checkpoint', 'anthropic', 'opentelemetry-api'):
        flags += ['--copy-metadata', name]
    # win32cred needs it for dates, but only says so when an entry is read.
    flags += ['--hidden-import', 'win32timezone']
    for name in ('langsmith.sandbox', 'tkinter', 'pytest'):
        flags += ['--exclude-module', name]
    subprocess.run(
        [sys.executable, '-m', 'PyInstaller', '--windowed', '--onedir', '--noconfirm', '--log-level', 'WARN', '--name', NAME,
         '--workpath', str(work / 'build'), '--specpath', str(work), '--distpath', str(work / 'dist'), *flags, str(work / 'start.py')],
        check=True,
        # PyInstaller looks for the modules of a package in a process of its own, which knows only this.
        env={**os.environ, 'PYTHONPATH': str(ROOT / 'src')},
    )  # fmt: skip
    made = work / 'dist' / NAME
    (made / 'LICENCES.txt').write_text(licences(), encoding='utf-8')
    shutil.copyfile(ROOT / 'README.md', made / 'README.md')
    shutil.copyfile(ROOT / 'packaging/install.ps1', made / 'install.ps1')
    # Which data this build can open. Going back to it from a newer one needs to know that.
    (made / 'DATA.txt').write_text(f'{len(MIGRATIONS)}\n', encoding='utf-8')
    # Two builds of one version are told apart by this. The installer needs it to keep the build before, and a person to see which one runs.
    content = sorted((f.relative_to(made).as_posix(), hashlib.sha256(f.read_bytes()).hexdigest()) for f in made.rglob('*') if f.is_file())
    (made / 'BUILD.txt').write_text(hashlib.sha256(repr(content).encode()).hexdigest()[:12] + '\n', encoding='utf-8')
    # The installer compares its copy with this, so that half a program is never put into use.
    listed = sorted(f for f in made.rglob('*') if f.is_file())
    (made / 'FILES.txt').write_text(''.join(f'{f.stat().st_size}\t{f.relative_to(made)}\n' for f in listed), encoding='utf-8')
    return made


def installer(made: Path, work: Path) -> Path:
    """One file that carries the program and installs it. It is a small program of its own, without any library."""
    shutil.make_archive(str(work / 'program'), 'zip', made)
    (work / 'setup.txt').write_text(resource(brand.INSTALLER, f'{brand.NAME} Setup'), encoding='utf-8')
    flags = ['--icon', str(ROOT / 'packaging' / brand.ICON), '--version-file', str(work / 'setup.txt')]
    flags += ['--add-data', f'{work / "program.zip"};.', '--add-data', f'{ROOT / "src/infinexa/brand.json"};.', '--exclude-module', 'tkinter']
    subprocess.run(
        [sys.executable, '-m', 'PyInstaller', '--windowed', '--onefile', '--noconfirm', '--log-level', 'WARN', '--name', brand.INSTALLER,
         '--workpath', str(work / 'setup'), '--specpath', str(work), '--distpath', str(work / 'dist'), *flags, str(ROOT / 'packaging/setup.py')],
        check=True,
    )  # fmt: skip
    return work / 'dist' / f'{brand.INSTALLER}.exe'


def prove(program: Path, work: Path) -> dict:
    """Use the packaged program itself, away from this project and its Python."""
    folder = work / 'proof'
    env = {'SYSTEMROOT': 'C:\\Windows', 'PATH': 'C:\\Windows\\System32;C:\\Windows', 'TEMP': str(work), 'TMP': str(work), 'QT_QPA_FONTDIR': 'C:/Windows/Fonts'}
    env |= {k: os.environ[k] for k in (quiet.INSIDE, 'LOCALAPPDATA', 'APPDATA', 'USERPROFILE', 'USERNAME') if k in os.environ}
    done = subprocess.run([str(program), '--self-check', str(folder)], cwd=work, env=env, timeout=240, check=False)
    report = json.loads((folder / 'report.json').read_text(encoding='utf-8'))
    if done.returncode or not report['ok']:
        raise SystemExit('The packaged program does not work:\n' + json.dumps(report, indent=2, ensure_ascii=False))
    return report


def move(source: Path, target: Path) -> None:
    """A virus scanner may still read files that were copied a moment ago. Windows refuses to move them until it is done."""
    for attempt in range(60):
        try:
            source.rename(target)
            return
        except PermissionError:
            if attempt == 59:
                raise
            time.sleep(0.5)


def main() -> None:
    target = ROOT / 'dist' / NAME
    (ROOT / '.work').mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='package-', dir=ROOT / '.work', ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        made = build(work)
        report = prove(made / f'{NAME}.exe', work)
        setup = installer(made, work)
        # The earlier build is replaced only after the new one has proved itself.
        # Copied beside it first and then renamed, so that the folder of the program is never half there.
        fresh, old = target.with_name(NAME + '-new'), target.with_name(NAME + '-old')
        shutil.rmtree(fresh, ignore_errors=True)
        shutil.rmtree(old, ignore_errors=True)
        target.parent.mkdir(exist_ok=True)
        shutil.copytree(made, fresh)
        try:
            if target.exists():
                move(target, old)
        except PermissionError:
            # Somebody uses the earlier build. It is not ended for this: the new one stays beside it, and build.json names it.
            target = fresh
        else:
            try:
                move(fresh, target)
            except OSError:
                if old.exists():
                    move(old, target)  # The earlier build stays in place.
                raise
            shutil.rmtree(old, ignore_errors=True)
        setup = shutil.copyfile(setup, target.parent / 'setup.tmp').replace(target.parent / setup.name)
    program = target / f'{NAME}.exe'
    size = sum(f.stat().st_size for f in target.rglob('*') if f.is_file())
    code = hashlib.sha256(program.read_bytes()).hexdigest()
    whole = hashlib.sha256(setup.read_bytes()).hexdigest()
    summary = {
        'version': __version__,
        'build': (target / 'BUILD.txt').read_text(encoding='utf-8').strip(),
        'program': str(program),
        'sha256': code,
        'installer': str(setup),
        'installer sha256': whole,
        'megabytes': round(size / 1e6, 1),
        'proof': report,
    }
    (ROOT / 'dist' / 'build.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    quiet.ensure()
    main()
