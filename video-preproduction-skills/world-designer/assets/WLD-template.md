# WLD — 작성 양식

이 문서는 양식이다. 예시·미정 값은 정본으로 등록하지 않는다.

## rules

씬별 불변 규칙·예외·출처·사실/허구

## forbidden

화면 금지 요소와 예외

## palette

색·질감·시대 근거

## look

룩 락([DES-73](../../docs/design/73-visual-progression-transition-grammar-and-directing-preview.md) §3.2, DES-36 M1). 스타일 6요소(Render · Form · Colour & Lighting · Texture · Avoid · Motion)를 한 번 확정해 이미지·영상 프롬프트에 그대로 재사용하고, 선택한 스타일 프레임(`02_bible/look/look-frames.json`)을 핀한다.

palette_lock: {main: [<색상각1>, <색상각2>], accent: [<색상각3>], tolerance_deg: 20}

