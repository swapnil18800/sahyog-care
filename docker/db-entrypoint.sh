#!/bin/sh
set -eu
. /runtime/db.env
exec /usr/local/bin/docker-entrypoint.sh "$@"
