#!/usr/bin/env python3
"""Run FULL test suite across all backend test files"""
import sys
import subprocess
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

print("=" * 80)
print("FULL BACKEND TEST SUITE - PRODUCTION READINESS CHECK")
print(f"Timestamp: {datetime.now().isoformat()}")
print("=" * 80)

# All test files
test_files = [
    "backend/test_tools.py",
    "backend/test_fixes.py",
    "backend/test_escalation_and_assessment.py",
    "backend/test_picture_upload.py",
    "backend/test_integration_comfyui.py",
]

results = {}
total_passed = 0
total_failed = 0
total_skipped = 0
errors = {}

for test_file in test_files:
    test_path = Path(__file__).parent / test_file
    if not test_path.exists():
        print(f"\nSKIP: {test_file} (file not found)")
        continue

    print(f"\n{'='*80}")
    print(f"Testing: {test_file}")
    print('='*80)

    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", test_file, "-v", "--tb=line", "-q"],
            cwd=str(Path(__file__).parent),
            capture_output=True,
            text=True,
            timeout=60
        )

        # Print output
        output = result.stdout + result.stderr
        if "passed" in output or "failed" in output or "error" in output:
            print(output[:2000])  # Truncate long output
        else:
            print(output)

        # Parse results
        import re
        passed_match = re.search(r'(\d+) passed', output)
        failed_match = re.search(r'(\d+) failed', output)
        skipped_match = re.search(r'(\d+) skipped', output)
        error_match = re.search(r'(\d+) error', output)

        passed = int(passed_match.group(1)) if passed_match else 0
        failed = int(failed_match.group(1)) if failed_match else 0
        skipped = int(skipped_match.group(1)) if skipped_match else 0
        errors_count = int(error_match.group(1)) if error_match else 0

        total_passed += passed
        total_failed += failed + errors_count
        total_skipped += skipped

        status = "PASS" if failed == 0 and errors_count == 0 else "FAIL"
        results[test_file] = f"{status} ({passed} passed, {failed} failed, {skipped} skipped)"

        if failed > 0 or errors_count > 0:
            errors[test_file] = output

    except subprocess.TimeoutExpired:
        print(f"TIMEOUT: {test_file} exceeded 60 seconds")
        results[test_file] = "TIMEOUT"
        errors[test_file] = "Test execution timed out after 60 seconds"
    except Exception as e:
        print(f"ERROR running {test_file}: {e}")
        results[test_file] = f"ERROR: {type(e).__name__}"
        errors[test_file] = str(e)

print("\n\n" + "=" * 80)
print("FULL TEST SUITE SUMMARY")
print("=" * 80)

for test_file, result in results.items():
    status_icon = "✓" if "PASS" in result else "✗"
    print(f"{status_icon} {test_file:45s} -> {result}")

print(f"\n{'─' * 80}")
print(f"TOTALS: {total_passed} passed, {total_failed} failed, {total_skipped} skipped")
print(f"PASS RATE: {total_passed}/{total_passed + total_failed} = "
      f"{100 * total_passed / (total_passed + total_failed) if (total_passed + total_failed) > 0 else 0:.1f}%")
print("=" * 80)

if errors:
    print(f"\nERROR DETAILS (first 3):\n")
    for i, (test_file, error_output) in enumerate(list(errors.items())[:3]):
        print(f"{'─' * 80}")
        print(f"{test_file}:")
        print(error_output[:1000])

print("\n" + "=" * 80)
if total_failed == 0 and not errors:
    print("STATUS: ALL TESTS PASSED - PRODUCTION READY")
else:
    print("STATUS: SOME TESTS FAILED - REVIEW REQUIRED")
print("=" * 80)
