# Manuelle Einrichtung

*[English version](manual-setup.en.md)*

Diese Seite wird nur gebraucht, wenn `setup-host.sh` fehlschlägt oder eine Installation von Hand gewünscht ist; sonst gilt das [README](../README.de.md#rootless-docker-einrichten).

Diese Befehle bewirken dasselbe wie das Skript. Sie helfen, wenn es sich nicht
ausführen lässt, und zeigen, was es ändert.

```
# Rootful-Docker zuerst maskieren, damit die Installation ihn nicht startet.
sudo systemctl mask docker.service docker.socket containerd.service

sudo apt-get update
sudo apt-get install --no-install-recommends docker.io docker-compose-v2 \
     docker-buildx rootlesskit slirp4netns uidmap gitleaks

# Dieses Kernelmodul brauchen Dockers Firewall-Regeln, auch nach einem Neustart.
echo nf_tables | sudo tee /etc/modules-load.d/lampenladen.conf
sudo modprobe nf_tables

# Dienste des Benutzers laufen nach der Abmeldung weiter.
sudo loginctl enable-linger "$(id -un)"

# slirp4netns als Netzwerk- UND Porttreiber nutzen. Der Standard-Porttreiber
# verbirgt die echte Client-Adresse, die ACL und X-Forwarded-For-Behandlung brauchen.
mkdir -p ~/.config/systemd/user/docker.service.d
cat > ~/.config/systemd/user/docker.service.d/override.conf <<'EOF'
[Service]
Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_NET=slirp4netns"
Environment="DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER=slirp4netns"
EOF

# Benutzerdienst anlegen und starten. Unter Ubuntu endet das mit dem Fehler
# "/usr/share/docker.io/contrib/docker: not found". Das ist zu erwarten: Das
# Werkzeug sucht den docker-Befehl am falschen Ort. Den Rest erledigt der
# nächste Block.
PATH=/usr/share/docker.io/contrib:$PATH dockerd-rootless-setuptool.sh install

# Dienst aktivieren und den docker-Befehl darauf ausrichten.
systemctl --user daemon-reload
systemctl --user enable docker
systemctl --user restart docker
docker context create rootless --docker "host=unix:///run/user/$(id -u)/docker.sock"
docker context use rootless
docker info | grep -i rootless           # sollte "rootless" ausgeben
```
