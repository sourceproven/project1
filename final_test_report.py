#!/usr/bin/env python3
"""Generate final test report for production readiness"""
import sys
import subprocess
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

print("=" * 80)
print("FINAL TEST REPORT - PRODUCTION READINESS CHECK")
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

for test_file in test_files:
    test_path = Path(__file__).parent / test_file
    if not test_path.exists():
        print(f"\nSKIP: {test_file} (file not found)")
        continue

    print(f"\nRunning: {test_file}... ", end="", flush=True)

    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", test_file, "-q"],
            cwd=str(Path(__file__).parent),
            capture_output=True,
            text=True,
            timeout=60
        )

        # Parse results
        import re
        output = result.stdout + result.stderr
        passed_match = re.search(r'(\d+) passed', output)
        failed_match = re.search(r'(\d+) failed', output)

        passed = int(passed_match.group(1)) if passed_match else 0
        failed = int(failed_match.group(1)) if failed_match else 0

        total_passed += passed
        total_failed += failed

        if failed == 0:
            print(f"PASS ({passed} tests)")
            results[test_file] = "PASS"
        else:
            print(f"FAIL ({passed} passed, {failed} failed)")
            results[test_file] = "FAIL"
            # Show first few lines of error
            if "FAILED" in output:
                lines = output.split('\n')
                for line in lines[:5]:
                    if line.strip():
                        print(f"    {line}")

    except subprocess.TimeoutExpired:
        print("TIMEOUT")
        results[test_file] = "TIMEOUT"
    except Exception as e:
        print(f"ERROR: {type(e).__name__}")
        results[test_file] = "ERROR"

print("\n" + "=" * 80)
print("SUMMARY")
print("=" * 80)

for test_file in test_files:
    status = results.get(test_file, "SKIP")
    symbol = "[PASS]" if status == "PASS" else "[FAIL]" if status == "FAIL" else f"[{status}]"
    print(f"{symbol} {test_file}")

print(f"\nTOTAL: {total_passed} passed, {total_failed} failed")
if total_failed == 0:
    print("\nSTATUS: READY FOR PRODUCTION")
else:
    print(f"\nSTATUS: {total_failed} tests need attention")

print("=" * 80)
