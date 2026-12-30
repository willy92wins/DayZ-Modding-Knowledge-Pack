"""Historical receipt preflight checks with disposable promotion fixtures."""
import hashlib
import shutil

from conftest import run_git
from test_promotion import (
    promotion_fixture, commit_test_receipt, _set_test_target_state,
    _remove_sealed_checkout, codes, write_v2_config, INSTALLATION_A,
    commit_published_receipt,
)
from packctl.promotion import check_promotion, apply_promotion


def contents(root):
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob('*') if path.is_file()
    }


def historical_receipt_fixture(repo_factory, tmp_path):
    root, map_path, config_path, plan_path, paths = promotion_fixture(repo_factory, tmp_path)
    assert all(path.resolve().is_relative_to(tmp_path.resolve()) for path in paths.values())
    retired = paths['claude'] / 'retired'
    digest = _set_test_target_state(retired, 'historical retired installation\n')
    name = 'e1' * 12
    receipt = commit_test_receipt(
        root, backup_root=paths['backups'], target_path=retired,
        name=name, target_id='claude_user_skills', after_digest=digest,
        completed_at='2026-09-11T12:00:00+00:00',
    )
    receipt_bytes = receipt.read_bytes()
    moved = _remove_sealed_checkout(root, tmp_path)
    relative = f'promotions/receipts/{name}.json'
    run_git(moved, 'rm', '-q', relative)
    run_git(moved, 'commit', '-qm', 'historical receipt absent from checkout')
    return moved, map_path, config_path, plan_path, paths, name, relative, receipt_bytes


def test_check_refuses_missing_historical_receipt_without_writes(repo_factory, tmp_path):
    moved, map_path, config_path, plan_path, paths, name, _, _ = historical_receipt_fixture(
        repo_factory, tmp_path,
    )
    before_targets = contents(paths['targets'])
    before_receipts = contents(moved / 'promotions')
    plan_path.write_text('stale plan', encoding='utf-8')

    report = check_promotion(moved, map_path, config_path, plan_path)

    assert report['verdict'] == 'FAIL', codes(report)
    assert 'PROMOTION-RECOVERY-REQUIRED' in codes(report)
    assert any(name in str(item) and 'receipt-missing' in str(item) for item in report['findings'])
    assert not plan_path.exists()
    assert contents(paths['targets']) == before_targets
    assert contents(moved / 'promotions') == before_receipts


def test_restored_historical_receipt_still_permits_check_and_apply(repo_factory, tmp_path):
    moved, map_path, config_path, plan_path, paths, _, relative, receipt_bytes = historical_receipt_fixture(
        repo_factory, tmp_path,
    )
    restored = moved / relative
    restored.parent.mkdir(parents=True, exist_ok=True)
    restored.write_bytes(receipt_bytes)
    run_git(moved, 'add', relative)
    run_git(moved, 'commit', '-qm', 'restore exact historical receipt')
    before_targets = contents(paths['targets'])
    before_receipts = contents(moved / 'promotions')

    report = check_promotion(moved, map_path, config_path, plan_path)

    assert report['verdict'] in {'PASS', 'WARN'}, codes(report)
    assert plan_path.is_file()
    assert contents(paths['targets']) == before_targets
    assert contents(moved / 'promotions') == before_receipts
    assert apply_promotion(plan_path)['verdict'] == 'PASS'


def test_v2_check_requires_receipt_in_live_checkout(repo_factory, tmp_path):
    root, map_path, config_path, plan_path, paths = promotion_fixture(repo_factory, tmp_path)
    write_v2_config(config_path, INSTALLATION_A)
    assert check_promotion(root, map_path, config_path, plan_path, bootstrap=True)['verdict'] in {'PASS', 'WARN'}
    applied = apply_promotion(plan_path)
    assert applied['verdict'] == 'PASS'
    receipt = commit_published_receipt(root, applied, 'genesis v2 receipt')
    relative = receipt.relative_to(root)
    moved = tmp_path / 'copied-checkout'
    shutil.copytree(root, moved)
    run_git(moved, 'rm', '-q', relative.as_posix())
    run_git(moved, 'commit', '-qm', 'receipt absent from live checkout')
    moved_plan = tmp_path / 'moved-plan.json'
    moved_plan.write_text('stale plan', encoding='utf-8')
    before_targets = contents(paths['targets'])
    before_receipts = contents(moved / 'promotions')
    before_backups = contents(paths['backups'])

    report = check_promotion(moved, map_path, config_path, moved_plan)

    assert receipt.is_file()  # The historical checkout still has the receipt.
    assert report['verdict'] == 'FAIL', codes(report)
    assert any('receipt-missing' in str(item) and receipt.stem in str(item)
               for item in report['findings'])
    assert not moved_plan.exists()
    assert contents(paths['targets']) == before_targets
    assert contents(moved / 'promotions') == before_receipts
    assert contents(paths['backups']) == before_backups

    (moved / relative).parent.mkdir(parents=True, exist_ok=True)
    (moved / relative).write_bytes(receipt.read_bytes())
    run_git(moved, 'add', relative.as_posix())
    run_git(moved, 'commit', '-qm', 'restore live receipt')
    assert check_promotion(moved, map_path, config_path, moved_plan)['verdict'] in {'PASS', 'WARN'}
    assert moved_plan.is_file()


def test_historical_receipt_resolve_runtime_error_does_not_hide_later_missing(monkeypatch, repo_factory, tmp_path):
    moved, map_path, config_path, plan_path, paths, name, _, _ = historical_receipt_fixture(repo_factory, tmp_path)
    from pathlib import Path
    from packctl import promotion
    earlier = paths['backups'] / ('a0' * 12)
    earlier.mkdir(parents=True, exist_ok=True)
    visited = []
    original = promotion._load_transaction

    def load_transaction(path, *args, **kwargs):
        candidate = Path(path)
        visited.append(candidate.name)
        if candidate == earlier:
            # Python <= 3.12 Path.resolve may raise RuntimeError for symlink loops.
            raise RuntimeError('simulated symlink loop')
        return original(path, *args, **kwargs)

    monkeypatch.setattr(promotion, '_load_transaction', load_transaction)
    before_targets = contents(paths['targets'])
    before_receipts = contents(moved / 'promotions')
    plan_path.write_text('stale plan', encoding='utf-8')

    report = promotion.check_promotion(moved, map_path, config_path, plan_path)

    assert report['verdict'] == 'FAIL', codes(report)
    assert 'PROMOTION-RECOVERY-REQUIRED' in codes(report)
    assert any(name in str(item) and 'receipt-missing' in str(item)
               for item in report['findings'])
    assert earlier.name in visited
    assert name in visited
    assert visited.index(earlier.name) < visited.index(name)
    assert not plan_path.exists()
    assert contents(paths['targets']) == before_targets
    assert contents(moved / 'promotions') == before_receipts


def test_v1_sealed_checkout_receipt_passes_when_live_copy_lacks_it(repo_factory, tmp_path):
    root, map_path, config_path, plan_path, paths = promotion_fixture(repo_factory, tmp_path)
    retired = paths['claude'] / 'retired'
    digest = _set_test_target_state(retired, 'historical retired installation\n')
    receipt = commit_test_receipt(
        root,
        backup_root=paths['backups'],
        target_path=retired,
        name='e2' * 12,
        target_id='claude_user_skills',
        after_digest=digest,
        completed_at='2026-09-11T12:00:00+00:00',
    )
    moved = tmp_path / 'copied-v1-checkout'
    shutil.copytree(root, moved)
    relative = receipt.relative_to(root)
    run_git(moved, 'rm', '-q', relative.as_posix())
    run_git(moved, 'commit', '-qm', 'live copy without receipt')
    moved_plan = tmp_path / 'moved-v1-plan.json'

    assert (root / relative).is_file()
    assert receipt.is_file()
    assert not (moved / relative).exists()
    root_before = contents(root / 'promotions')
    moved_before = contents(moved / 'promotions')
    targets_before = contents(paths['targets'])

    report = check_promotion(moved, map_path, config_path, moved_plan)

    assert report['verdict'] in {'PASS', 'WARN'}, codes(report)
    assert moved_plan.is_file()
    assert contents(root / 'promotions') == root_before
    assert contents(moved / 'promotions') == moved_before
    assert contents(paths['targets']) == targets_before
