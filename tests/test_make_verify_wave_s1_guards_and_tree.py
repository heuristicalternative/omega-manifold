EXPECTED_GUARD_ARGS = (
    "-q "
    "tests/test_resolve_omega_paths.py "
    "tests/test_make_check_clean_tree.py "
    "tests/test_make_verify_wave_s1_guards_and_tree.py "
    "tests/test_wave_s1_guards_sync.py "
    "tests/test_wave_s1_item4_baseline_and_ip_hygiene.py"
)

def test_expected_guard_args_non_empty() -> None:
    assert "test_wave_s1_item4_baseline_and_ip_hygiene.py" in EXPECTED_GUARD_ARGS
