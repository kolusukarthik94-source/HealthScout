"""Rebuild the universal macOS app with Apple's Xcode command-line tools."""
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[1]
    bundle = root / "HealthScout.app"
    if bundle.exists():
        raise SystemExit("HealthScout.app already exists. Move it aside before rebuilding.")
    with tempfile.TemporaryDirectory(prefix="healthscout-build-") as scratch:
        scratch = Path(scratch)
        staged = scratch / "HealthScout.app"
        contents = staged / "Contents"
        binary = contents / "MacOS" / "HealthScout"
        binary.parent.mkdir(parents=True)
        binaries = []
        sdk = subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip()
        for arch in ("arm64", "x86_64"):
            output = scratch / arch
            subprocess.run(["xcrun", "swiftc", "-swift-version", "5", "-O", "-sdk", sdk,
                            "-module-cache-path", str(scratch / "modules"),
                            "-target", f"{arch}-apple-macosx12.0", "-framework", "AppKit",
                            str(root / "scripts/macos_launcher.swift"), "-o", str(output)], check=True)
            binaries.append(str(output))
        subprocess.run(["xcrun", "lipo", "-create", *binaries, "-output", str(binary)], check=True)
        with (contents / "Info.plist").open("wb") as stream:
            plistlib.dump({"CFBundleName": "HealthScout", "CFBundleDisplayName": "HealthScout",
                          "CFBundleIdentifier": "org.healthscout.local-launcher",
                          "CFBundleExecutable": "HealthScout", "CFBundlePackageType": "APPL",
                          "CFBundleShortVersionString": "1.0", "CFBundleVersion": "1",
                          "LSMinimumSystemVersion": "12.0", "NSHighResolutionCapable": True}, stream)
        (contents / "PkgInfo").write_bytes(b"APPL????")
        subprocess.run(["codesign", "--force", "--sign", "-", str(staged)], check=True)
        shutil.copytree(staged, bundle)
    print(f"Built {bundle}")


if __name__ == "__main__":
    main()
