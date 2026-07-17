"""Restore and validate the SENTINEL deployable runtime.

The release ships application files directly for normal installations and also
contains ``sentinel_runtime.zip`` at the repository root.  The fallback archive
exists specifically for GitHub/Railway uploads where nested directories may be
omitted.  During a Docker build this module restores missing runtime files,
verifies the embedded archive checksum, and then validates the result.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath

BUNDLE_NAME = "sentinel_runtime.zip"
# Updated by the release builder after the runtime archive is produced.
BUNDLE_SHA256 = "26ed0459cb682731bdd16803a739ca90c83b505b158d803278d94a203104d28a"

# Only files required to build and start the bot belong in this hard-failure
# list. Documentation and preview artwork must never block a production build.
REQUIRED_FILES = (
    "main.py",
    "bot.py",
    "config.py",
    "requirements.txt",
    ".env.example",
    "VERSION",
    "data/database.json",
    "core/__init__.py",
    "core/db.py",
    "core/domain.py",
    "core/heartbeat.py",
    "core/process_lock.py",
    "core/rate_limit.py",
    "core/utils.py",
    "core/backup_service.py",
    "core/observability.py",
    "core/http_client.py",
    "core/async_db.py",
    "core/async_primitives.py",
    "core/shared_cache.py",
    "core/persistence.py",
    "core/update_processor.py",
    "core/webapp_auth.py",
    "core/distributed_jobs.py",
    "core/models.py",
    "core/telemetry.py",
    "modules/__init__.py",
    "modules/admin_access.py",
    "modules/admin_control_center.py",
    "modules/advanced_features.py",
    "modules/analytics.py",
    "modules/api_credentials.py",
    "modules/broadcast_queue.py",
    "modules/calculator.py",
    "modules/channel_management.py",
    "modules/channel_insights.py",
    "modules/announcements.py",
    "modules/crm_engine.py",
    "modules/market_catalog.py",
    "modules/market_scope.py",
    "modules/signal_engine.py",
    "modules/contest.py",
    "modules/crypto_prices.py",
    "modules/economic_calendar.py",
    "modules/education.py",
    "modules/iran_prices.py",
    "modules/league.py",
    "modules/management_suite.py",
    "modules/market_data.py",
    "modules/market_intelligence.py",
    "modules/payment_verification.py",
    "modules/missions.py",
    "modules/prices.py",
    "modules/portfolio.py",
    "modules/privacy.py",
    "modules/sales_growth.py",
    "modules/user_experience.py",
    "modules/signal.py",
    "modules/signal_image.py",
    "modules/signal_portal.py",
    "modules/signal_reference.py",
    "modules/signal_template_editor.py",
    "modules/stock_prices.py",
    "modules/support.py",
    "modules/user_intelligence.py",
    "modules/vip.py",
    "ui/__init__.py",
    "ui/button_factory.py",
    "services/__init__.py",
    "services/dashboard_service.py",
    "webapp/index.html",
    "webapp/assets/brand/sentinel-signals.png",
    "webapp/assets/brand/sentinel-vip.png",
    "webapp/assets/brand/sentinel-bot.png",
    "webapp/assets/brand/sticker-vip.webp",
    "webapp/assets/brand/sticker-market.webp",
    "webapp/assets/brand/sticker-signal.webp",
    "webapp/assets/brand/sticker-support.webp",
    "nginx/sentinel-webapp.conf.example",
    "scripts/release_gate.py",
    "scripts/docker-entrypoint.sh",
    "scripts/healthcheck.py",
    "scripts/preflight.py",
    "scripts/setup_custom_emoji.py",
    "assets/signal_templates/sentinel_buy.png",
    "assets/signal_templates/sentinel_sell.png",
    "assets/sentinel-signals.png",
    "assets/sentinel-vip.png",
    "assets/sentinel-bot.png",
    "assets/ui_stickers/manifest.json",
)

STICKER_NAMES = (
    "vip",
    "education",
    "market",
    "risk",
    "contest",
    "signal",
    "account",
    "news",
    "support",
    "rewards",
)


class RuntimeBundleError(RuntimeError):
    """Raised when the deployable runtime cannot be restored or validated."""


def _required_files() -> tuple[str, ...]:
    files = list(REQUIRED_FILES)
    for name in STICKER_NAMES:
        files.extend(
            (
                f"assets/ui_stickers/custom_emoji/{name}.webp",
                f"assets/ui_stickers/regular/{name}.webp",
            )
        )
    return tuple(files)


def missing_runtime_files(target: str | Path) -> list[str]:
    """Return required project-relative files that are absent from *target*."""
    root = Path(target).resolve()
    return [name for name in _required_files() if not (root / name).is_file()]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_bundle_hash(bundle: Path) -> None:
    expected = BUNDLE_SHA256.strip().lower()
    if not expected or expected == "__bundle_sha256__":
        raise RuntimeBundleError("runtime archive checksum is not configured")
    actual = _sha256(bundle)
    if actual != expected:
        raise RuntimeBundleError(f"runtime archive checksum mismatch (expected {expected}, got {actual})")


def _safe_member_destination(root: Path, member_name: str) -> Path:
    normalized = member_name.replace("\\", "/")
    pure = PurePosixPath(normalized)
    if pure.is_absolute() or ".." in pure.parts or not pure.parts:
        raise RuntimeBundleError(f"unsafe path in runtime archive: {member_name!r}")
    destination = (root / Path(*pure.parts)).resolve()
    try:
        destination.relative_to(root)
    except ValueError as exc:
        raise RuntimeBundleError(f"unsafe path in runtime archive: {member_name!r}") from exc
    return destination


def _extract_bundle(
    bundle: Path,
    root: Path,
    *,
    only_missing: set[str] | None = None,
) -> list[str]:
    """Extract validated runtime members without overwriting existing files.

    The fallback archive is used when GitHub/Railway omitted nested files.  It
    must never replace a deployed database, local configuration, or a file the
    operator intentionally changed merely because some unrelated asset is
    missing.  Therefore only paths listed in ``only_missing`` are restored.
    """
    restored: list[str] = []
    requested = {name.replace("\\", "/") for name in (only_missing or set())}
    with zipfile.ZipFile(bundle) as archive:
        bad_member = archive.testzip()
        if bad_member:
            raise RuntimeBundleError(f"runtime archive is corrupt at {bad_member!r}")

        for info in archive.infolist():
            normalized = info.filename.replace("\\", "/")
            destination = _safe_member_destination(root, normalized)
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise RuntimeBundleError(f"symbolic links are not allowed: {info.filename!r}")
            if info.is_dir():
                continue
            if requested and normalized not in requested:
                continue
            if destination.exists():
                # Existing files are authoritative.  This also makes startup
                # restoration safe when a writable Railway volume is mounted.
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info, "r") as source, destination.open("xb") as output:
                shutil.copyfileobj(source, output)
            if mode & stat.S_IXUSR:
                destination.chmod(destination.stat().st_mode | stat.S_IXUSR)
            restored.append(normalized)
    return restored


def ensure_runtime(
    target: str | Path | None = None,
    bundle: str | Path | None = None,
) -> list[str]:
    """Restore missing files from the fallback archive and validate runtime."""
    root = Path(target or Path(__file__).resolve().parent).resolve()
    missing_before = missing_runtime_files(root)
    if not missing_before:
        return []

    bundle_path = Path(bundle).resolve() if bundle else root / BUNDLE_NAME
    if not bundle_path.is_file():
        preview = ", ".join(missing_before[:12])
        suffix = "" if len(missing_before) <= 12 else f" (+{len(missing_before) - 12} more)"
        raise RuntimeBundleError(f"missing runtime files and fallback archive {BUNDLE_NAME!r} was not found. Missing: {preview}{suffix}")

    _validate_bundle_hash(bundle_path)
    # Restore every absent member from the validated runtime archive. Existing
    # operator-owned files are never overwritten, while newly introduced
    # modules no longer depend on a manually maintained extraction allow-list.
    restored = _extract_bundle(bundle_path, root, only_missing=None)
    missing_after = missing_runtime_files(root)
    if missing_after:
        preview = ", ".join(missing_after[:12])
        suffix = "" if len(missing_after) <= 12 else f" (+{len(missing_after) - 12} more)"
        raise RuntimeBundleError(f"runtime fallback archive was extracted but the package is still incomplete. Missing: {preview}{suffix}")
    return restored


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default=str(Path(__file__).resolve().parent))
    parser.add_argument("--bundle", default=None)
    args = parser.parse_args(argv)
    try:
        restored = ensure_runtime(args.target, args.bundle)
    except (RuntimeBundleError, OSError, zipfile.BadZipFile) as exc:
        print(f"PACKAGE INTEGRITY ERROR: {exc}", file=sys.stderr)
        return 1
    if restored:
        print(f"Restored {len(restored)} runtime files from {BUNDLE_NAME}.")
    print("Unified SENTINEL runtime is complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
