# Vendored: wrong-nebula/bonedry

- upstream: https://github.com/wrong-nebula/bonedry
- commit: a2cc2080ae9579c3edbedaa7efab5283cbfd6b0f (depth-1 clone, 2026-12-08)
- license: MIT OR Apache-2.0 (LICENSE-MIT)
- vendored for: DES-46 plateforge (previs plates). Do not track upstream; upgrades need explicit approval (RK1/RK3).
- excluded from vendor copy: examples/, assets/, bench/, web/, npm/, rl/, docs/ (테스트·데모 자산, 빌드 무관)
- build note: 이 머신은 시스템 gcc가 없어 zig cc를 링커로 사용. `scripts/previs_v2v/build_plateforge.sh` 참조.
