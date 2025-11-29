.. _install-raspberry-pi-os-12:

=============================================
Installing Red on Raspberry Pi OS 12 Bookworm
=============================================

.. include:: _includes/supported-arch-aarch64+armv7l.rst

.. note::

    This guide can only be used with Raspberry Pi OS 12 Bookworm,
    it will not work with any older (e.g. Raspberry Pi OS 11 Bullseye)
    or newer (e.g. Raspberry Pi OS 13 Trixie) releases.
    You can check your version of Raspberry Pi OS by running:

    .. prompt:: bash

        lsb_release -a

.. include:: _includes/linux-preamble.rst

-------------------------------
Installing the pre-requirements
-------------------------------

Raspberry Pi OS "Bookworm" has all required packages available in official repositories. Install them
with apt:

.. prompt:: bash

    sudo apt update
    sudo apt -y install python3 python3-dev python3-venv git openjdk-17-jre-headless build-essential nano

.. Include common instructions:

.. include:: _includes/create-env-with-venv3.11.rst

.. include:: _includes/install-and-setup-red-unix.rst

---------------------------
Geführte Installation (Skript)
---------------------------

Alternativ kannst du das Skript ``tools/pi_installer.py`` aus dem Projekt
verwenden. Es führt die oben beschriebenen Schritte automatisiert auf einem
Raspberry Pi aus, fragt benötigte Zugangsdaten (z. B. Bot-Token, YouTube- und
Spotify-API-Schlüssel) ab und erstellt einen fertigen Invite-Link für deine
Discord-Anwendung.

.. prompt:: bash

    python tools/pi_installer.py

Das Skript legt eine Datei ``pi_install_notes.txt`` im aktuellen Verzeichnis
an, in der die ausgeführten Schritte und die weiteren Audio-Konfigurations-
Befehle aufgeführt sind.
