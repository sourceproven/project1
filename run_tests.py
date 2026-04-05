#!/usr/bin/env python3
"""Run full test suite and generate report"""
import sys
import subprocess
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

print("=" * 70)
print("RUNNING FULL TEST SUITE")
print("=" * 70)

# Test files to run
test_files = [
    "backend/test_fixes.py",
    "backend/test_tools.py",
]

results = {}
total_passed = 0
total_failed = 0

for test_file in test_files:
    print(f"\n{'='*70}")
    print(f"Testing: {test_file}")
    print('='*70)

    # Run with pytest if available, otherwise use unittest
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", test_file, "-v", "--tb=short"],
            cwd=str(Path(__file__).parent),
            capture_output=True,
            text=True,
            timeout=30
        )
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)

        # Count results
        if "passed" in result.stdout:
            import re
            match = re.search(r'(\d+) passed', result.stdout)
            if match:
                passed = int(match.group(1))
                total_passed += passed
                results[test_file] = f"PASSED: {passed}"

            match = re.search(r'(\d+) failed', result.stdout)
            if match:
                failed = int(match.group(1))
                total_failed += failed
                if test_file in results:
                    results[test_file] += f", FAILED: {failed}"
                else:
                    results[test_file] = f"FAILED: {failed}"
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT: {test_file} took too long")
        results[test_file] = "TIMEOUT"
    except Exception as e:
        print(f"ERROR running {test_file}: {e}")
        results[test_file] = f"ERROR: {str(e)}"

print("\n" + "=" * 70)
print("TEST SUMMARY")
print("=" * 70)

for test_file, result in results.items():
    print(f"{test_file:40s} -> {result}")

print(f"\nTotal: {total_passed} passed, {total_failed} failed")
print("=" * 70)
