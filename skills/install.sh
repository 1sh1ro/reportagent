#!/bin/bash
# Skills Installation Script for Claude Code
# This is now a simple wrapper - mr-init handles everything

set -e

echo "=========================================="
echo "Market Report Agent Skills Installer"
echo "=========================================="
echo ""
echo "Installing skills for Claude Code..."
echo ""

# Determine install directories
INSTALL_DIR="${SKILLS_INSTALL_DIR:-$HOME/.local/share/claude-code/skills}"
SYMLINK_DIR="${1:-/usr/local/bin}"

# Create install directory
echo "📁 Creating directory: $INSTALL_DIR"
mkdir -p "$INSTALL_DIR"

# Copy skill files
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo ""
echo "📦 Copying skills from: $SCRIPT_DIR"

for skill in init status universe metrics conclusions charts report-daily report stop restart; do
    if [ -f "$SCRIPT_DIR/$skill.sh" ]; then
        echo "  → Installing $skill..."
        cp "$SCRIPT_DIR/$skill.sh" "$INSTALL_DIR/"
        chmod +x "$INSTALL_DIR/$skill.sh"
    fi

    if [ -f "$SCRIPT_DIR/$skill.skill" ]; then
        cp "$SCRIPT_DIR/$skill.skill" "$INSTALL_DIR/"
    fi
done

echo ""
echo "✅ Skills installed to: $INSTALL_DIR"
echo ""

# Ask about symlinks
read -p "Create command shortcuts (mr-*) in $SYMLINK_DIR? [y/N] " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Creating shortcuts..."

    # Use sudo if target directory requires it
    if [ -w "$SYMLINK_DIR" ]; then
        SUDO=""
    else
        SUDO="sudo"
    fi

    $SUDO mkdir -p "$SYMLINK_DIR"

    for skill in init status universe metrics conclusions charts report stop restart; do
        if [ -f "$INSTALL_DIR/$skill.sh" ]; then
            $SUDO ln -sf "$INSTALL_DIR/$skill.sh" "$SYMLINK_DIR/mr-$skill"
        fi
    done

    echo "✅ Shortcuts created. Available commands:"
    echo "  mr-init        - Initialize everything"
    echo "  mr-status      - Check status"
    echo "  mr-universe    - Get universe"
    echo "  mr-metrics     - Get metrics"
    echo "  mr-conclusions - Get conclusions"
    echo "  mr-charts      - Generate charts"
    echo "  mr-report      - Generate report"
    echo "  mr-stop        - Stop API"
    echo "  mr-restart     - Restart API"
else
    echo "⚠️  Skipping shortcuts. Skills can be run directly:"
    echo "  $INSTALL_DIR/init.sh"
    echo "  $INSTALL_DIR/status.sh"
    echo "  ..."
fi

echo ""
echo "=========================================="
echo "Installation Complete!"
echo "=========================================="
echo ""
echo "🚀 Next step - Run initialization:"
echo ""
echo "  mr-init"
echo ""
echo "This will:"
echo "  ✓ Install Python dependencies"
echo "  ✓ Setup database (SQLite)"
echo "  ✓ Start API server"
echo "  ✓ Test everything"
echo ""
echo "After that, you can use skills in Claude Code!"
echo ""
