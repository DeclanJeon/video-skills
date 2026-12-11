# 2026-12-08 BoneDry 플레이트 스파이크 (DES-46 B1)

- `compare_f1.png`: 같은 카메라 명세 첫 프레임 — 왼쪽 Blender Workbench / 오른쪽 plateforge. 구도·배치 일치, 조명만 상이.
- `walk_strip.png`: 보행+추적 카메라 5초 중 0/48/96프레임. 유기체 바이페드 회색 렌더, 걸음 위상 변화 확인.
- 궤적 측정: `bl_plate.mp4` vs `pf_plate.mp4` camera_trajectory — logscale/tx/ty 상관 0.9999, 이동량 편차 3.3~6.7%.
- `plateforge/`: 스파이크 래퍼 소스 스냅샷(벤더링 전 참조용). 빌드는 bonedry 워크스페이스 멤버로만 가능.
- 빌드 메모: 이 머신은 시스템 gcc 없음 → zig `cc`를 `-C linker` 래퍼로 사용(`RUSTFLAGS="-C linker=/tmp/zigcc"`).
