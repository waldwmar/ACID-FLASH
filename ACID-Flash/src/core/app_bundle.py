"""Build a device-specific APK set from an Android App Bundle with bundletool."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path


_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class AppBundleError(RuntimeError):
    """The AAB, bundletool, target device or build operation is invalid."""


class AppBundleManager:
    def __init__(self, adb_path: str | None = None, java_path: str | None = None, runner=None) -> None:
        self.adb_path = adb_path
        self.java_path = java_path
        self._runner = runner or subprocess.run

    def _adb(self) -> str:
        path = Path(self.adb_path).expanduser() if self.adb_path else None
        if path and path.is_file():
            return str(path.resolve())
        found = shutil.which("adb")
        if found:
            return str(Path(found).resolve())
        raise AppBundleError("ADB nebylo nalezeno. Nainstaluj Android SDK Platform-Tools.")

    def _java(self) -> str:
        path = Path(self.java_path).expanduser() if self.java_path else None
        if path and path.is_file():
            return str(path.resolve())
        found = shutil.which("java")
        if found:
            return str(Path(found).resolve())
        raise AppBundleError("Java nebyla nalezena. Nainstaluj kompatibilní JDK/JRE pro bundletool.")

    @staticmethod
    def _validate_jar(source: str | Path) -> Path:
        jar = Path(source).expanduser()
        if not jar.is_file() or jar.suffix.casefold() != ".jar" or jar.stat().st_size <= 0:
            raise AppBundleError("Vyber platný bundletool-all.jar.")
        try:
            with zipfile.ZipFile(jar, "r") as archive:
                names = set(archive.namelist())
                if "META-INF/MANIFEST.MF" not in names or not any(name.endswith(".class") for name in names):
                    raise AppBundleError("JAR nemá manifest nebo Java třídy; nejde o spustitelný bundletool JAR.")
        except zipfile.BadZipFile as exc:
            raise AppBundleError("Bundletool JAR není platný ZIP/Java archiv.") from exc
        return jar.resolve()

    @staticmethod
    def inspect_aab(source: str | Path) -> Path:
        aab = Path(source).expanduser()
        if not aab.is_file() or aab.suffix.casefold() != ".aab" or aab.stat().st_size <= 0:
            raise AppBundleError("Vyber existující neprázdný soubor .aab.")
        if aab.stat().st_size > 8 * 1024**3:
            raise AppBundleError("Android App Bundle překračuje limit 8 GiB.")
        try:
            with zipfile.ZipFile(aab, "r") as archive:
                names = set(archive.namelist())
                if "BundleConfig.pb" not in names or "base/manifest/AndroidManifest.xml" not in names:
                    raise AppBundleError("Soubor neobsahuje BundleConfig.pb a base/manifest/AndroidManifest.xml; nejde o standardní AAB.")
                bad = archive.testzip()
                if bad:
                    raise AppBundleError(f"AAB obsahuje poškozenou položku: {bad}")
        except zipfile.BadZipFile as exc:
            raise AppBundleError("AAB není platný ZIP archiv.") from exc
        return aab.resolve()

    def build_for_device(self, serial: str, aab_path: str | Path, output_path: str | Path,
                         bundletool_jar: str | Path, overwrite: bool = False,
                         timeout: int = 1800) -> Path:
        device = str(serial or "").strip()
        if not _SERIAL_RE.fullmatch(device):
            raise AppBundleError("Neplatné sériové číslo cílového ADB zařízení.")
        aab = self.inspect_aab(aab_path)
        jar = self._validate_jar(bundletool_jar)
        output = Path(output_path).expanduser().resolve()
        if output.suffix.casefold() != ".apks":
            raise AppBundleError("Výstupní soubor musí mít příponu .apks.")
        if not output.parent.is_dir():
            raise AppBundleError("Výstupní složka neexistuje.")
        if output.exists() and not overwrite:
            raise AppBundleError("Výstupní APK set už existuje; nejprve zvol jiné jméno nebo potvrď přepsání.")
        adb = self._adb()
        try:
            state = self._runner([adb, "-s", device, "get-state"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise AppBundleError(f"Nelze ověřit cílové zařízení: {exc}") from exc
        if state.returncode != 0 or (state.stdout or "").strip() != "device":
            raise AppBundleError("Cílové zařízení není autorizované a online v ADB.")
        command = [
            self._java(), "-jar", str(jar), "build-apks",
            f"--bundle={aab}", f"--output={output}", "--connected-device",
            f"--device-id={device}", f"--adb={adb}",
        ]
        if overwrite:
            command.append("--overwrite")
        try:
            result = self._runner(command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise AppBundleError(f"Vytvoření APK setu překročilo časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise AppBundleError(f"Bundletool nelze spustit: {exc}") from exc
        details = "\n".join(x.strip() for x in (result.stdout or "", result.stderr or "") if x.strip())
        if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
            output.unlink(missing_ok=True)
            raise AppBundleError(details or "Bundletool nevytvořil výstupní APK set.")
        try:
            with zipfile.ZipFile(output, "r") as archive:
                names = set(archive.namelist())
                if "toc.pb" not in names or not any(name.endswith(".apk") for name in names):
                    raise AppBundleError("Výstup bundletool nemá toc.pb nebo žádné APK soubory.")
                bad = archive.testzip()
                if bad:
                    raise AppBundleError(f"Vytvořený APK set je poškozený: {bad}")
        except (OSError, zipfile.BadZipFile) as exc:
            output.unlink(missing_ok=True)
            raise AppBundleError("Vytvořený APK set není platný ZIP archiv.") from exc
        return output
