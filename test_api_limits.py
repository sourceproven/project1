#!/usr/bin/env python3
"""Test API limit detection in AnalyzerAgent"""
import sys
sys.path.insert(0, 'D:\\project3\\local-video-studio')

from backend.decision_analyzer import AnalyzerAgent, DecisionType

print("=" * 60)
print("Testing API Limit Detection")
print("=" * 60)

# Create agent with low threshold to test
agent = AnalyzerAgent(enable_api_limits=True)
agent.max_api_calls_per_hour = 10

print(f"\nInitial API status: {agent.get_api_limit_status()}")

# Make several calls to trigger warnings
for i in range(12):
    try:
        success, decision, status = agent.analyze_with_timeout(
            {'test': f'call_{i}'},
            DecisionType.STAGE_ROUTING
        )
        api_status = agent.get_api_limit_status()
        print(f"Call {i+1:2d}: {status:25s} | Usage: {api_status['usage_percent']:5.1f}%", end="")
        if api_status['warnings_count'] > 0:
            print(" [WARNING ISSUED]", end="")
        if api_status['circuit_breaker_active']:
            print(" [CIRCUIT BREAKER ACTIVE]", end="")
        print()
    except RuntimeError as e:
        api_status = agent.get_api_limit_status()
        print(f"Call {i+1:2d}: BLOCKED          | Usage: {api_status['usage_percent']:5.1f}% | {e}")

print(f"\nFinal API Status:")
final_status = agent.get_api_limit_status()
print(f"  Total calls: {final_status['total_calls']}/{final_status['limit']}")
print(f"  Usage: {final_status['usage_percent']:.1f}%")
print(f"  Circuit breaker: {final_status['circuit_breaker_active']}")
print(f"  Warnings issued: {final_status['warnings_count']}")

if final_status['warnings_count'] > 0:
    print(f"\nRecent warnings:")
    for warning in final_status['recent_warnings'][-3:]:
        print(f"  - [{warning.get('severity', 'WARNING')}] {warning['message']}")

print("\n" + "=" * 60)
print("Test Complete")
print("=" * 60)
