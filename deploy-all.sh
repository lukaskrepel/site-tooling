#!/usr/bin/env bash
# deploy-all.sh — pull and deploy every site checked out next to site-tooling.
#
# Usage: deploy-all.sh [options] [SITE ...]
#
#   SITE            Only these sites (folder names, e.g. example.com).
#                   Default: every folder next to site-tooling that is a git
#                   checkout with an executable deploy.sh.
#   --no-pull       Deploy what is checked out now, without pulling first.
#   --pull-only     Pull everything (including site-tooling), deploy nothing.
#   --allow-dirty   Also deploy sites with uncommitted changes (they go live).
#   --force         Deploy even sites that are already up to date.
#   -h, --help      Show this help.
#
# Each site deploys with its own ./deploy.sh and .env, exactly as if you ran it
# by hand. A site is skipped (not failed) when it has no .env, or when it has
# uncommitted changes and --allow-dirty is not given. One site failing does not
# stop the others; the exit code is non-zero if any site failed.
#
# After a clean deploy, the deployed commit is saved in the site's
# .git/deploy-all-last (local only, never committed). The next run skips a site
# whose HEAD still matches it. Deploys made some other way (./deploy.sh by
# hand, GitHub Actions) are not recorded, so use --force after those if needed.
#
# Where it looks for sites:
#
#   - Run from site-tooling (or through a symlink to it), it scans the folder
#     site-tooling sits in. Set DEPLOY_ROOT to scan another folder instead.
#   - Run from a site's vendored _shared/ copy, it handles only that site.
#
# Written for macOS's bash 3.2: no associative arrays, no empty-array
# expansion under set -u.
set -uo pipefail

usage() { awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; }

# Resolve symlinks by hand; macOS readlink has no -f before macOS 12.3.
script_path=$0
while [ -L "$script_path" ]; do
	target=$(readlink "$script_path")
	case "$target" in
	/*) script_path=$target ;;
	*) script_path="$(dirname "$script_path")/$target" ;;
	esac
done
script_dir=$(cd "$(dirname "$script_path")" && pwd)

tooling_dir=""
single_site=""
if [ "$(basename "$script_dir")" = "_shared" ] && [ -x "$script_dir/../deploy.sh" ]; then
	single_site=$(cd "$script_dir/.." && pwd)
	root=$(dirname "$single_site")
else
	tooling_dir=$script_dir
	root=${DEPLOY_ROOT:-$(dirname "$script_dir")}
	root=$(cd "$root" && pwd) || exit 2
fi

pull=1
deploy=1
allow_dirty=0
force=0
sites=""

is_site() { [ -x "$1/deploy.sh" ] && [ -e "$1/.git" ] && [ "$1" != "$tooling_dir" ]; }

while [ $# -gt 0 ]; do
	case "$1" in
	--no-pull) pull=0 ;;
	--pull-only) deploy=0 ;;
	--allow-dirty) allow_dirty=1 ;;
	--force) force=1 ;;
	-h | --help) usage; exit 0 ;;
	-*) echo "error: unknown option: $1 (try --help)" >&2; exit 2 ;;
	*)
		[ -z "$single_site" ] || { echo "error: this copy only deploys $(basename "$single_site")" >&2; exit 2; }
		name=${1%/}
		name=${name##*/}
		is_site "$root/$name" || { echo "error: $root/$name is not a site (no deploy.sh or .git)" >&2; exit 2; }
		sites="$sites $root/$name"
		;;
	esac
	shift
done

if [ -n "$single_site" ]; then
	sites=$single_site
elif [ -z "$sites" ]; then
	for dir in "$root"/*/; do
		dir=${dir%/}
		is_site "$dir" && sites="$sites $dir"
	done
fi

[ -n "$sites" ] || { echo "error: no sites found in $root" >&2; exit 2; }

if [ -t 1 ]; then
	bold=$'\033[1m' red=$'\033[31m' green=$'\033[32m' yellow=$'\033[33m' reset=$'\033[0m'
else
	bold="" red="" green="" yellow="" reset=""
fi

summary=""
failed=0
note() { summary="$summary$1"$'\n'; }

# Fast-forward a repo to its upstream. Never merges, rebases or stashes.
pull_repo() {
	local repo=$1
	if ! git -C "$repo" rev-parse --abbrev-ref '@{upstream}' >/dev/null 2>&1; then
		echo "  no upstream branch, not pulling"
		return 0
	fi
	git -C "$repo" pull --ff-only --quiet
}

if [ "$pull" = "1" ] && [ -n "$tooling_dir" ] && [ -e "$tooling_dir/.git" ]; then
	echo "${bold}== site-tooling${reset}"
	pull_repo "$tooling_dir" || echo "  ${yellow}could not pull site-tooling, continuing${reset}"
fi

# Paths contain no spaces here: they are folder names like example.com.
for dir in $sites; do
	site=$(basename "$dir")
	echo
	echo "${bold}== $site${reset}"

	if [ "$pull" = "1" ]; then
		if ! pull_repo "$dir"; then
			echo "  ${red}pull failed (diverged or local changes in the way)${reset}"
			note "${red}✗ $site — pull failed${reset}"
			failed=1
			continue
		fi
	fi

	[ "$deploy" = "1" ] || { note "${green}✓ $site — pulled${reset}"; continue; }

	if [ ! -f "$dir/.env" ]; then
		echo "  ${yellow}no .env (copy .env.example and fill it in), skipping${reset}"
		note "${yellow}- $site — skipped, no .env${reset}"
		continue
	fi

	dirty=0
	[ -z "$(git -C "$dir" status --porcelain --untracked-files=no)" ] || dirty=1

	if [ "$dirty" = "1" ] && [ "$allow_dirty" = "0" ]; then
		echo "  ${yellow}uncommitted changes, skipping (use --allow-dirty to deploy them)${reset}"
		git -C "$dir" status --short --untracked-files=no | sed 's/^/    /'
		note "${yellow}- $site — skipped, uncommitted changes${reset}"
		continue
	fi

	head=$(git -C "$dir" rev-parse HEAD)
	state="$(git -C "$dir" rev-parse --absolute-git-dir)/deploy-all-last"
	last=$(cat "$state" 2>/dev/null || true)
	if [ "$dirty" = "0" ] && [ "$force" = "0" ] && [ "$last" = "$head" ]; then
		echo "  already deployed at ${head:0:7}, skipping (use --force to redeploy)"
		note "- $site — up to date"
		continue
	fi

	ahead=$(git -C "$dir" rev-list --count '@{upstream}..HEAD' 2>/dev/null || echo 0)
	[ "$ahead" = "0" ] || echo "  ${yellow}note: $ahead commit(s) not pushed yet, deploying them anyway${reset}"

	if (cd "$dir" && ./deploy.sh); then
		# A dirty deploy doesn't match any commit, so leave no record and let
		# the next clean run deploy again.
		if [ "$dirty" = "0" ]; then
			echo "$head" >"$state"
		else
			rm -f "$state"
		fi
		note "${green}✓ $site — deployed${reset}"
	else
		note "${red}✗ $site — deploy failed${reset}"
		failed=1
	fi
done

echo
echo "${bold}Summary${reset}"
printf '%s' "$summary"
exit "$failed"
