#!/bin/sh
# Installs the fancyodds-api skill into the current project for the coding
# agents you name. Run it from your project's root.
#
#   sh install.sh claude codex copilot      # any of the three; default: all
#   sh install.sh --user claude             # for every project of this user
#
# Where each agent looks for skills:
#   claude   .claude/skills/   (user: ~/.claude/skills/)
#   codex    .agents/skills/   (user: ~/.agents/skills/)
#   copilot  .github/skills/   (user: ~/.copilot/skills/)
set -eu

REPO="fancy-diamond/fancyodds-api-examples"
SKILL="fancyodds-api"
SCOPE=project
AGENTS=""
for arg in "$@"; do
  case "$arg" in
    --user) SCOPE=user ;;
    claude|codex|copilot) AGENTS="$AGENTS $arg" ;;
    *) echo "unknown argument: $arg (use: claude, codex, copilot, --user)" >&2; exit 2 ;;
  esac
done
[ -n "$AGENTS" ] || AGENTS="claude codex copilot"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
if [ -n "${AGENT_SKILL_SRC:-}" ]; then
  SRC="$AGENT_SKILL_SRC"                      # a local checkout, for testing
else
  curl -fsSL "https://github.com/$REPO/archive/refs/heads/main.tar.gz" | tar -xz -C "$TMP"
  SRC="$(echo "$TMP"/*)/skills/$SKILL"
fi
[ -f "$SRC/SKILL.md" ] || { echo "could not find the skill at $SRC" >&2; exit 1; }

for agent in $AGENTS; do
  case "$SCOPE:$agent" in
    project:claude)  DIR=".claude/skills" ;;
    project:codex)   DIR=".agents/skills" ;;
    project:copilot) DIR=".github/skills" ;;
    user:claude)     DIR="$HOME/.claude/skills" ;;
    user:codex)      DIR="$HOME/.agents/skills" ;;
    user:copilot)    DIR="$HOME/.copilot/skills" ;;
  esac
  mkdir -p "$DIR"
  rm -rf "$DIR/$SKILL"
  cp -R "$SRC" "$DIR/$SKILL"
  echo "installed $SKILL for $agent in $DIR/$SKILL"
done
