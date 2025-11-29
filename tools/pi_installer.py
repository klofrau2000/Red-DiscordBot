#!/usr/bin/env python3
"""
Interactive installer tailored for Raspberry Pi hosts.

This script automates the Raspberry Pi OS steps documented in the project
installation guide by:
- Installing system dependencies needed for Red and Lavalink.
- Creating a Python virtual environment and installing Red.
- Creating a Red instance non-interactively.
- Prompting for Discord, YouTube and Spotify credentials.
- Generating an invite link for the configured bot application.

It leaves a ``pi_install_notes.txt`` file with the commands you need to run
inside Red to finish configuring the Audio cog with your API keys.
"""

from __future__ import annotations

import argparse
import getpass
import os
import platform
import shutil
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List
from urllib.parse import urlencode

APT_PACKAGES = [
    "python3",
    "python3-dev",
    "python3-venv",
    "git",
    "openjdk-17-jre-headless",
    "build-essential",
    "nano",
]
DEFAULT_SCOPES = "bot applications.commands"
DEFAULT_PERMISSIONS = 8


@dataclass
class Credentials:
    discord_token: str
    discord_app_id: str
    owner_id: str
    prefix: str
    youtube_api_key: str
    spotify_client_id: str
    spotify_client_secret: str


@dataclass
class InstallerConfig:
    venv_path: Path
    instance_name: str
    data_path: Path
    backend: str
    python_bin: Path
    skip_system: bool


class InstallerError(RuntimeError):
    """Raised when a step of the installation fails."""


def prompt_bool(message: str, default: bool = True) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    answer = input(f"{message} {suffix} ").strip().lower()
    if not answer:
        return default
    return answer in {"y", "yes"}


def prompt_value(message: str, *, secret: bool = False, allow_empty: bool = False) -> str:
    prompt_func = getpass.getpass if secret else input
    while True:
        value = prompt_func(message).strip()
        if value or allow_empty:
            return value
        print("A value is required.")


def find_python() -> Path:
    candidates = ["python3.11", "python3.10", "python3.9", sys.executable]
    for candidate in candidates:
        executable = shutil.which(candidate)
        if executable:
            return Path(executable)
    raise InstallerError("Kein passender Python-Interpreter gefunden.")


def ensure_raspberry_pi() -> None:
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system != "linux" or not any(part in machine for part in ("arm", "aarch64")):
        raise InstallerError(
            "Dieses Skript ist für Raspberry Pi OS auf ARM ausgelegt. "
            f"Gefunden: System={system}, Architektur={machine}."
        )


def run_command(cmd: Iterable[str], *, env: dict | None = None, cwd: Path | None = None) -> None:
    command_list: List[str] = list(cmd)
    print(f"\n→ {' '.join(command_list)}")
    result = subprocess.run(command_list, env=env, cwd=cwd, check=False)
    if result.returncode != 0:
        raise InstallerError(f"Befehl fehlgeschlagen: {' '.join(command_list)}")


def install_system_packages(packages: List[str]) -> None:
    if not prompt_bool("Systempakete mit apt installieren? (sudo erforderlich)"):
        print("Überspringe apt-Installation auf Wunsch des Nutzers.")
        return
    run_command(["sudo", "apt", "update"])
    run_command(["sudo", "apt", "-y", "install", *packages])


def create_venv(python_bin: Path, venv_path: Path) -> Path:
    run_command([str(python_bin), "-m", "venv", str(venv_path)])
    bin_dir = "Scripts" if platform.system().lower() == "windows" else "bin"
    python_path = venv_path / bin_dir / "python"
    if not python_path.exists():
        raise InstallerError("Virtuelle Umgebung konnte nicht erstellt werden.")
    return python_path


def install_red(python_bin: Path, *, postgres: bool = False) -> None:
    run_command([str(python_bin), "-m", "pip", "install", "-U", "pip", "wheel"])
    package = "Red-DiscordBot[postgres]" if postgres else "Red-DiscordBot"
    run_command([str(python_bin), "-m", "pip", "install", "-U", package])


def setup_instance(python_bin: Path, config: InstallerConfig) -> None:
    args = [
        str(python_bin),
        "-m",
        "redbot.setup",
        "--no-prompt",
        "--instance-name",
        config.instance_name,
        "--data-path",
        str(config.data_path),
        "--backend",
        config.backend,
    ]
    if config.backend == "postgres":
        print(
            "PostgreSQL erfordert zusätzliche Konfiguration. "
            "Stelle sicher, dass die Verbindungsdaten in redbot-setup hinterlegt sind."
        )
    run_command(args)


def configure_instance(python_bin: Path, config: InstallerConfig, creds: Credentials) -> None:
    args = [
        str(python_bin),
        "-m",
        "redbot",
        "--no-prompt",
        "--token",
        creds.discord_token,
        "--prefix",
        creds.prefix,
        "--dry-run",
    ]
    if creds.owner_id:
        args.extend(["--owner", creds.owner_id])
    args.append(config.instance_name)
    run_command(args)


def render_invite_url(app_id: str, permissions: int, scopes: str = DEFAULT_SCOPES) -> str:
    query = urlencode({
        "client_id": app_id,
        "scope": scopes,
        "permissions": permissions,
    })
    return f"https://discord.com/oauth2/authorize?{query}"


def write_notes(notes_path: Path, config: InstallerConfig, creds: Credentials, invite_url: str) -> None:
    content = textwrap.dedent(
        f"""
        Red auf Raspberry Pi eingerichtet.

        Instanzname: {config.instance_name}
        Datenpfad: {config.data_path}
        Virtuelle Umgebung: {config.venv_path}

        Lade die virtuelle Umgebung mit:
          source {config.venv_path}/bin/activate

        Starte die Instanz anschließend mit:
          redbot {config.instance_name}

        Führe im Bot (nachdem er läuft) folgende Befehle aus, um Spotify/YouTube zu konfigurieren:
          [p]audioset youtubeapi {creds.youtube_api_key}
          [p]audioset spotifyapi {creds.spotify_client_id} {creds.spotify_client_secret}

        Discord-Einladungslink:
          {invite_url}
        """
    ).strip()
    notes_path.write_text(content + "\n", encoding="utf-8")
    os.chmod(notes_path, 0o600)
    print(f"Hinweise gespeichert in: {notes_path}")


def collect_credentials() -> Credentials:
    print("\nBitte gib die Discord-Daten deiner Anwendung ein.")
    discord_app_id = prompt_value("Discord Client ID (Application ID): ")
    discord_token = prompt_value("Bot Token: ", secret=True)
    owner_id = prompt_value("Owner-ID (optional, Enter zum Überspringen): ", allow_empty=True)
    prefix = prompt_value("Prefix (z. B. ! oder .): ")

    print("\nYouTube API-Schlüssel für die Audio-Cog Konfiguration angeben.")
    youtube_api_key = prompt_value("YouTube API Key: ")

    print("\nSpotify API-Zugangsdaten eingeben (von developer.spotify.com).")
    spotify_client_id = prompt_value("Spotify Client ID: ")
    spotify_client_secret = prompt_value("Spotify Client Secret: ", secret=True)

    return Credentials(
        discord_token=discord_token,
        discord_app_id=discord_app_id,
        owner_id=owner_id,
        prefix=prefix,
        youtube_api_key=youtube_api_key,
        spotify_client_id=spotify_client_id,
        spotify_client_secret=spotify_client_secret,
    )


def build_config(args: argparse.Namespace, python_bin: Path) -> InstallerConfig:
    instance_name = args.instance or prompt_value("Name der Red-Instanz: ")
    data_path = args.data_path
    if data_path is None:
        default_data = Path.home() / ".local" / "share" / "Red-DiscordBot" / "data" / instance_name
        data_path_str = prompt_value(
            f"Datenpfad für {instance_name} (Enter für {default_data}): ", allow_empty=True
        )
        data_path = default_data if not data_path_str else Path(data_path_str).expanduser()
    backend = "postgres" if args.postgres else "json"
    return InstallerConfig(
        venv_path=args.venv_path.expanduser(),
        instance_name=instance_name,
        data_path=data_path.expanduser(),
        backend=backend,
        python_bin=python_bin,
        skip_system=args.skip_system,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Installer für Red-DiscordBot auf Raspberry Pi")
    parser.add_argument("--venv-path", type=Path, default=Path.home() / "redenv", help="Pfad für die virtuelle Umgebung")
    parser.add_argument("--instance", type=str, default="", help="Name der Red-Instanz")
    parser.add_argument("--data-path", type=Path, help="Datenpfad der Instanz")
    parser.add_argument("--postgres", action="store_true", help="Red mit PostgreSQL-Unterstützung installieren")
    parser.add_argument("--skip-system", action="store_true", help="Überspringt apt update/install")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ensure_raspberry_pi()
    python_bin = find_python()
    config = build_config(args, python_bin)

    if not config.skip_system:
        install_system_packages(APT_PACKAGES)

    venv_python = create_venv(python_bin, config.venv_path)
    install_red(venv_python, postgres=args.postgres)
    setup_instance(venv_python, config)

    creds = collect_credentials()
    configure_instance(venv_python, config, creds)

    invite_permissions = prompt_value(
        f"OAuth2 Permissions-Wert (Enter für {DEFAULT_PERMISSIONS}): ", allow_empty=True
    )
    permissions_int = DEFAULT_PERMISSIONS if not invite_permissions else int(invite_permissions)
    invite_url = render_invite_url(creds.discord_app_id, permissions_int, DEFAULT_SCOPES)

    notes_path = Path.cwd() / "pi_install_notes.txt"
    write_notes(notes_path, config, creds, invite_url)

    print("\nInstallation abgeschlossen. Folge den Hinweisen in pi_install_notes.txt.")
    print(f"Einladungslink: {invite_url}")


if __name__ == "__main__":
    try:
        main()
    except InstallerError as exc:
        print(f"FEHLER: {exc}")
        sys.exit(1)
