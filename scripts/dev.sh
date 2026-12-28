#!/usr/bin/env bash
# Start serch in a new Rex tab: API and client on top, relay and workers below.
# Run it in a Rex terminal. Each pane is a shell, so a stopped process can be started again there.
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"

if [[ -z "${REX_BLOCK:-}" ]] || ! command -v rex >/dev/null; then
    echo "Run this script in a Rex terminal." >&2
    exit 1
fi

# A second worker would take jobs too, perhaps with old code.
if pgrep -fl 'fastapi dev|serch\.cmd\.relay|dramatiq serch' >&2 ||
    lsof -nP -iTCP:8000 -iTCP:5173 -sTCP:LISTEN >&2; then
    echo "serch is already running, see above. Stop these processes first." >&2
    exit 1
fi

docker compose up --detach --wait

# Type a command into the shell of a pane and press Return.
start() {
    rex send -b "$1" "$2"
    rex send-key -b "$1" enter
}

# Split a pane and print the ID of the new one.
split() {
    local block="$1" direction="$2" label="$3" directory="$4"

    rex split -b "$block" --split="$direction" --label "$label" -c "$directory" \
        --focus=false --json | jq -er '.block_ids[0]'
}

api="$(rex window new serch -c "$root/backend" --json | jq -er '.block_ids[0]')"
rex block rename "$api" API
client="$(split "$api" right Client "$root/client")"
relay="$(split "$api" below Relay "$root/backend")"
worker="$(split "$client" below Worker "$root/backend")"
ingestion="$(split "$worker" right Ingestion "$root/backend")"

start "$api" "uv run fastapi dev"
start "$relay" "uv run python -m serch.cmd.relay"
start "$worker" "uv run dramatiq serch.cmd.worker --processes 1 --threads 8"
start "$ingestion" "uv run dramatiq serch.cmd.ingestion_worker --processes 1 --threads 1"
start "$client" "pnpm dev"
