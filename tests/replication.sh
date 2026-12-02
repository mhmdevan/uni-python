#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

project="ipfs-test-$$-$RANDOM"
temp_dir=$(mktemp -d)
export IPFS_NODE_1_PORT=0 IPFS_NODE_2_PORT=0

compose() {
    docker compose -p "$project" "$@"
}

cleanup() {
    local status=$?
    if [ "$status" -ne 0 ]; then
        compose logs --tail=30 || true
    fi
    compose down -v
    rm -rf "$temp_dir"
}
trap cleanup EXIT

compose up --build --wait ipfs-node-1 ipfs-node-2
node1="http://$(compose port ipfs-node-1 8000)"
node2="http://$(compose port ipfs-node-2 8000)"

python3 -c 'import os, sys; sys.stdout.buffer.write(os.urandom(150_000))' > "$temp_dir/original.bin"
cid=$(curl -fsS --max-time 60 -X PUT -F "file=@$temp_dir/original.bin" "$node1/files" |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["cid"])')

docker stop "$(compose ps -q ipfs-node-1)"
curl -fsS --max-time 10 "$node2/files/$cid" -o "$temp_dir/downloaded.bin"
cmp "$temp_dir/original.bin" "$temp_dir/downloaded.bin"

echo "Файл скачан со второй ноды после остановки первой. Содержимое совпадает."
