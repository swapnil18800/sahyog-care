#!/bin/sh
set -eu
. /public-config/web.env
# Only generated public provider config enters the frontend build.
npm run build
exec node node_modules/next/dist/bin/next start --hostname 0.0.0.0 --port 3000
