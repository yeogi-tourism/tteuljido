"use client";

import { useState } from "react";
import { ArrowCounterClockwiseIcon } from "@phosphor-icons/react/dist/ssr";
import { resetDemoData } from "@/lib/api/proposals";

/**
 * 시연 리허설로 쌓인 mock 데이터를 지운다.
 *
 * 확인을 브라우저 confirm 대신 두 단계 버튼으로 받는다 — 모달 다이얼로그는
 * 화면 밖으로 튀어나가 시연 흐름을 끊고, 되돌릴 수 없는 동작이라 한 번은 물어야 한다.
 *
 * 백엔드가 붙으면 이 컴포넌트도 같이 사라진다. 그때까지도 mock 저장소를 직접
 * 부르지 않는다 — 호출부는 `CAN_RESET_DEMO` 로 렌더 여부를 정한다 (app/proposals/page.tsx).
 */
export function ResetDemoData() {
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <button
        type="button"
        onClick={() => setAsking(true)}
        className="inline-flex h-8 w-fit cursor-pointer items-center gap-1 rounded-md px-2 text-xs text-fg-subtle transition-colors duration-200 ease-out hover:bg-unverified-bg hover:text-fg-muted"
      >
        <ArrowCounterClockwiseIcon size={13} aria-hidden />
        데모 데이터 초기화
      </button>
    );
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-2 rounded-md bg-warning-bg px-2.5 py-1.5 text-xs text-warning-text">
      직접 만든 기획이 모두 지워집니다. 기본 예시 3건은 남습니다.
      <button
        type="button"
        onClick={() => {
          resetDemoData();
          location.reload();
        }}
        className="cursor-pointer rounded-md bg-danger px-2 py-1 font-medium text-white"
      >
        지우기
      </button>
      <button
        type="button"
        onClick={() => setAsking(false)}
        className="cursor-pointer px-1 font-medium text-fg-muted underline underline-offset-2"
      >
        취소
      </button>
    </span>
  );
}
