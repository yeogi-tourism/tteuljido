"use client";

import { useCallback, useState } from "react";

/**
 * 자동저장 표시 (form-autosave). 긴 편집 화면에서 사용자가 "저장했나?"를
 * 확인하려고 손을 멈추지 않게 한다.
 *
 * 지금은 저장 시각만 들고 있는 껍데기다. 백엔드가 붙으면 PATCH 디바운스를 여기에 넣고,
 * 실패 시 "저장 실패 — 재시도" 상태를 추가해야 한다. 성공만 표시하면 거짓 안심을 준다.
 */
export function useAutosave() {
  const [savedAt, setSavedAt] = useState<Date | null>(null);

  const markSaved = useCallback(() => setSavedAt(new Date()), []);

  const label = savedAt
    ? `마지막 저장 ${String(savedAt.getHours()).padStart(2, "0")}:${String(savedAt.getMinutes()).padStart(2, "0")}`
    : "아직 저장되지 않음";

  return { savedAt, label, markSaved };
}
