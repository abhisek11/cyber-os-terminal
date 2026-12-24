#!/usr/bin/env bash
# ============================================================================
# CYBER-OS // CROSS-PLATFORM SCI-FI TERMINAL INSTALLER (LINUX, MACOS, WSL)
# Usage:
#   bash install.sh              # Configure .bashrc & .zshrc
#   bash install.sh --packages   # Install cyber & sci-fi CLI packages (apt / brew / dnf / pacman)
#   bash install.sh --uninstall  # Restore original shell and Starship config
# ============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MARKER_BEGIN="# >>> CYBER-OS SCI-FI TERMINAL >>>"
MARKER_END="# <<< CYBER-OS SCI-FI TERMINAL <<<"

CYAN="\033[38;2;0;243;255m"
MAGENTA="\033[38;2;255;0;160m"
GREEN="\033[38;2;0;255;159m"
YELLOW="\033[38;2;252;238;10m"
RESET="\033[0m"
BOLD="\033[1m"

chmod +x "${SCRIPT_DIR}/scifi_hud.py" "${SCRIPT_DIR}/cyber_tools.py" "${SCRIPT_DIR}/cyber_search.py" "${SCRIPT_DIR}/cyber_vision.py" "${SCRIPT_DIR}/cyberpunk_shell.sh"

remove_block() {
    local rc_file="$1"
    if [[ -f "$rc_file" ]] && grep -q "$MARKER_BEGIN" "$rc_file"; then
        if [[ "$(uname -s)" == "Darwin" ]]; then
            sed -i '' "/${MARKER_BEGIN}/,/${MARKER_END}/d" "$rc_file"
        else
            sed -i "/${MARKER_BEGIN}/,/${MARKER_END}/d" "$rc_file"
        fi
    fi
}

STARSHIP_TARGET="$HOME/.config/starship.toml"
STARSHIP_BACKUP="${STARSHIP_TARGET}.cyber_backup"

# #44: keep a user's own Starship prompt. A config that differs from ours is
# backed up before ours goes in, and --uninstall puts it back.
install_starship_config() {
    mkdir -p "$HOME/.config"
    if [[ -f "$STARSHIP_TARGET" ]] && ! cmp -s "${SCRIPT_DIR}/starship.toml" "$STARSHIP_TARGET"; then
        local backup="$STARSHIP_BACKUP"
        if [[ -e "$backup" ]]; then
            # The first backup holds the config from before Cyber-OS; never overwrite it.
            backup="${STARSHIP_BACKUP}.$(date +%Y%m%d%H%M%S)"
        fi
        cp "$STARSHIP_TARGET" "$backup"
        echo -e "  ${YELLOW}⚠ Backed up your Starship config:${RESET} ${backup}"
    fi
    cp "${SCRIPT_DIR}/starship.toml" "$STARSHIP_TARGET"
    echo -e "  ${GREEN}✔ Installed Starship Neon Config:${RESET} ${STARSHIP_TARGET}"
}

uninstall_starship_config() {
    if [[ -f "$STARSHIP_BACKUP" ]]; then
        mv -f "$STARSHIP_BACKUP" "$STARSHIP_TARGET"
        echo -e "  ${GREEN}✔ Restored your Starship config:${RESET} ${STARSHIP_TARGET}"
    elif [[ -f "$STARSHIP_TARGET" ]] && cmp -s "${SCRIPT_DIR}/starship.toml" "$STARSHIP_TARGET"; then
        # Nothing was there before Cyber-OS, so take our copy back out.
        rm -f "$STARSHIP_TARGET"
        echo -e "  ${GREEN}✔ Removed the Cyber-OS Starship config:${RESET} ${STARSHIP_TARGET}"
    fi
}

install_block() {
    local rc_file="$1"
    if [[ ! -f "$rc_file" ]]; then
        touch "$rc_file"
    fi
    cp "$rc_file" "${rc_file}.cyber_backup" 2>/dev/null || true
    remove_block "$rc_file"
    cat >> "$rc_file" <<EOF

${MARKER_BEGIN}
if [ -f "${SCRIPT_DIR}/cyberpunk_shell.sh" ]; then
    source "${SCRIPT_DIR}/cyberpunk_shell.sh"
fi
${MARKER_END}
EOF
    echo -e "  ${GREEN}✔ Configured:${RESET} ${rc_file}"
}

if [[ "$1" == "--uninstall" ]]; then
    echo -e "${MAGENTA}⚡ Removing Cyber-OS Sci-Fi Terminal hooks...${RESET}"
    remove_block "$HOME/.bashrc"
    remove_block "$HOME/.bash_profile"
    remove_block "$HOME/.zshrc"
    uninstall_starship_config
    echo -e "${GREEN}✔ Uninstalled cleanly.${RESET}"
    exit 0
fi

echo -e "${MAGENTA}╔══════════════════════════════════════════════════════════════════════╗${RESET}"
echo -e "${MAGENTA}║${RESET} ${CYAN}${BOLD}⚡ INSTALLING CYBER-OS NEON TERMINAL SUITE (LINUX / MACOS / WSL)${RESET}     ${MAGENTA}║${RESET}"
echo -e "${MAGENTA}╚══════════════════════════════════════════════════════════════════════╝${RESET}"

install_block "$HOME/.bashrc"
if [[ "$(uname -s)" == "Darwin" ]]; then
    install_block "$HOME/.bash_profile"
fi
if [[ -f "$HOME/.zshrc" ]] || command -v zsh >/dev/null 2>&1; then
    install_block "$HOME/.zshrc"
fi

install_starship_config

if [[ "$1" == "--packages" ]]; then
    echo -e "\n${CYAN}❖ Installing Sci-Fi & Cyber Security CLI Arsenal...${RESET}"
    if [[ "$(uname -s)" == "Darwin" ]] && command -v brew >/dev/null 2>&1; then
        brew install btop bat fzf eza tmux starship nmap whois bind netcat
    elif command -v sudo >/dev/null 2>&1 && command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update -y
        sudo apt-get install -y btop bat fzf tmux eza nmap whois dnsutils netcat-openbsd tcpdump curl openssl 2>/dev/null \
            || sudo apt-get install -y btop bat fzf tmux nmap whois dnsutils netcat-openbsd tcpdump curl openssl
    elif command -v sudo >/dev/null 2>&1 && command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y btop bat fzf tmux nmap whois bind-utils nmap-ncat tcpdump curl openssl
    elif command -v sudo >/dev/null 2>&1 && command -v pacman >/dev/null 2>&1; then
        sudo pacman -Sy --noconfirm btop bat fzf tmux eza nmap whois bind openbsd-netcat tcpdump curl openssl
    fi

    if ! command -v starship >/dev/null 2>&1; then
        mkdir -p "$HOME/.local/bin"
        curl -sS https://starship.rs/install.sh | sh -s -- -b "$HOME/.local/bin" -y
    fi
fi

echo -e "\n${YELLOW}⚡ PREVIEWING CYBER-OS TELEMETRY HUD:${RESET}\n"
python3 "${SCRIPT_DIR}/scifi_hud.py" --boot

echo -e "\n${GREEN}${BOLD}✔ INSTALLATION COMPLETE!${RESET}"
echo -e "  Run: ${CYAN}${BOLD}source ~/.bashrc${RESET} (or ${CYAN}${BOLD}source ~/.zshrc${RESET} on macOS) to activate immediately."
