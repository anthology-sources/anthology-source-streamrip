#!/bin/sh
# Starts the image as in a pod with tight rights (read-only root file system, no capabilities)
# and checks it. Proves the scenario "service > Container > Rootless container".
#   deploy/smoke-test.sh <image> [podman|docker]
set -eu

image=$1
engine=${2:-podman}
name=anthology-source-smoke-$$

cleanup() {
    "$engine" rm -f "$name" >/dev/null 2>&1 || true
    "$engine" volume rm "$name-imports" "$name-state" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
    echo "FAILED: $1" >&2
    "$engine" logs "$name" >&2 || true
    exit 1
}

# Asks from inside the container: the port is not published, as in the pod.
ask() {
    "$engine" exec "$name" python -c \
        "import urllib.request as r; print(r.urlopen('http://localhost:8420$1', timeout=5).read().decode())"
}

"$engine" run -d --name "$name" --read-only --cap-drop=all --security-opt=no-new-privileges \
    -v "$name-imports:/data/imports" -v "$name-state:/data/state" "$image" >/dev/null

attempt=0
until health=$(ask /v1/health 2>/dev/null); do
    attempt=$((attempt + 1))
    [ "$attempt" -lt 30 ] || fail "no answer from /v1/health"
    sleep 1
done

echo "$health"
case "$health" in *'"ok":true'*) ;; *) fail "the volumes are not writable" ;; esac
case "$(ask /v1/info)" in *'"id":"streamrip"'*) ;; *) fail "unexpected /v1/info" ;; esac
"$engine" exec "$name" python -c "import streamrip.client.tidal" || fail "streamrip cannot be used"
# The user of process 1, the service itself.
user=$("$engine" exec "$name" python -c "import os; print(os.stat('/proc/1').st_uid)")
[ "$user" != 0 ] || fail "the service runs as root"

if output=$("$engine" run --rm -e ANTHOLOGY_SOURCE_PARALLEL_DOWNLOADS=10 "$image" 2>&1); then
    fail "a refused setting did not stop the start"
fi
case "$output" in *ANTHOLOGY_SOURCE_PARALLEL_DOWNLOADS*"1 to 4"*) ;; *) fail "unclear: $output" ;; esac

echo "OK: runs as user $user with a read-only root file system"
