# Vendored: wrong-nebula/bonedry

- upstream: https://github.com/wrong-nebula/bonedry
- commit: be28c17cebe86d4c6d7d508c2ac3c9a39c2efabc (depth-1 clone, 2026-12-13)
- license: MIT OR Apache-2.0 (LICENSE-MIT)
- vendored for: DES-46 plateforge (previs plates). Do not track upstream; upgrades need explicit approval (RK1/RK3).
- excluded from vendor copy: examples/, assets/, bench/, web/, npm/, rl/, docs/ (테스트·데모 자산, 빌드 무관)
- build note: `cc`가 없으면 zig cc, 둘 다 없으면 glibc CRT가 있는 Linux x86_64에서 direct-ld 폴백 사용. `scripts/previs_v2v/build_plateforge.sh` 참조.
