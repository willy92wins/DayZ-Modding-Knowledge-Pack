"""Historical receipt preflight checks with disposable promotion fixtures."""
import hashlib

from conftest import run_git
from test_promotion import (
    promotion_fixture, commit_test_receipt, _set_test_target_state,
    _remove_sealed_checkout, codes,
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
