#!/usr/bin/env python3
import argparse
import os
import tarfile
import tempfile
import subprocess
import json
from pathlib import Path

def parse_control(text):
    meta = {}
    for line in text.splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip()] = val.strip()
    return meta

def translate_depends(dep_string):
    """
    Convert Debian Depends into Debound dependencies.
    Example:
        "libc6 (>= 2.34), libncursesw6" → ["libc6", "libncursesw6"]
    """
    if not dep_string:
        return []

    deps = []
    for part in dep_string.split(","):
        part = part.strip()
        if not part:
            continue

        # Remove version constraints: "pkg (>= 1.0)" → "pkg"
        pkg = part.split(" ")[0]
        deps.append(pkg)

    return deps

def convert_deb_to_dpk(deb_path, output_dir):
    deb_path = Path(deb_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        # Extract .deb using ar
        subprocess.run(["ar", "x", str(deb_path)], cwd=tmp, check=True)

        control_tar = next(tmp.glob("control.tar.*"))
        data_tar = next(tmp.glob("data.tar.*"))

        # Extract control metadata
        control_dir = tmp / "control"
        control_dir.mkdir()
        with tarfile.open(control_tar) as tar:
            tar.extractall(control_dir)

        control_file = control_dir / "control"
        metadata = parse_control(control_file.read_text())

        # Extract data payload
        data_dir = tmp / "data"
        data_dir.mkdir()
        with tarfile.open(data_tar) as tar:
            tar.extractall(data_dir)

        pkg_name = metadata["Package"]
        version = metadata["Version"]
        desc = metadata.get("Description", "")
        depends = translate_depends(metadata.get("Depends", ""))

        # Create .dpk tarball
        dpk_tar = output_dir / f"{pkg_name}-{version}.dpk.tar.gz"
        with tarfile.open(dpk_tar, "w:gz") as tar:
            tar.add(data_dir, arcname=".")

        # Create metadata JSON
        dpk_json = output_dir / f"{pkg_name}.json"
        dpk_json.write_text(json.dumps({
            "name": pkg_name,
            "version": version,
            "description": desc,
            "depends": depends,
            "url": "",
            "signature": ""
        }, indent=2))

        return dpk_tar, dpk_json

def main():
    parser = argparse.ArgumentParser(description="Convert .deb to .dpk")
    parser.add_argument("deb", help="Path to .deb file")
    parser.add_argument("--out", default=".", help="Output directory")
    args = parser.parse_args()

    tarball, metadata = convert_deb_to_dpk(args.deb, args.out)
    print(f"Created: {tarball}")
    print(f"Metadata: {metadata}")

if __name__ == "__main__":
    main()
