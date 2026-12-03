# 강현AI PRO 차트 보조 설명: 적용 전 검토 자료

**상태: 연구용 일괄 실행과 보호 검증 완료. 실전 연결·배포·PR 병합되지 않음.** 장기 수익률 검증을 요구하는 변경이 아니며, 차트에 거래대금과 타점 근거를 간결하게 추가하는 분석 보조 기능이다.

## 변경 단위

- 명시적인 `--enable-preview`가 없으면 입력 파일에 접근하지 않고 아무 출력도 쓰지 않는다.
- 활성화해도 SHA-256으로 고정한 운영 ZIP과 연구 JSON만 읽는다. 1~5개의 보존된 종목 코드를 받아 모든 시안을 임시 디렉터리에서 검증한다. 기존 운영 경로·심볼릭 링크를 통한 운영 경로 진입·기존 파일 덮어쓰기를 거절한다.
- 차트·발송 격리 검사 중 하나라도 실패하면 완성 폴더를 공개하지 않는다. 통과한 시안과 별도 연구 매니페스트만 새 연구 폴더에 기록한다. 기존 PNG·재무 분류·구조손절·실전 발송 매니페스트는 수정하지 않는다.

## 검증

| 운영 입력 | 새 연구 시안 | 기존 발송 기록 검증 | 실제 발송 |
|---|---:|---|---:|
| [11/30 CASH](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/46532888376#artifacts) | 1 | TOP5 0 · WATCH 2 · 참고 2 | 0 |
| [12/01 TOP5_READY](https://github.com/shdmfpsj-beep/krx-auto-scanner/actions/runs/46778830197#artifacts) | 3 | TOP5 1 · WATCH 2 · 참고 1 | 0 |

두 운영 ZIP과 해당 연구 JSON을 해시로 검증했다. 시안마다 원본 픽셀·메타데이터 격리·출력 SHA-256을 확인했다. 신규 6개를 포함해 **총 76개 테스트 통과**. 새 출력 SHA-256은 연구 폴더의 매니페스트에만 기록했다.

```sh
# 기본값 OFF: 입력과 출력에 손대지 않음
python research/premarket/preview_package.py

# 명시적 오프라인 검토
python research/premarket/preview_package.py --enable-preview \
  --native VERIFIED.zip --native-sha NATIVE_SHA \
  --sidecar VERIFIED_RESEARCH.json --sidecar-sha VIEW_SHA \
  --code ARCHIVED_SYMBOL --font /path/to/NotoSansCJK-Regular.ttc \
  --out research-preview-local
```

## 추후 승인 범위 및 원복 방법

1. 다음 검토 단위는 **차트 하단 설명 보조 기능만**이다. 연구 브랜치 전체, 별도 전략, 종목 선정·매수 정책, 자동 발송·예약 변경을 묶어서 승인받지 않는다.
2. 통합용 PR은 네이티브 차트 및 실제 발송과 별도의 오프라인 출력이라는 경계를 유지한다. 실제 발송 이미지 자체를 바꾸려면 별도 승인·검증이 필요하다. 승인 없는 적용 브랜치 병합, 실전 활성화, Telegram 발송은 하지 않는다.
3. 최소 적용 판정: 비활성 시 파일 생성·기존 PNG 바이트 변경·매니페스트 차이 0, 활성 시 별도 출력만, 실패 재현 시 부분 패키지 0, 인입 원본·가격·상태 값 불변. 기존 실제 GitHub Actions·오전 8시·Telegram 이용 경로에는 추가 호출이 없어야 한다.
4. 연구용 결과가 필요 없으면 플래그 없이 실행하거나 호출하지 않으면 된다. 이 구현에는 운영 원장 변경이 없어 복구 작업이 필요하지 않다. 향후 승인된 연동에 문제가 생기면 기본 비활성으로 되돌리고 해당 승인된 작은 PR만 원복한다.
