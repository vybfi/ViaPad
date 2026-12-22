#!/usr/bin/env python3
"""Portable standalone compiler for the ViaPad addon DEX.

Only self-authored Java under ./bootstrap and ./src is compiled. No signing,
packaging, third-party inputs, private paths, environment dumps, or key material
are embedded. Output goes to ./build/addon/classes.dex.

Typical use:
    python3 tools/build_addon.py \
        --java-home /path/to/jdk \
        --android-sdk-root /path/to/android-sdk

The defaults follow compile/build.ps1: javac -source 8 -target 8 with
-platforms/android-35/android.jar as bootclasspath, then d8 --min-api 21 from
-build-tools/35.0.0.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def parse_args():
    script = Path(__file__).resolve()
    default_root = script.parents[1]

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=default_root,
                        help="stage project root (default: parent of tools/)")
    parser.add_argument("--src", type=Path, default=None,
                        help="self-authored src directory (default: PROJECT_ROOT/src)")
    parser.add_argument("--bootstrap", type=Path, default=None,
                        help="self-authored bootstrap directory (default: PROJECT_ROOT/bootstrap)")
    parser.add_argument("--out", type=Path, default=None,
                        help="output directory (default: PROJECT_ROOT/build/addon)")

    parser.add_argument("--javac", type=Path, default=None,
                        help="javac executable; overrides JAVA_HOME")
    parser.add_argument("--java-home", type=Path, default=None,
                        help="JDK home; falls back to JAVA_HOME")
    parser.add_argument("--android-sdk-root", "--android-home", dest="android_sdk_root",
                        type=Path, default=None,
                        help="Android SDK root; falls back to ANDROID_SDK_ROOT then ANDROID_HOME")
    parser.add_argument("--android-jar", type=Path, default=None,
                        help="android.jar override")
    parser.add_argument("--d8", type=Path, default=None,
                        help="d8 executable override")
    parser.add_argument("--platform", default="android-35",
                        help="platform directory name (default: android-35)")
    parser.add_argument("--build-tools", default="35.0.0",
                        help="build-tools directory name (default: 35.0.0)")
    parser.add_argument("--source-level", default="8", help="javac -source (default: 8)")
    parser.add_argument("--target-level", default="8", help="javac -target (default: 8)")
    parser.add_argument("--min-api", default="21", help="d8 --min-api (default: 21)")
    return parser.parse_args()


def die(message):
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(2)


def resolve_javac(args):
    if args.javac:
        return args.javac
    java_home = args.java_home
    if java_home is None and os.environ.get("JAVA_HOME"):
        java_home = Path(os.environ["JAVA_HOME"])
    if java_home:
        name = "javac.exe" if os.name == "nt" else "javac"
        return java_home / "bin" / name
    found = shutil.which("javac")
    return Path(found) if found else None


def resolve_sdk(args):
    sdk = args.android_sdk_root
    if sdk is None and os.environ.get("ANDROID_SDK_ROOT"):
        sdk = Path(os.environ["ANDROID_SDK_ROOT"])
    if sdk is None and os.environ.get("ANDROID_HOME"):
        sdk = Path(os.environ["ANDROID_HOME"])
    return sdk


def collect_java(directory):
    if not directory.exists():
        return []
    return sorted(path for path in directory.rglob("*.java")
                  if path.is_file() and not path.is_symlink())


def main():
    args = parse_args()
    project_root = args.project_root.resolve()
    src_dir = (args.src or project_root / "src").resolve()
    bootstrap_dir = (args.bootstrap or project_root / "bootstrap").resolve()
    out_dir = (args.out or project_root / "build" / "addon").resolve()

    javac = resolve_javac(args)
    if javac is None or not javac.exists():
        die("javac not found; pass --javac or --java-home")

    sdk = resolve_sdk(args)
    if args.android_jar:
        android_jar = args.android_jar.resolve()
    else:
        if sdk is None:
            die("Android SDK not found; pass --android-sdk-root or --android-home")
        android_jar = (sdk / "platforms" / args.platform / "android.jar").resolve()
    if not android_jar.exists():
        die("android.jar not found: " + str(android_jar))

    if args.d8:
        d8 = args.d8.resolve()
    else:
        if sdk is None:
            die("Android SDK not found; pass --android-sdk-root or --android-home")
        name = "d8.bat" if os.name == "nt" else "d8"
        d8 = (sdk / "build-tools" / args.build_tools / name).resolve()
    if not d8.exists():
        die("d8 not found: " + str(d8))

    sources = collect_java(bootstrap_dir) + collect_java(src_dir)
    if not sources:
        die("no self-authored .java files under bootstrap/ or src/")
    for source in sources:
        if "third-party" in source.parts or "third_party" in source.parts:
            die("third-party source refused: " + source.name)

    out_dir.mkdir(parents=True, exist_ok=True)
    dex_path = out_dir / "classes.dex"
    if dex_path.exists():
        dex_path.unlink()

    with tempfile.TemporaryDirectory(prefix=".build_addon-", dir=str(out_dir.parent)) as tmp:
        classes_dir = Path(tmp) / "classes"
        classes_dir.mkdir(parents=True, exist_ok=True)

        javac_cmd = [
            str(javac),
            "-source", args.source_level,
            "-target", args.target_level,
            "-bootclasspath", str(android_jar),
            "-encoding", "UTF-8",
            "-d", str(classes_dir),
        ] + [str(path) for path in sources]
        print("JAVAC sources=%d" % len(sources))
        javac_run = subprocess.run(javac_cmd, cwd=str(project_root), check=False)
        if javac_run.returncode != 0:
            die("javac failed with exit %d" % javac_run.returncode)

        class_files = collect_java_classes(classes_dir)
        if not class_files:
            die("javac produced no .class files")

        d8_cmd = [
            str(d8),
            "--min-api", args.min_api,
            "--lib", str(android_jar),
            "--output", str(out_dir),
        ] + [str(path) for path in class_files]
        print("D8 classes=%d" % len(class_files))
        d8_run = subprocess.run(d8_cmd, cwd=str(project_root), check=False)
        if d8_run.returncode != 0:
            die("d8 failed with exit %d" % d8_run.returncode)

    if not dex_path.exists():
        die("d8 did not produce classes.dex")
    rel = dex_path.relative_to(project_root) if dex_path.is_relative_to(project_root) else dex_path
    print("BUILD_OK path=%s bytes=%d sources=%d classes=%d"
          % (rel, dex_path.stat().st_size, len(sources), len(class_files)))


def collect_java_classes(directory):
    return sorted(path for path in directory.rglob("*.class")
                  if path.is_file() and not path.is_symlink())


if __name__ == "__main__":
    main()
