"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircleIcon, EyeIcon, EyeSlashIcon } from "@phosphor-icons/react/dist/ssr";
import { Button } from "@/components/ui/Button";
import { changePassword } from "@/lib/api/auth";
import { useSession } from "@/lib/sessionContext";

/**
 * S0-1 비밀번호 변경 (TTJ070).
 *
 * 임시 비밀번호로 첫 로그인한 사용자는 **여기를 통과해야 다른 화면을 쓸 수 있다.**
 * 화면에서 막는 것은 편의고, 실제 차단은 서버가 한다 —
 * 임시 비밀번호 상태의 다른 요청은 403 PASSWORD_CHANGE_REQUIRED 로 떨어진다
 * (functional-spec.md F-A3).
 *
 * 비밀번호 찾기는 만들지 않는다. 메일 발송 인프라가 필요하고, 관리자의
 * 초기화로 대체한다 (requirements.md 5.3).
 */
const MIN_LENGTH = 8;

export default function PasswordPage() {
  const router = useRouter();
  const { ready, session, mustChangePassword, refresh } = useSession();

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  // 미로그인 처리는 AppShell 의 SessionGate 가 한다 — 여기서 또 리다이렉트하지 않는다
  if (!ready || !session) return null;

  const problem =
    next.length > 0 && next.length < MIN_LENGTH
      ? `${MIN_LENGTH}자 이상이어야 합니다.`
      : next.length > 0 && next === current
        ? "지금 쓰는 비밀번호와 달라야 합니다."
        : confirm.length > 0 && next !== confirm
          ? "새 비밀번호가 서로 다릅니다."
          : null;

  const canSubmit =
    current !== "" &&
    next.length >= MIN_LENGTH &&
    next !== current &&
    next === confirm;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit || busy) return;
    setBusy(true);
    setError(null);
    try {
      await changePassword(current, next);
      await refresh();
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "비밀번호를 변경하지 못했습니다. 다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="mx-auto flex min-h-[calc(100dvh-3.5rem)] max-w-[420px] flex-col items-center justify-center gap-5 px-4 text-center">
        <CheckCircleIcon
          size={44}
          weight="fill"
          aria-hidden
          className="text-evidence"
        />
        <div className="flex flex-col gap-1.5">
          <h1 className="text-xl font-bold tracking-tight text-fg">
            비밀번호가 변경되었습니다
          </h1>
          <p className="text-sm leading-relaxed text-fg-muted">
            다음 로그인부터 새 비밀번호를 사용하세요.
          </p>
        </div>
        <Button variant="primary" size="lg" onClick={() => router.replace("/home")}>
          시작하기
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto flex min-h-[calc(100dvh-3.5rem)] max-w-[440px] flex-col justify-center px-4 py-10">
      <section className="rounded-xl border border-line bg-surface p-6 shadow-sm md:p-7">
        <h1 className="text-xl font-bold tracking-tight text-fg">
          {mustChangePassword ? "비밀번호를 변경해 주세요" : "비밀번호 변경"}
        </h1>
        <p className="mt-1.5 text-sm leading-relaxed text-fg-muted">
          {mustChangePassword
            ? "처음 발급받은 임시 비밀번호입니다. 변경해야 서비스를 사용할 수 있습니다."
            : `${session.org.name} · ${session.user.name}`}
        </p>

        <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
          <Field
            id="current"
            label={mustChangePassword ? "임시 비밀번호" : "현재 비밀번호"}
            value={current}
            onChange={setCurrent}
            autoComplete="current-password"
          />
          <Field
            id="next"
            label="새 비밀번호"
            value={next}
            onChange={setNext}
            autoComplete="new-password"
            hint={`${MIN_LENGTH}자 이상`}
          />
          <Field
            id="confirm"
            label="새 비밀번호 확인"
            value={confirm}
            onChange={setConfirm}
            autoComplete="new-password"
          />

          {(problem || error) && (
            <p
              role="alert"
              className="rounded-md bg-danger-bg px-3 py-2.5 text-sm leading-relaxed text-danger"
            >
              {error ?? problem}
            </p>
          )}

          <Button
            type="submit"
            variant="primary"
            size="lg"
            loading={busy}
            disabled={!canSubmit}
          >
            변경
          </Button>
        </form>
      </section>

      {!mustChangePassword && (
        <button
          type="button"
          onClick={() => router.back()}
          className="mx-auto mt-4 cursor-pointer text-sm font-medium text-fg-muted underline-offset-4 hover:text-primary hover:underline"
        >
          돌아가기
        </button>
      )}
    </div>
  );
}

function Field({
  id,
  label,
  value,
  onChange,
  autoComplete,
  hint,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete?: string;
  hint?: string;
}) {
  const [shown, setShown] = useState(false);

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold text-fg">
        {label}
      </label>
      <div className="relative flex flex-col">
        <input
          id={id}
          type={shown ? "text" : "password"}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete}
          className="h-11 rounded-md border border-line-strong bg-surface px-3 pr-12 text-md text-fg focus:border-primary focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-primary"
        />
        <button
          type="button"
          onClick={() => setShown((v) => !v)}
          aria-label={shown ? "비밀번호 숨기기" : "비밀번호 표시"}
          aria-pressed={shown}
          className="absolute right-1 top-1/2 inline-flex size-11 -translate-y-1/2 cursor-pointer items-center justify-center rounded-md text-fg-muted hover:text-fg"
        >
          {shown ? <EyeSlashIcon size={18} aria-hidden /> : <EyeIcon size={18} aria-hidden />}
        </button>
      </div>
      {hint && <p className="text-xs text-fg-subtle">{hint}</p>}
    </div>
  );
}
