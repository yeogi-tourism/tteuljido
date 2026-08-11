"use client";

import { Modal } from "@/components/ui/Modal";
import { Button } from "@/components/ui/Button";

export interface HistoryEntry {
  id: string;
  at: string;
  summary: string;
}

/**
 * 편집 이력 (TTJ049). 복원도 새 이력으로 기록된다 — 복원이 과거를 지우면
 * 되돌리기를 되돌릴 수 없다.
 */
export function HistoryModal({
  open,
  entries,
  onRestore,
  onClose,
}: {
  open: boolean;
  entries: HistoryEntry[];
  onRestore: (id: string) => void;
  onClose: () => void;
}) {
  return (
    <Modal open={open} title="편집 이력" onClose={onClose}>
      {entries.length === 0 ? (
        <p className="text-sm text-fg-muted">아직 저장된 변경 이력이 없습니다.</p>
      ) : (
        <ol className="flex max-h-80 flex-col gap-1.5 overflow-y-auto">
          {entries.map((e, i) => (
            <li
              key={e.id}
              className="flex flex-wrap items-center gap-2 rounded-lg border border-line px-3 py-2.5"
            >
              <span className="tabular text-xs text-fg-subtle" data-numeric>
                {e.at}
              </span>
              <span className="text-sm text-fg">{e.summary}</span>
              {i === 0 && (
                <span className="rounded-full bg-primary-subtle px-2 py-0.5 text-xs font-medium text-primary">
                  현재
                </span>
              )}
              {i !== 0 && (
                <span className="ml-auto">
                  <Button
                    size="sm"
                    onClick={() => {
                      onRestore(e.id);
                      onClose();
                    }}
                  >
                    이 버전으로 복원
                  </Button>
                </span>
              )}
            </li>
          ))}
        </ol>
      )}
    </Modal>
  );
}
