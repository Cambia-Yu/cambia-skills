#!/usr/bin/env bash
set -euo pipefail

echo "Python: $(python3 --version 2>/dev/null || python --version 2>/dev/null || echo missing)"
echo "uv: $(command -v uv || echo missing)"
echo "pipx: $(command -v pipx || echo missing)"
echo "wechat-article-to-markdown: $(command -v wechat-article-to-markdown || echo missing)"
echo "Node/npm: $(node --version 2>/dev/null || echo missing) / $(npm --version 2>/dev/null || echo missing)"
