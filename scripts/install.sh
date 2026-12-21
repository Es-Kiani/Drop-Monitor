#!/usr/bin/env bash
# Drop-Monitor installer for Linux desktops.
#
# Detects the distribution, installs the system-level dependencies
# (Python + PyGObject + GTK3 + psutil), and optionally installs the
# desktop launcher and the "start on login" autostart entry.
#
# The application itself runs from the source tree or from a user-level
# pip install - it is never copied into system directories unless you ask
# for the packaged build (see contrib/packaging/).
#
# Usage:
#   ./scripts/install.sh                # deps + desktop entry (user scope)
#   ./scripts/install.sh --deps-only    # only system dependencies
#   ./scripts/install.sh --pip          # also `pip install --user .`
#   ./scripts/install.sh --autostart    # also install ~/.config/autostart entry
#   ./scripts/install.sh --uninstall    # remove the entries this script added
#   ./scripts/install.sh --help

set -euo pipefail

APP_ID="drop-monitor"
APP_NAME="Drop-Monitor"
REPO_URL="https://github.com/drop-monitor/drop-monitor.git"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
APPLICATIONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART_FILE="${AUTOSTART_DIR}/${APP_ID}.desktop"
LAUNCHER_FILE="${APPLICATIONS_DIR}/${APP_ID}.desktop"

# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'
  C_GREEN=$'\033[32m'; C_RED=$'\033[31m'; C_YELLOW=$'\033[33m'
else
  C_RESET=""; C_BOLD=""; C_GREEN=""; C_RED=""; C_YELLOW=""
fi

info()  { printf '%s==>%s %s\n' "$C_BOLD" "$C_RESET" "$*"; }
ok()    { printf '%s[ok]%s %s\n' "$C_GREEN" "$C_RESET" "$*"; }
warn()  { printf '%s[warn]%s %s\n' "$C_YELLOW" "$C_RESET" "$*"; }
fail()  { printf '%s[error]%s %s\n' "$C_RED" "$C_RESET" "$*" >&2; }

usage() {
  # Print the leading comment block (everything after the shebang up to the
  # first non-comment line).
  awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' \
    "${BASH_SOURCE[0]}"
}

# ---------------------------------------------------------------------------
# Distribution detection
# ---------------------------------------------------------------------------

detect_distro() {
  local id="" id_like=""
  if [[ -r /etc/os-release ]]; then
    # shellcheck disable=SC1091
    id="$(. /etc/os-release && echo "${ID:-}")"
    id_like="$(. /etc/os-release && echo "${ID_LIKE:-}")"
  fi
  case "${id}" in
    debian|ubuntu|linuxmint|pop|elementary|raspbian) echo "debian" ;;
    fedora|rhel|centos|rocky|almalinux)               echo "fedora" ;;
    arch|manjaro|endeavouros|garuda)                  echo "arch" ;;
    opensuse*|suse|sles)                             echo "suse" ;;
    alpine)                                          echo "alpine" ;;
    *)
      case " ${id_like} " in
        *" debian "*|*" ubuntu "*) echo "debian" ;;
        *" fedora "*|*" rhel "*)   echo "fedora" ;;
        *" arch "*)                echo "arch" ;;
        *" suse "*)               echo "suse" ;;
        *)                         echo "unknown" ;;
      esac
      ;;
  esac
}

# ---------------------------------------------------------------------------
# Dependency installation (requires root for system packages)
# ---------------------------------------------------------------------------

run_as_root() {
  if [[ "$(id -u)" -eq 0 ]]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    fail "Need root to install packages. Run this script as root or install sudo."
    exit 1
  fi
}

install_deps() {
  local distro
  distro="$(detect_distro)"
  info "Installing system dependencies (detected: ${distro})"

  case "$distro" in
    debian)
      run_as_root apt-get update
      run_as_root apt-get install -y \
        python3 python3-gi python3-psutil python3-gi-cairo \
        gir1.2-gtk-3.0 libx11-6 git
      ;;
    fedora)
      run_as_root dnf install -y \
        python3 python3-gobject python3-psutil python3-gobject-gdk \
        gtk3 libX11 git
      ;;
    arch)
      run_as_root pacman -S --needed --noconfirm \
        python python-gobject python-psutil gtk3 libx11 git
      ;;
    suse)
      run_as_root zypper --non-interactive install \
        python3 python3-gobject python3-gobject-Gdk python3-psutil \
        typelib-1_0-Gtk-3_0 libX11 git
      ;;
    alpine)
      run_as_root apk add \
        python3 py3-gobject py3-psutil gtk+3.0 libx11 git
      ;;
    *)
      warn "Unknown distribution. Install these manually:"
      echo "    python3, PyGObject (python3-gi), GTK3 (gir1.2-gtk-3.0),"
      echo "    psutil, libX11, git"
      return 1
      ;;
  esac

  # NVIDIA GPU stats are optional.
  if ! command -v nvidia-smi >/dev/null 2>&1; then
    warn "nvidia-smi not found - GPU gauge will show N/A (optional)."
  fi

  ok "System dependencies installed"
}

check_deps() {
  local missing=()
  python3 -c 'import gi' 2>/dev/null || missing+=("PyGObject (python3-gi)")
  python3 -c 'import psutil' 2>/dev/null || missing+=("psutil")
  python3 -c 'import cairo' 2>/dev/null || missing+=("pycairo (python3-gi-cairo)")
  if ((${#missing[@]})); then
    fail "Missing: ${missing[*]}"
    return 1
  fi
  ok "Python dependencies present"
}

# ---------------------------------------------------------------------------
# Desktop integration (user scope, no root needed)
# ---------------------------------------------------------------------------

install_desktop_entries() {
  local autostart="${1:-0}"

  mkdir -p "$APPLICATIONS_DIR"
  sed -e "s|@PROJECT_ROOT@|${PROJECT_ROOT}|g" \
      "${PROJECT_ROOT}/contrib/desktop/${APP_ID}.desktop" \
      > "$LAUNCHER_FILE"
  ok "Launcher installed: ${LAUNCHER_FILE}"

  if [[ "$autostart" == "1" ]]; then
    mkdir -p "$AUTOSTART_DIR"
    sed -e "s|@PROJECT_ROOT@|${PROJECT_ROOT}|g" \
        "${PROJECT_ROOT}/contrib/autostart/${APP_ID}.desktop" \
        > "$AUTOSTART_FILE"
    ok "Autostart entry installed: ${AUTOSTART_FILE}"
  fi
}

install_pip_user() {
  info "Installing ${APP_NAME} into your user site-packages"
  python3 -m pip install --user --upgrade "${PROJECT_ROOT}"
  ok "Installed. Start it with: drop-monitor"
}

uninstall() {
  info "Removing entries installed by this script"
  rm -f "$LAUNCHER_FILE" "$AUTOSTART_FILE"
  if command -v drop-monitor >/dev/null 2>&1; then
    python3 -m pip uninstall -y "${APP_ID}" || warn "Could not uninstall pip package."
  fi
  ok "Removed (source tree and system packages were left untouched)"
}

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------

DO_DEPS=1
DO_LAUNCHER=1
DO_AUTOSTART=0
DO_PIP=0
DO_UNINSTALL=0

for arg in "$@"; do
  case "$arg" in
    --deps-only)  DO_LAUNCHER=0 ;;
    --no-deps)    DO_DEPS=0 ;;
    --autostart)  DO_AUTOSTART=1 ;;
    --pip)        DO_PIP=1 ;;
    --no-launcher) DO_LAUNCHER=0 ;;
    --uninstall)  DO_UNINSTALL=1 ;;
    -h|--help)    usage; exit 0 ;;
    *)            fail "Unknown option: $arg"; usage; exit 1 ;;
  esac
done

main() {
  printf '%s%s %s installer%s\n\n' "$C_BOLD" "$APP_NAME" "Linux" "$C_RESET"

  if [[ "$DO_UNINSTALL" == "1" ]]; then
    uninstall
    exit 0
  fi

  if [[ "$DO_DEPS" == "1" ]]; then
    install_deps || warn "Dependency step incomplete; continuing."
  fi
  check_deps || exit 1

  if [[ "$DO_LAUNCHER" == "1" ]]; then
    install_desktop_entries "$DO_AUTOSTART"
  fi

  if [[ "$DO_PIP" == "1" ]]; then
    install_pip_user
  fi

  echo
  ok "Done. Run it with:"
  echo "    ${PROJECT_ROOT}/scripts/run.sh"
  echo "  or:"
  echo "    cd ${PROJECT_ROOT} && PYTHONPATH=src python3 -m sysmon_panel"
  echo "  systemd user service (boot/login session):"
  echo "    mkdir -p ~/.config/systemd/user && cp ${PROJECT_ROOT}/contrib/systemd/drop-monitor.service ~/.config/systemd/user/"
  echo "    systemctl --user daemon-reload && systemctl --user enable --now drop-monitor.service"
}

main
