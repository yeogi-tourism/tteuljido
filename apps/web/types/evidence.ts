/**
 * 공통 근거(Evidence) 객체 — api-contract.md 0장.
 * 백엔드 shared/evidence_schema.py 와 대칭. shape 어긋나면 QA에서 걸린다.
 * 모든 추천 결과(지역/장소/테마)는 이 구조를 포함한다. LLM 단독 생성 금지 (TTJ032, TTJ058).
 */
export interface Evidence {
  /** RAG 패키지와 LLM 실행 로그에서 공통으로 사용하는 근거 ID */
  evidenceId: string;
  /** 출처 공공 API 이름. 예: "관광지 집중률 예측" */
  sourceApi: string;
  /** 추천 이유 (기획서 기능 4). 계약 미반영 — 백엔드 합의 필요 */
  reason?: string;
  /** 중심 관광지인지 연관 관광지인지 */
  role?: string;
  /** 테마 조건별 충족 여부. 미확인은 확정하지 않고 그대로 노출한다 */
  themeFit?: { theme: string; ok: boolean | null }[];
  /** 데이터 조회 시각 (ISO8601 +09:00) */
  fetchedAt: string;
  /** 미확인 항목 안내. 값이 있으면 화면에 "확인 필요"로 노출한다 */
  note?: string;
}

/** 기회 카드의 근거 장소 */
export interface EvidencePlace {
  contentId: string;
  name: string;
  /** 예: "중심 관광지" */
  role: string;
}
