"use client";
import { useState } from "react";
import {
  UploadSimpleIcon,
  DownloadSimpleIcon,
  FileDocIcon,
  XIcon,
} from "@phosphor-icons/react/dist/ssr";

export function TemplateUpload({ proposalId }: { proposalId: string }) {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function download() {
    if (!file) return;
    setBusy(true);
    setMessage("");
    try {
      const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";
      const response = await fetch(
        `${base}/api/proposals/${encodeURIComponent(proposalId)}/document/template?filename=${encodeURIComponent(file.name)}`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/octet-stream" },
          body: file,
        },
      );
      if (!response.ok) {
        const problem = await response.json().catch(() => null);
        throw new Error(
          problem?.detail ??
            problem?.error?.message ??
            "양식을 채우지 못했습니다. 잠시 후 다시 시도해 주세요.",
        );
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${file.name.replace(/\.[^.]+$/, "")}_작성완료.${file.name.split(".").pop()}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setMessage(
        "양식에 내용을 채운 문서를 저장했습니다. 다운로드한 파일에서 배치를 확인해 주세요.",
      );
    } catch (e) {
      setMessage(e instanceof Error ? e.message : "다운로드하지 못했습니다.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="template-upload print:hidden">
      <div className="flex-1">
        <span className="studio-eyebrow">YOUR DOCUMENT, YOUR FORMAT</span>
        <h2 className="mt-2">우리 기관 양식으로 내보내기</h2>
        <p>
          문서를 넣으면 문단·표·서식을 유지해 기획 내용을 채웁니다.
          <br />
          양식을 넣지 않으면 아래 기본 기획서를 그대로 인쇄·저장합니다.
        </p>
        <details className="mt-2 text-xs text-fg-muted">
          <summary className="cursor-pointer">지원 양식과 채움 방식</summary>
          <p>
            Word(.docx), 한글(.hwpx) · 최대 10MB.
            사업명·사업개요·추진배경·추진일정·프로그램 내용·선정 근거·확인사항 등
            제목 다음의 빈 문단 또는 표 칸을 채웁니다. 밑줄 입력칸과 {"{{사업명}}"}
            같은 필드도 지원합니다. HWP는 한글에서 HWPX로 저장해 주세요. 채울 곳이
            없는 문서는 수정하지 않고 안내합니다.
          </p>
        </details>
      </div>
      <div className="flex flex-col gap-2">
        <label className="studio-button">
          <UploadSimpleIcon size={17} /> 양식 파일 선택
          <input
            type="file"
            className="sr-only"
            accept=".docx,.hwpx,.hwp"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              setMessage("");
              if (f && f.size > 10 * 1024 * 1024) {
                setMessage("10MB 이하 문서를 선택해 주세요.");
                setFile(null);
              } else setFile(f ?? null);
              e.target.value = "";
            }}
          />
        </label>
        {file && (
          <>
            <div className="flex max-w-64 items-center gap-2 text-xs">
              <FileDocIcon size={16} />
              <span className="truncate">{file.name}</span>
              <button
                disabled={busy}
                aria-label="양식 제거"
                onClick={() => {
                  setFile(null);
                  setMessage("");
                }}
              >
                <XIcon size={14} />
              </button>
            </div>
            <button
              className="studio-button primary"
              disabled={busy}
              onClick={() => void download()}
            >
              <DownloadSimpleIcon size={16} />
              {busy ? "양식 채우는 중…" : "양식에 채워 다운로드"}
            </button>
          </>
        )}
      </div>
      {message && (
        <p role="status" className="w-full">
          {message}
        </p>
      )}
    </section>
  );
}
