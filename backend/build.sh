#!/usr/bin/env bash
# Builds the Piped backend jar with a current NewPipeExtractor, on the laptop.
#
# Why: the official 1337kavin/piped image (last built 2026-05-29) ships an
# extractor from May 2026 that YouTube has since broken: /streams returns one
# 360p stream or "Could not get any stream". This rebuilds the same backend
# against a newer upstream extractor with Piped's own extractor patches applied.
#
# Output: deploy/backend/piped.jar and deploy/backend/VERSION (both git-ignored).
# Then rsync deploy/ to voltaire and rebuild the piped-backend image there
# (see docs/server.md, "Backend build").
#
# Needs: git, JDK 21 (java/javac on PATH). Uses ~/.m2 for the extractor.
#
# To move to a newer extractor: change NPE_TAG, run, fix any patch conflicts.
# NPE_TAG and BACKEND_COMMIT can also be given in the environment (CI does this to
# try a new release before committing the bump).

set -euo pipefail

NPE_TAG=${NPE_TAG:-v0.27.1}
NPE_REPO=https://github.com/TeamNewPipe/NewPipeExtractor.git
BACKEND_COMMIT=${BACKEND_COMMIT:-6d0ad0698947ad3b4da72ec89d277c2f9a8ec187}   # Piped-Backend master, 2026-05-29
BACKEND_REPO=https://github.com/TeamPiped/Piped-Backend.git

HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$HERE/../deploy/backend
WORK=${WORK:-$HOME/.cache/youtube-sync-build}
GIT=(git -c user.name=youtube-sync -c user.email=youtube-sync@localhost -c advice.detachedHead=false)

mkdir -p "$WORK"

fetch() {  # fetch <dir> <repo> <ref>
    if [ ! -d "$1/.git" ]; then
        git clone -q "$2" "$1"
    fi
    git -C "$1" am --abort 2>/dev/null || true   # left over from a failed run
    git -C "$1" fetch -q --tags origin
    "${GIT[@]}" -C "$1" checkout -q -f "$3"
    git -C "$1" clean -qfdx
}

echo "== NewPipeExtractor $NPE_TAG + patches"
fetch "$WORK/npe" "$NPE_REPO" "$NPE_TAG"
"${GIT[@]}" -C "$WORK/npe" am -q "$HERE"/patches/extractor/*.patch
# The backend depends on net.newpipe:extractor:piped-local (patches/backend), whatever the tag.
sed -i -E 's/^( *version = )"[^"]*"/\1"piped-local"/' "$WORK/npe/build.gradle.kts"
grep -q 'version = "piped-local"' "$WORK/npe/build.gradle.kts"
(cd "$WORK/npe" && ./gradlew -q publishToMavenLocal -x test -x javadoc)

echo "== Piped-Backend ${BACKEND_COMMIT:0:7} + patches"
fetch "$WORK/backend" "$BACKEND_REPO" "$BACKEND_COMMIT"
"${GIT[@]}" -C "$WORK/backend" am -q --keep-cr "$HERE"/patches/backend/*.patch
(cd "$WORK/backend" && ./gradlew -q shadowJar)

cp "$WORK/backend/build/libs/piped-1.0-all.jar" "$OUT/piped.jar"
printf '%s-npe-%s' "${BACKEND_COMMIT:0:7}" "$NPE_TAG" > "$OUT/VERSION"
echo "== Done: $OUT/piped.jar ($(cat "$OUT/VERSION"))"
